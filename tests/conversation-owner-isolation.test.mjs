import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const schema = fs.readFileSync("shared/schema.ts", "utf8");
const chatSchemaMirror = fs.readFileSync("shared/models/chat.ts", "utf8");
const storage = fs.readFileSync("server/storage.ts", "utf8");
const routes = fs.readFileSync("server/routes.ts", "utf8");
const localChatAdapter = fs.readFileSync("server/buddy-local-chat-adapter.ts", "utf8");
const migration = fs.readFileSync("migrations/0004_buddy_conversation_owner.sql", "utf8");
const rlsMigration = fs.readFileSync("migrations/0005_buddy_conversation_rls.sql", "utf8");
const commandCenterRlsMigration = fs.readFileSync("migrations/20261207_command_center_records_rls.sql", "utf8");
const communicationMigration = fs.readFileSync("migrations/0003_buddy_communication_twin.sql", "utf8");
const chatStorage = fs.readFileSync("server/provider_integrations/chat/storage.ts", "utf8");
const chatRoutes = fs.readFileSync("server/provider_integrations/chat/routes.ts", "utf8");
const audioRoutes = fs.readFileSync("server/provider_integrations/audio/routes.ts", "utf8");
const audioClient = fs.readFileSync("server/provider_integrations/audio/client.ts", "utf8");
const serverIndex = fs.readFileSync("server/index.ts", "utf8");
const oauthLogin = fs.readFileSync("server/oauth-login.ts", "utf8");
const conversationAuth = fs.readFileSync("client/src/lib/conversation-auth.ts", "utf8");
const conversationHooks = fs.readFileSync("client/src/hooks/use-conversations.ts", "utf8");
const queryClient = fs.readFileSync("client/src/lib/queryClient.ts", "utf8");
const voiceClient = fs.readFileSync("client/provider_integrations/audio/useVoiceStream.ts", "utf8");
const sharedRoutes = fs.readFileSync("shared/routes.ts", "utf8");
const signInScript = fs.readFileSync("website/sign-in.js", "utf8");
const repositoryTestMatrix = fs.readFileSync(".github/workflows/repository-test-matrix.yml", "utf8");

test("conversation records carry a verified owner boundary while legacy rows remain nullable", () => {
  assert.match(schema, /ownerId:\s*text\("owner_id"\)/);
  assert.match(schema, /conversations_owner_created_at_idx/);
  assert.match(schema, /ownerCreatedAtIdx: index\("conversations_owner_created_at_idx"\)\.on\(table\.ownerId, table\.createdAt\.desc\(\)\)/);
  assert.match("0004_buddy_conversation_owner.sql", /^\d+_[a-z0-9_-]+\.sql$/i);
  assert.match(chatSchemaMirror, /ownerId:\s*text\("owner_id"\)/);
  assert.match(chatSchemaMirror, /conversations_owner_created_at_idx/);
  assert.match(migration, /ADD COLUMN IF NOT EXISTS owner_id TEXT/);
  assert.match(migration, /NULL owner_id/);
  assert.doesNotMatch(migration, /UPDATE conversations\s+SET owner_id/i);
  assert.doesNotMatch(migration, /SET owner_id\s*=\s*['"]/i);
});


test("conversation and message tables enforce owner isolation through PostgreSQL RLS", () => {
  for (const table of ["conversations", "messages"]) {
    assert.match(rlsMigration, new RegExp(`ALTER TABLE ${table} ENABLE ROW LEVEL SECURITY`));
    assert.match(rlsMigration, new RegExp(`ALTER TABLE ${table} FORCE ROW LEVEL SECURITY`));
  }
  assert.match(rlsMigration, /CREATE POLICY conversations_owner_isolation/);
  assert.match(rlsMigration, /CREATE POLICY messages_conversation_owner_isolation/);
  assert.match(rlsMigration, /current_setting\('app\.owner_id', true\)/);
  assert.doesNotMatch(rlsMigration, /UPDATE conversations\\s+SET owner_id/i);
  assert.match(storage, /withBuddyConversationOwner/);
  assert.match(storage, /set_config\('app\.owner_id'/);
  assert.match(storage, /rolsuper OR rolbypassrls/);
  assert.match(storage, /buddy_conversation_rls_requires_non_bypass_database_role/);
});

test("communication-twin SQL migration is syntactically complete and retains database isolation", () => {
  assert.match(communicationMigration, /DO \$\$[\s\S]*?END \$\$;/);
  assert.doesNotMatch(communicationMigration, /DO \$\s*\n/);
  assert.match(communicationMigration, /secret_reference ~ '\^\[A-Z\]\[A-Z0-9_\]\{2,127\}\$'/);
  assert.match(communicationMigration, /FOREIGN KEY \(owner_id, device_id\)[\s\S]*?REFERENCES mobile_bridge_devices \(owner_id, device_id\)/);
  for (const table of [
    "communication_twin_settings",
    "mobile_bridge_devices",
    "mobile_bridge_contact_mappings",
    "mobile_bridge_replay_events",
    "communication_twin_drafts",
    "communication_twin_audit_events",
    "mobile_bridge_delivery_receipts",
  ]) {
    assert.match(communicationMigration, new RegExp(`ALTER TABLE ${table} ENABLE ROW LEVEL SECURITY`));
  }
  assert.match(communicationMigration, /CREATE TRIGGER communication_twin_audit_append_only/);
});

test("every private conversation route rejects requests without a verified OAuth identity", () => {
  const start = routes.indexOf("  // Private conversation routes require a verified signed OAuth session.");
  const end = routes.indexOf("  // Tasks", start);
  assert.ok(start >= 0 && end > start, "conversation route block must exist");
  const block = routes.slice(start, end);
  assert.equal((block.match(/getAuthenticatedOAuthIdentity\(req\)/g) ?? []).length, 7);
  assert.equal((block.match(/status\(401\)/g) ?? []).length, 7);
  assert.doesNotMatch(block, /storage\.(?:listConversations\(\)|getConversation\(id\)|createConversation\(title\)|deleteConversation\(id\)|getMessages\(conversationId\))/);
  assert.match(block, /storage\.listConversations\(identity\.ownerId\)/);
  assert.match(block, /storage\.createConversation\(title, identity\.ownerId\)/);
  assert.match(block, /storage\.getConversation\(conversationId, identity\.ownerId\)/);
  assert.match(block, /storage\.getMessages\(conversationId, identity\.ownerId\)/);
  assert.match(routes, /app\.get\("\/api\/bot-activity", conversationApiRateLimit, async \(req, res\) => \{[\s\S]*?getAuthenticatedOAuthIdentity\(req\)[\s\S]*?storage\.listConversations\(identity\.ownerId\)/);
});


test("public conversation API responses omit internal owner identifiers", () => {
  assert.match(routes, /const toPublicConversation = \(conversation: \{ id: number; title: string; createdAt: Date \}\)/);
  assert.match(routes, /res\.json\(convs\.map\(toPublicConversation\)\)/);
  assert.match(routes, /res\.json\(\{ conversation: toPublicConversation\(conv\), messages: msgs \}\)/);
  assert.match(routes, /res\.status\(201\)\.json\(toPublicConversation\(conv\)\)/);
  assert.doesNotMatch(routes, /res\.json\(convs\)/);
  assert.doesNotMatch(routes, /res\.json\(\{ conversation: conv, messages: msgs \}\)/);
});

test("global JSON parsing is bypassed for voice uploads until route-level OAuth", () => {
  assert.match(serverIndex, /if \(\/\^\\\/api\\\/conversations\\\/\\d\+\\\/voice\$\/\.test\(req\.path\) \|\| req\.path === "\/api\/buddy\/analyze-image"\) return next\(\);\s+return standardJsonBodyParser/);
  assert.match(audioRoutes, /app\.post\("\/api\/conversations\/:id\/voice", voiceRateLimit, requireConversationOwner, audioBodyParser/);
});

test("the image route checks origin and OAuth before its own bounded parser", () => {
  const start = routes.indexOf('app.post("/api/buddy/analyze-image"');
  const parser = routes.indexOf('express.json({ limit: "9mb" })', start);
  assert.ok(start >= 0 && parser > start);
  const guards = routes.slice(start, parser);
  assert.match(guards, /if \(!isSameOriginRequest\(req\)\) return res\.status\(403\)/);
  assert.match(guards, /if \(!getAuthenticatedOAuthIdentity\(req\)\) return res\.status\(401\)/);
});

test("cookie-authenticated conversation mutations enforce same-origin requests", () => {
  assert.match(oauthLogin, /export function isSameOriginRequest\(request: Request\): boolean/);
  assert.match(oauthLogin, /parsedOrigin\.host\.toLowerCase\(\) === host\.toLowerCase\(\)/);
  assert.match(oauthLogin, /parsedOrigin\.protocol === `\$\{requestProtocol\}:`/);
  const start = routes.indexOf("  // Private conversation routes require a verified signed OAuth session.");
  const end = routes.indexOf("  // Tasks", start);
  const block = routes.slice(start, end);
  assert.equal((block.match(/isSameOriginRequest\(req\)/g) ?? []).length, 4);
  const getStart = block.indexOf("app.get(api.conversations.get.path");
  const createStart = block.indexOf("app.post(api.conversations.create.path", getStart);
  const deleteStart = block.indexOf("app.delete(api.conversations.delete.path", createStart);
  const messageStart = block.indexOf("app.post(api.conversations.createMessage.path", deleteStart);
  assert.ok(getStart >= 0 && createStart > getStart && deleteStart > createStart && messageStart > deleteStart);
  assert.doesNotMatch(block.slice(getStart, createStart), /isSameOriginRequest\(req\)/);
  assert.match(block.slice(deleteStart, messageStart), /isSameOriginRequest\(req\)/);
  assert.equal((chatRoutes.match(/isSameOriginRequest\(req\)/g) ?? []).length, 3);
  assert.match(audioRoutes, /isSameOriginRequest\(req\)/);
});

test("voice routes authenticate before parsing large audio payloads and scope transcripts", () => {
  assert.match(audioRoutes, /app\.post\("\/api\/conversations\/:id\/voice", voiceRateLimit, requireConversationOwner, audioBodyParser/);
  assert.match(audioRoutes, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(audioRoutes, /chatStorage\.getConversation\(conversationId, ownerId\)/);
  assert.match(audioRoutes, /chatStorage\.createMessage\(conversationId, ownerId, "user"/);
  assert.match(audioRoutes, /chatStorage\.getMessagesByConversation\(conversationId, ownerId\)/);
  assert.match(audioRoutes, /chatStorage\.createMessage\(conversationId, ownerId, "assistant"/);
  assert.match(audioRoutes, /signal: abortController\.signal/);
});


test("sign-in return navigation is same-origin and cannot target auth endpoints", () => {
  assert.match(signInScript, /const safeReturnTo = \(value\) =>/);
  assert.match(signInScript, /value\.startsWith\("\/\/"\)/);
  assert.match(signInScript, /target\.origin !== location\.origin/);
  assert.match(signInScript, /target\.pathname\.startsWith\("\/api\/"\)/);
  assert.match(signInScript, /sessionStorage\.removeItem\("buddy\.returnTo"\)/);
  assert.match(signInScript, /location\.replace\(target\)/);
});

test("voice disconnect cancellation covers ffmpeg conversion and speech transcription", () => {
  const closeListener = audioRoutes.indexOf('res.on("close", abortOnDisconnect)');
  const conversion = audioRoutes.indexOf("ensureCompatibleFormat(rawBuffer, abortController.signal)");
  const transcription = audioRoutes.indexOf("speechToText(audioBuffer, inputFormat, abortController.signal)");
  assert.ok(closeListener >= 0 && conversion > closeListener && transcription > conversion);
  assert.match(audioClient, /convertToWav\(audioBuffer: Buffer, signal\?: AbortSignal\)/);
  assert.match(audioClient, /signal \? \{ signal \} : undefined/);
  assert.match(audioClient, /speechToText\([\s\S]*?signal\?: AbortSignal/);
  assert.match(audioClient, /timeout: 90_000/);
});

test("the dormant alternate chat router cannot reintroduce unowned conversation access", () => {
  assert.equal((chatRoutes.match(/getAuthenticatedOAuthIdentity\(req\)/g) ?? []).length, 5);
  assert.equal((chatRoutes.match(/status\(401\)/g) ?? []).length, 5);
  assert.match(chatRoutes, /chatStorage\.getAllConversations\(identity\.ownerId\)/);
  assert.match(chatRoutes, /chatStorage\.getConversation\(id, identity\.ownerId\)/);
  assert.match(chatRoutes, /chatStorage\.createConversation\(title \|\| "New Chat", identity\.ownerId\)/);
  assert.match(chatRoutes, /chatStorage\.deleteConversation\(id, identity\.ownerId\)/);
  assert.match(chatRoutes, /chatStorage\.getMessagesByConversation\(conversationId, identity\.ownerId\)/);
  assert.match(chatRoutes, /chatStorage\.createMessage\(conversationId, identity\.ownerId,/);
  assert.match(chatRoutes, /toPublicConversation/);
  assert.doesNotMatch(chatRoutes, /res\.json\(conversation\)/);
});

test("alternate chat storage requires owner identity for every operation", () => {
  for (const method of ["getConversation", "getAllConversations", "createConversation", "deleteConversation", "getMessagesByConversation", "createMessage"]) {
    assert.match(chatStorage, new RegExp(method + "\\([^)]*ownerId: string"));
  }
  assert.match(chatStorage, /import \{ storage \} from "\.\.\/\.\.\/storage"/);
  assert.match(chatStorage, /storage\.getConversation\(id, ownerId\)/);
  assert.match(chatStorage, /storage\.listConversations\(ownerId\)/);
  assert.match(chatStorage, /storage\.createMessage\(conversationId, ownerId, role, content\)/);
  assert.doesNotMatch(chatStorage, /from\(conversations\)|from\(messages\)/);
});


test("client conversation and voice APIs preserve cookie sessions and route 401 responses to sign-in", () => {
  assert.match(conversationAuth, /function isConversationApiUrl/);
  assert.match(conversationAuth, /function redirectToBuddySignIn/);
  assert.match(conversationAuth, /window\.sessionStorage\.setItem\("buddy\.returnTo"/);
  assert.match(conversationAuth, /window\.location\.origin/);
  assert.match(conversationAuth, /const returnTo = \`\$\{window\.location\.pathname\}\$\{window\.location\.search\}\$\{window\.location\.hash\}\`/);
  assert.match(conversationAuth, /window\.location\.assign\("\/sign-in\.html"\)/);
  assert.doesNotMatch(conversationAuth, /location\.assign\([^)]*returnTo/);
  assert.equal((conversationHooks.match(/handleConversationUnauthorized\(/g) ?? []).length, 6);
  // The chat list is in the menu of every page, so a signed-out visitor sees a sign-in link there instead of being redirected.
  assert.match(conversationHooks, /export function useConversations\(\)[\s\S]{0,260}if \(res\.status === 401\) return null;/);
  assert.match(queryClient, /handleConversationUnauthorized\(url, res\)/);
  assert.match(queryClient, /handleConversationUnauthorized\(queryKey\.join\("\/"\), res\)/);
  assert.match(voiceClient, /handleConversationUnauthorized\(url, response\)/);
  assert.equal((sharedRoutes.match(/Omit<Conversation, "ownerId">/g) ?? []).length, 3);
});

// Both routes delegate the provider call, so the 90 second bound lives in the adapter.
function assertAdapterBoundsProviderWork(functionName) {
  const start = localChatAdapter.indexOf(`export async function ${functionName}(`);
  assert.ok(start >= 0, `missing adapter function: ${functionName}`);
  const next = localChatAdapter.indexOf("\nexport ", start + 1);
  const block = localChatAdapter.slice(start, next < 0 ? undefined : next);
  assert.match(localChatAdapter, /timeoutMs: 90_000/);
  assert.match(block, /setTimeout\(\(\) => controller\.abort\(\), config\.timeoutMs\)/);
  assert.match(block, /options\.signal\?\.addEventListener\("abort", abort, \{ once: true \}\)/);
  assert.match(block, /signal: controller\.signal/);
  assert.match(block, /clearTimeout\(timeout\)/);
}

test("non-streaming chat provider work is bounded and cancelled on disconnect", () => {
  const start = routes.indexOf("app.post(api.conversations.createMessage.path");
  const end = routes.indexOf("// Streaming SSE.", start);
  assert.ok(start >= 0 && end > start);
  const block = routes.slice(start, end);
  assert.match(block, /new AbortController\(\)/);
  assert.match(block, /res\.on\("close", abortOnDisconnect\)/);
  assert.match(block, /completeBuddyLocalChat\(messagesForModel, routingPreferences, \{\s*signal: abortController\.signal/);
  assertAdapterBoundsProviderWork("completeBuddyLocalChat");
  assert.match(block, /Chat provider unavailable/);
  assert.match(block, /res\.off\("close", abortOnDisconnect\)/);
});

test("SSE provider work is bounded and cancelled on client disconnect", () => {
  assert.match(routes, /const abortController = new AbortController\(\)/);
  assert.match(routes, /res\.on\("close", abortOnDisconnect\)/);
  assert.match(routes, /abortController\.abort\(\)/);
  assert.match(routes, /await streamBuddyLocalChat\([\s\S]*?\{ signal: abortController\.signal \},\s*\)/);
  assertAdapterBoundsProviderWork("streamBuddyLocalChat");
  assert.match(routes, /res\.off\("close", abortOnDisconnect\)/);
  assert.match(routes, /if \(clientDisconnected \|\| abortController\.signal\.aborted \|\| res\.destroyed\) return/);
  assert.match(routes, /error\.code : "local_model_stream_failed"/);
});

test("storage scopes every conversation read, write and delete to its owner", () => {
  assert.match(storage, /listConversations\(ownerId: string\)/);
  assert.match(storage, /getConversation\(id: number, ownerId: string\)/);
  assert.match(storage, /createConversation\(title: string, ownerId: string\)/);
  assert.match(storage, /deleteConversation\(id: number, ownerId: string\)/);
  assert.match(storage, /getMessages\(conversationId: number, ownerId: string\)/);
  assert.match(storage, /createMessage\(conversationId: number, ownerId: string/);
  assert.match(storage, /eq\(conversations\.ownerId, safeOwnerId\)/);
  assert.match(storage, /if \(!ownedConversation\) throw new Error\("Conversation not found\."\)/);
  assert.doesNotMatch(routes, /storage\.listConversations\(\)/);
  assert.doesNotMatch(routes, /storage\.createConversation\([^,)]*\)/);
});


test("PostgreSQL RLS role bootstrap uses a complete dollar-quoted DO block", () => {
  assert.match(repositoryTestMatrix, /DO \$\$[\s\S]*?END\s+\$\$;/);
  assert.doesNotMatch(repositoryTestMatrix, /DO \$\s*\n/);
  assert.match(storage, /DO \$\$[\s\S]*?END\s+\$\$/);
  assert.doesNotMatch(storage, /DO \$\s*\n/);
});


test("Command Center records enforce database owner RLS on every private route", () => {
  assert.match(commandCenterRlsMigration, /ALTER TABLE command_center_records ENABLE ROW LEVEL SECURITY/);
  assert.match(commandCenterRlsMigration, /ALTER TABLE command_center_records FORCE ROW LEVEL SECURITY/);
  assert.match(commandCenterRlsMigration, /CREATE POLICY command_center_records_owner_isolation/);
  assert.match(commandCenterRlsMigration, /current_setting\('app\.owner_id', true\)/);
  assert.match(storage, /export async function withBuddyConversationOwner/);

  const start = routes.indexOf('app.get("/api/command-center/records"');
  const end = routes.indexOf('app.post("/api/buddy/memory/save"', start);
  assert.ok(start >= 0 && end > start, "private Command Center routes must remain grouped");
  const privateRoutes = routes.slice(start, end);
  assert.equal((privateRoutes.match(/withBuddyConversationOwner\(identity\.ownerId/g) ?? []).length, 7);
  assert.doesNotMatch(privateRoutes, /db\.(?:select|insert|delete)\(\s*\)\.from\(commandCenterRecords\)/);
  assert.doesNotMatch(privateRoutes, /db\.(?:insert|delete)\(commandCenterRecords\)/);
});


test("Buddy memory routes use the owner-scoped RLS transaction", () => {
  const start = routes.indexOf('app.post("/api/buddy/memory/save"');
  const end = routes.indexOf('app.post("/api/buddy/refactor"', start);
  assert.ok(start >= 0 && end > start, "private Buddy memory routes must remain grouped");
  const memoryRoutes = routes.slice(start, end);
  for (const route of [
    'app.post("/api/buddy/memory/save"',
    'app.get("/api/buddy/memory"',
    'app.delete("/api/buddy/memory/:id"',
  ]) {
    assert.ok(memoryRoutes.includes(route), `missing owner-scoped route: ${route}`);
  }
  assert.equal((memoryRoutes.match(/getAuthenticatedOAuthIdentity\(req\)/g) ?? []).length, 3);
  assert.equal((memoryRoutes.match(/withBuddyConversationOwner\(identity\.ownerId/g) ?? []).length, 3);
  assert.doesNotMatch(memoryRoutes, /db\\.(?:select|insert|delete)\\(\\s*\\)\\.from\\(commandCenterRecords\\)/);
});
