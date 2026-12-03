import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const migration = readFileSync(new URL("../migrations/20261203_buddy_conversation_owner_isolation.sql", import.meta.url), "utf8");
const storage = readFileSync(new URL("../server/storage.ts", import.meta.url), "utf8");
const schema = readFileSync(new URL("../shared/schema.ts", import.meta.url), "utf8");
const routes = readFileSync(new URL("../server/routes.ts", import.meta.url), "utf8");
const clientHook = readFileSync(new URL("../client/src/hooks/use-conversations.ts", import.meta.url), "utf8");
const appShell = readFileSync(new URL("../client/src/components/AppShell.tsx", import.meta.url), "utf8");
const alternateChatStorage = readFileSync(new URL("../server/provider_integrations/chat/storage.ts", import.meta.url), "utf8");
const alternateChatRoutes = readFileSync(new URL("../server/provider_integrations/chat/routes.ts", import.meta.url), "utf8");
const audioRoutes = readFileSync(new URL("../server/provider_integrations/audio/routes.ts", import.meta.url), "utf8");
const repositoryTestWorkflow = readFileSync(new URL("../.github/workflows/repository-test-matrix.yml", import.meta.url), "utf8");
const packageManifest = JSON.parse(readFileSync(new URL("../package.json", import.meta.url), "utf8"));

test("conversation and message tables enforce PostgreSQL row-level owner isolation", () => {
  for (const table of ["conversations", "messages"]) {
    assert.match(migration, new RegExp(`ALTER TABLE ${table} ENABLE ROW LEVEL SECURITY`, "i"));
    assert.match(migration, new RegExp(`ALTER TABLE ${table} FORCE ROW LEVEL SECURITY`, "i"));
  }
  assert.match(migration, /CREATE POLICY conversations_owner_isolation/i);
  assert.match(migration, /CREATE POLICY messages_conversation_owner_isolation/i);
  assert.match(migration, /current_setting\('app\.owner_id', true\)/);
  assert.match(migration, /legacy_unowned/);
  assert.match(migration, /ALTER COLUMN owner_id SET NOT NULL/);
});

test("conversation storage validates opaque OAuth owners and sets transaction-local RLS context", () => {
  assert.match(storage, /buddyConversationOwnerId/);
  assert.match(storage, /oauth_\[a-f0-9\]\{48\}/);
  assert.match(storage, /set_config\('app\.owner_id'/);
  assert.match(storage, /return db\.transaction\(async \(tx\)/);
  for (const method of [
    "listConversations",
    "getConversation",
    "createConversation",
    "deleteConversation",
    "getMessages",
    "createMessage",
  ]) {
    const offset = storage.indexOf(`async ${method}(`);
    assert.notEqual(offset, -1, `${method} must exist`);
    assert.match(storage.slice(offset, offset + 1800), /withBuddyConversationOwner\(/, `${method} must use owner-scoped transaction`);
  }
});

test("conversation routes require verified OAuth identity and same-origin writes", () => {
  const conversationRoutes = routes.slice(
    routes.indexOf("  // Conversations:"),
    routes.indexOf("  // Tasks\n", routes.indexOf("  // Conversations:")),
  );
  assert.equal((conversationRoutes.match(/leadEngineIdentity\(req, res\)/g) ?? []).length, 6);
  assert.equal((conversationRoutes.match(/leadEngineSameOrigin\(req\)/g) ?? []).length, 4);
  assert.match(conversationRoutes, /storage\.listConversations\(identity\.ownerId\)/);
  assert.match(conversationRoutes, /storage\.getConversation\(conversationId, identity\.ownerId\)/);
  assert.match(conversationRoutes, /storage\.getMessages\(identity\.ownerId, conversationId\)/);
  assert.match(conversationRoutes, /storage\.createMessage\(identity\.ownerId, conversationId/);
  assert.doesNotMatch(conversationRoutes, /req\.body\.ownerId|req\.query\.ownerId/);
  assert.doesNotMatch(conversationRoutes, /storage\.getConversation\(id\)/);
});

test("conversation ownership is represented in the typed database schema", () => {
  const declaration = schema.slice(schema.indexOf('export const conversations = pgTable("conversations"'), schema.indexOf("export const messages"));
  assert.match(declaration, /ownerId: text\("owner_id"\)\.notNull\(\)/);
  assert.match(declaration, /conversations_owner_created_idx/);
  assert.match(schema, /export type Conversation = Omit<typeof conversations\.\$inferSelect, "ownerId">/);
  assert.match(routes, /toPublicConversation/);
  const insertSchema = schema.slice(schema.indexOf("export const insertConversationSchema"), schema.indexOf("export const insertMessageSchema"));
  assert.match(insertSchema, /ownerId: true/);
});

test("the Buddy chat UI directs unauthenticated users to the OAuth sign-in page", () => {
  assert.match(clientHook, /res\.status === 401/);
  assert.match(clientHook, /Sign in with Google or Apple at \/sign-in\.html/);
  assert.match(appShell, /Sign in to view your private chats/);
  assert.match(appShell, /href="\/sign-in\.html"/);
});

test("optional chat integration delegates to owner-scoped storage and guards every endpoint", () => {
  assert.match(alternateChatStorage, /import \{ storage \} from "\.\.\/\.\.\/storage"/);
  assert.doesNotMatch(alternateChatStorage, /from "\.\.\/db"|from\(conversations\)|from\(messages\)/);
  assert.match(alternateChatRoutes, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(alternateChatRoutes, /Same-origin request required/);
  assert.match(alternateChatRoutes, /chatStorage\.getAllConversations\(identity\.ownerId\)/);
  assert.match(alternateChatRoutes, /chatStorage\.getConversation\(id, identity\.ownerId\)/);
  assert.match(alternateChatRoutes, /chatStorage\.createMessage\(conversationId, identity\.ownerId/);
});

test("PostgreSQL RLS integration test is wired into the repository CI matrix", () => {
  assert.match(packageManifest.scripts["test:oauth-login"], /buddy-conversation-rls\.integration\.test\.mjs/);
  assert.match(repositoryTestWorkflow, /image: postgres:16/);
  assert.match(repositoryTestWorkflow, /BUDDY_RLS_TEST_DATABASE_URL/);
  assert.match(repositoryTestWorkflow, /npm run test:oauth-login/);
});

test("startup does not create a globally shared welcome conversation", () => {
  assert.doesNotMatch(routes, /storage\.createConversation\("Welcome to DreamCo Empire OS"\)/);
  assert.doesNotMatch(routes, /storage\.listConversations\(\)/);
});
