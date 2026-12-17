import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

process.env.DATABASE_URL ||= "postgres://placeholder:placeholder@127.0.0.1:1/placeholder";
const { buddyModelPreferencesSchema } = await import("../server/buddy-model-preferences");

test("model preferences default to low-cost automatic routing without authorizing paid use", () => {
  const parsed = buddyModelPreferencesSchema.parse({});
  assert.equal(parsed.strategy, "auto");
  assert.equal(parsed.preferredTier, "free");
  assert.equal(parsed.priorities.cost, 0.9);
  assert.equal(parsed.maximumCostUsd, 0);
  assert.equal(parsed.allowDiscovery, false);
});

test("users can select all supported routing strategies and preference dimensions", () => {
  for (const strategy of ["auto", "open_source", "open_weight", "frontier", "buddy", "custom", "council"] as const) {
    const parsed = buddyModelPreferencesSchema.parse({
      strategy,
      preferredProviders: ["Ollama", "Mistral AI"],
      preferredTier: "any",
      priorities: { quality: 0.9, cost: 1, latency: 0.4, privacy: 0.8 },
      minimumQuality: 0.85,
      maximumCostUsd: 0,
      maxCandidates: 12,
    });
    assert.equal(parsed.strategy, strategy);
  }
});

test("custom routing cannot be saved without an exact model or provider", () => {
  assert.throws(() => buddyModelPreferencesSchema.parse({ strategy: "custom" }));
  assert.throws(() => buddyModelPreferencesSchema.parse({ strategy: "custom", exactModelId: "unregistered-model" }));
  assert.throws(() => buddyModelPreferencesSchema.parse({ preferredProviders: ["made-up-provider"] }));
});

test("preferences reject unsafe or unbounded values and unknown fields", () => {
  assert.throws(() => buddyModelPreferencesSchema.parse({ maximumCostUsd: -1 }));
  assert.throws(() => buddyModelPreferencesSchema.parse({ minimumQuality: 2 }));
  assert.throws(() => buddyModelPreferencesSchema.parse({ preferredProviders: Array(13).fill("provider") }));
  assert.throws(() => buddyModelPreferencesSchema.parse({ providerApiKey: "must-never-be-stored" }));
});

test("model preference migration enforces owner-scoped PostgreSQL row security", () => {
  const migration = readFileSync("migrations/20261217_buddy_model_preferences.sql", "utf8");
  assert.match(migration, /CREATE TABLE IF NOT EXISTS buddy_model_preferences/);
  assert.match(migration, /owner_id TEXT PRIMARY KEY/);
  assert.match(migration, /ALTER TABLE buddy_model_preferences ENABLE ROW LEVEL SECURITY/);
  assert.match(migration, /ALTER TABLE buddy_model_preferences FORCE ROW LEVEL SECURITY/);
  assert.match(migration, /current_setting\('app\.owner_id', true\)/);
  assert.match(migration, /WITH CHECK \(owner_id = NULLIF/);
});


test("server model selection merges the signed-in owner's saved preferences", () => {
  const routes = readFileSync("server/routes.ts", "utf8");
  const start = routes.indexOf('app.post("/api/buddy/models/select"');
  const end = routes.indexOf('app.post("/api/buddy/model-benchmarks/plan"', start);
  assert.ok(start >= 0 && end > start, "model selection route must exist");
  const handler = routes.slice(start, end);
  assert.match(handler, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(handler, /getBuddyModelPreferences\(identity\.ownerId\)/);
  assert.match(handler, /routingStrategy: strategy/);
  assert.match(handler, /selectBuddyModelsForTask\(parsed\.data/);
  assert.match(handler, /Private model preferences are unavailable/);
});


test("one-shot and streaming chat share the loopback-only local model dispatcher", () => {
  const routes = readFileSync("server/routes.ts", "utf8");
  const createMessage = routes.indexOf("app.post(api.conversations.createMessage.path");
  const streaming = routes.indexOf("app.post(api.conversations.stream.path");
  assert.ok(createMessage >= 0 && streaming > createMessage);
  const oneShotBlock = routes.slice(createMessage, streaming);
  const streamingBlock = routes.slice(streaming, routes.indexOf("// Tasks", streaming));
  assert.match(oneShotBlock, /resolveBuddyLocalModel\(routingPreferences\)/);
  assert.match(oneShotBlock, /completeBuddyLocalChat\(messagesForModel, routingPreferences/);
  assert.match(oneShotBlock, /trimBuddyLocalChatHistory/);
  assert.ok(oneShotBlock.indexOf("trimBuddyLocalChatHistory") < oneShotBlock.indexOf('storage.createMessage(conversationId, identity.ownerId, "user", input.content)'));

  assert.match(streamingBlock, /resolveBuddyLocalModel\(routingPreferences\)/);
  assert.match(streamingBlock, /streamBuddyLocalChat\(/);
  assert.match(streamingBlock, /trimBuddyLocalChatHistory/);
  assert.ok(streamingBlock.indexOf("trimBuddyLocalChatHistory") < streamingBlock.indexOf('storage.createMessage(conversationId, identity.ownerId, "user", input.content)'));

  assert.doesNotMatch(oneShotBlock, /openai\.chat\.completions\.create/);
  assert.doesNotMatch(streamingBlock, /openai\.chat\.completions\.create/);
  assert.match(oneShotBlock, /Runtime boundary: this chat route is text-only/);
  assert.match(oneShotBlock, /modelReceipt/);
  assert.match(oneShotBlock, /estimatedInputTokens/);
  assert.match(oneShotBlock, /maxInputTokens/);
  assert.match(oneShotBlock, /if \(!res\.writableEnded\) abortController\.abort\(\)/);
  assert.match(streamingBlock, /Runtime boundary: this chat route is text-only/);
  assert.match(streamingBlock, /modelReceipt/);
  assert.doesNotMatch(routes, /ChatCompletionMessageParam/);
});


test("model preference reads and writes reuse the database non-bypass owner RLS transaction", () => {
  const preferences = readFileSync("server/buddy-model-preferences.ts", "utf8");
  const storage = readFileSync("server/storage.ts", "utf8");
  assert.match(preferences, /ownerIdSchema\.parse\(ownerId\)/);
  assert.match(preferences, /withBuddyConversationOwner\(safeOwnerId, operation\)/);
  assert.match(storage, /buddy_conversation_rls_requires_non_bypass_database_role/);
  assert.match(storage, /set_config\('app\.owner_id'/);
});
