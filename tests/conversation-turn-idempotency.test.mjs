import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const schema = fs.readFileSync("shared/schema.ts", "utf8");
const migration = fs.readFileSync("migrations/0009_conversation_turns.sql", "utf8");
const storage = fs.readFileSync("server/storage.ts", "utf8");
const routes = fs.readFileSync("server/routes.ts", "utf8");
const sharedRoutes = fs.readFileSync("shared/routes.ts", "utf8");
const clientHooks = fs.readFileSync("client/src/hooks/use-conversations.ts", "utf8");
const conversationPage = fs.readFileSync("client/src/pages/ConversationPage.tsx", "utf8");
const integration = fs.readFileSync("tests/conversation-turn-idempotency.integration.test.ts", "utf8");
const website = fs.readFileSync("website/buddy.js", "utf8");
const workflow = fs.readFileSync(".github/workflows/repository-test-matrix.yml", "utf8");
const packageJson = JSON.parse(fs.readFileSync("package.json", "utf8"));

test("turn schema and numbered migration enforce owner-scoped uniqueness and valid state", () => {
  assert.match(schema, /export const conversationTurns = pgTable\("conversation_turns"/);
  assert.match(schema, /unique\("conversations_id_owner_id_uq"\)/);
  assert.match(schema, /foreignColumns: \[conversations\.id, conversations\.ownerId\]/);
  assert.match(schema, /unique\("conversation_turns_owner_conversation_key_uq"\)/);
  assert.match(schema, /conversation_turns_status_ck/);
  assert.match(schema, /conversation_turns_one_processing_per_conversation_uq/);
  assert.match(migration, /FOREIGN KEY \(conversation_id, owner_id\)[\s\S]*?REFERENCES conversations \(id, owner_id\)/);
  assert.match(migration, /UNIQUE \(owner_id, conversation_id, idempotency_key\)/);
  assert.match(migration, /CREATE UNIQUE INDEX IF NOT EXISTS conversation_turns_one_processing_per_conversation_uq/);
  assert.match(migration, /ALTER TABLE conversation_turns FORCE ROW LEVEL SECURITY/);
  assert.match(migration, /CREATE POLICY conversation_turns_owner_isolation/);
  assert.match(migration, /status IN \('processing','completed','failed','cancelled'\)/);
  assert.match("0009_conversation_turns.sql", /^\d+_[a-z0-9_-]+\.sql$/i);
});

test("storage creates turns and user messages atomically and reuses the original message on retry", () => {
  assert.match(storage, /async beginConversationTurn\(/);
  assert.match(storage, /return withBuddyConversationOwner\(input\.ownerId, async \(tx\)/);
  assert.match(storage, /\.for\("update"\)/);
  assert.match(storage, /existing\.requestHash !== input\.requestHash/);
  assert.match(storage, /kind: "in_progress"/);
  assert.match(storage, /kind: "busy"/);
  assert.match(storage, /kind: "replay"/);
  assert.match(storage, /kind: "claimed"/);
  assert.match(storage, /attemptCount: sql/);
  assert.match(storage, /userMessageId: userMessage\.id/);
});

test("turn completion and terminal transitions are fenced by attempt number", () => {
  assert.match(storage, /async completeConversationTurn\([\s\S]*?attemptCount: number/);
  assert.match(storage, /turn\.attemptCount !== attemptCount/);
  assert.match(storage, /eq\(conversationTurns\.attemptCount, attemptCount\)/);
  assert.match(storage, /async markConversationTurnFailed\(turnId: number, ownerId: string, attemptCount: number/);
  assert.match(storage, /async markConversationTurnCancelled\(turnId: number, ownerId: string, attemptCount: number/);
  const cancelStart = storage.indexOf("async markConversationTurnCancelled");
  const turnReadStart = storage.indexOf("async getConversationTurn", cancelStart);
  assert.match(storage.slice(cancelStart, turnReadStart), /eq\(conversationTurns\.attemptCount, attemptCount\)/);
});

test("chat endpoints require idempotency keys and expose owner-scoped turn status", () => {
  assert.match(routes, /function getIdempotencyKey\(/);
  assert.match(routes, /req\.get\("Idempotency-Key"\)/);
  assert.match(routes, /function hashConversationRequest\(/);
  assert.match(routes, /api\.conversations\.turnStatus\.path/);
  assert.match(routes, /storage\.beginConversationTurn\(/);
  assert.match(routes, /storage\.completeConversationTurn\(turnId, identity\.ownerId, turnAttempt, assistantText\)/);
  assert.match(routes, /status: "processing"/);
  assert.match(routes, /idempotency_key_conflict/);
  assert.match(routes, /conversation_turn_in_progress/);
  assert.match(sharedRoutes, /turnStatus: \{/);
  assert.match(sharedRoutes, /Omit<ConversationTurn, "ownerId" \| "idempotencyKey" \| "requestHash">/);
});

test("disconnect cancellation is attached before history retrieval", () => {
  const nonStreamStart = routes.indexOf("app.post(api.conversations.createMessage.path");
  const streamStart = routes.indexOf("// Streaming SSE. Durable");
  const streamEnd = routes.indexOf("// Tasks", streamStart);
  const nonStreamBlock = routes.slice(nonStreamStart, streamStart);
  const streamBlock = routes.slice(streamStart, streamEnd);
  assert.ok(nonStreamStart >= 0 && streamStart > nonStreamStart);
  assert.ok(nonStreamBlock.indexOf('res.on("close", abortOnDisconnect)') < nonStreamBlock.indexOf("storage.getMessages"));
  assert.ok(streamBlock.indexOf('res.on("close", abortOnDisconnect)') < streamBlock.indexOf("storage.getMessages"));
});

test("first-party client reuses idempotency keys and polls an active turn", () => {
  assert.match(clientHooks, /const idempotencyKey = opts\.idempotencyKey \?\? crypto\.randomUUID\(\)/);
  assert.match(clientHooks, /"Idempotency-Key": idempotencyKey/);
  assert.match(clientHooks, /const requestKey = idempotencyKey \?\? crypto\.randomUUID\(\)/);
  assert.match(clientHooks, /"Idempotency-Key": requestKey/);
  assert.match(clientHooks, /waitForConversationTurn\(/);
  assert.match(clientHooks, /conversation_turn_in_progress/);
  assert.match(clientHooks, /busyRetryCount/);
  assert.match(clientHooks, /api\.conversations\.turnStatus\.path/);
  assert.match(clientHooks, /evt\.type === "error"/);
  assert.match(conversationPage, /pendingTurnRef/);
  assert.match(conversationPage, /sessionStorage\.setItem\("buddy\.pendingTurn:" \+ id/);
  assert.match(conversationPage, /sessionStorage\.getItem\("buddy\.pendingTurn:" \+ id/);
  assert.match(conversationPage, /idempotencyKey,/);
});

test("waiting for someone else's turn continues once that turn failed or was cancelled", () => {
  assert.equal(clientHooks.match(/turnId: conflict\.turnId,\s*(?:signal: opts\.signal,\s*)?untilSettled: true/g)?.length, 2);
  assert.doesNotMatch(clientHooks, /turnId: pending\.turnId,[^}]*untilSettled/);
  const settled = clientHooks.indexOf("if (opts.untilSettled) return result;");
  assert.ok(settled > 0 && settled < clientHooks.indexOf('throw new Error("Turn " + result.turn.status'));
});

test("a reply for a conversation the person left cannot change the open one", () => {
  assert.match(conversationPage, /const isCurrent = \(\) => abortRef\.current === controller;/);
  assert.match(conversationPage, /onEvent: \(evt\) => \{\s*if \(!isCurrent\(\)\) return;/);
  assert.match(conversationPage, /catch \(e: any\) \{[^\n]*\n[^\n]*\n\s*if \(!isCurrent\(\)\) return;\s*setComposer\(content\)/);
  assert.match(conversationPage, /abortRef\.current = null;\s*setStreaming\(false\);/);
});

test("every turn query runs inside the owner-scoped transaction", () => {
  const start = storage.indexOf("  async beginConversationTurn(");
  const end = storage.indexOf("  async listTasks()", start);
  assert.ok(start >= 0 && end > start);
  assert.doesNotMatch(storage.slice(start, end), /\bdb\./);
});

test("an oversized prompt is refused before the turn is saved", () => {
  for (const path of ["createMessage", "stream"]) {
    const start = routes.indexOf(`app.post(api.conversations.${path}.path`);
    const block = routes.slice(start, routes.indexOf("completeConversationTurn", start));
    assert.ok(block.indexOf("status(413)") > 0);
    assert.ok(block.indexOf("status(413)") < block.indexOf("storage.beginConversationTurn("));
  }
});

test("the website chat sends a key, keeps it after a failure and clears it on success", () => {
  assert.match(website, /'Idempotency-Key': pendingTurn\.key/);
  assert.match(website, /pendingTurn\.scope !== turnScope/);
  assert.match(website, /pendingTurn = null;\s*message\.finish\(\)/);
});

test("PostgreSQL integration covers retries, replay, lease recovery, fencing, and cross-owner denial", () => {
  assert.match(integration, /const duplicate = await storage\.beginConversationTurn\(input\)/);
  assert.match(integration, /kind, "in_progress"/);
  assert.match(integration, /kind, "busy"/);
  assert.match(integration, /kind, "conflict"/);
  assert.match(integration, /kind, "replay"/);
  assert.match(integration, /attemptCount, 2/);
  assert.match(integration, /staleCompletion/);
  assert.match(integration, /ownerB/);
  assert.match(workflow, /npm run test:conversation-turn-integration/);
  assert.ok(packageJson.scripts["test:conversation-turn-integration"]);
  assert.ok(packageJson.scripts["test:conversation-turn"]);
  assert.match(packageJson.scripts["test:actions-page"], /conversation-turn-idempotency\.test\.mjs/);
  assert.match(packageJson.scripts["test:governed"], /conversation-turn-idempotency\.test\.mjs/);
});
