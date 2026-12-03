import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const routes = readFileSync(new URL("../server/routes.ts", import.meta.url), "utf8");
const secondaryRoutes = readFileSync(new URL("../server/provider_integrations/chat/routes.ts", import.meta.url), "utf8");
const audioRoutes = readFileSync(new URL("../server/provider_integrations/audio/routes.ts", import.meta.url), "utf8");
const storage = readFileSync(new URL("../server/storage.ts", import.meta.url), "utf8");
const migration = readFileSync(new URL("../migrations/0004_conversation_ownership.sql", import.meta.url), "utf8");
const clientAuth = readFileSync(new URL("../client/src/lib/conversation-auth.ts", import.meta.url), "utf8");
const signIn = readFileSync(new URL("../website/sign-in.js", import.meta.url), "utf8");
const voiceClient = readFileSync(new URL("../client/provider_integrations/audio/useVoiceStream.ts", import.meta.url), "utf8");

test("canonical conversation endpoints require verified OAuth identity", () => {
  const block = routes.split("// Conversations are private resources")[1]?.split("// Tasks")[0] ?? "";
  assert.match(block, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.equal((block.match(/requireConversationOwner\(req, res\)/g) ?? []).length, 6);
  assert.doesNotMatch(block, /storage\.(?:listConversations\(\)|getConversation\(id\)|getMessages\(id\))/);
  assert.match(block, /storage\.listConversations\(ownerId\)/);
  assert.match(block, /storage\.getConversation\(conversationId, ownerId\)/);
});

test("secondary chat router also requires owner-scoped storage", () => {
  assert.match(secondaryRoutes, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(secondaryRoutes, /getAllConversations\(ownerId\)/);
  assert.match(secondaryRoutes, /getMessagesByConversation\(conversationId, ownerId\)/);
  assert.match(audioRoutes, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(audioRoutes, /getConversation\(conversationId, ownerId\)/);
  assert.match(audioRoutes, /createMessage\(conversationId, ownerId/);
  assert.match(audioRoutes, /getMessagesByConversation\(conversationId, ownerId\)/);
  assert.match(routes, /setHeader\("Cache-Control", "no-store"\)/);
  assert.match(secondaryRoutes, /setHeader\("Cache-Control", "no-store"\)/);
  assert.match(audioRoutes, /setHeader\("Cache-Control", "no-store"\)/);
});

test("storage methods apply owner predicates and legacy rows are quarantined", () => {
  assert.match(storage, /eq\(conversations\.ownerId, ownerId\)/);
  assert.match(migration, /legacy_quarantine/);
  assert.match(migration, /ALTER COLUMN owner_id SET NOT NULL/);
});

test("unauthenticated conversation requests return through the sign-in page", () => {
  assert.match(clientAuth, /handleConversationUnauthorized/);
  assert.match(clientAuth, /sessionStorage\.setItem\("buddy\.returnTo"/);
  assert.match(clientAuth, /location\.assign\("\/sign-in\.html"\)/);
  assert.match(signIn, /safeReturnTo/);
  assert.match(signIn, /sessionStorage\.getItem\('buddy\.returnTo'\)/);
  assert.match(signIn, /location\.replace\(target\)/);
  assert.match(voiceClient, /handleConversationUnauthorized\(url, response\)/);
  assert.match(voiceClient, /credentials: "include"/);
});
