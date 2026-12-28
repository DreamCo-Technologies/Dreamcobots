import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const read = (path) => readFile(new URL(path, import.meta.url), "utf8");

test("Gmail OAuth is a separate explicit owner connection, not sign-in scope expansion", async () => {
  const oauth = await read("../server/gmail-oauth.ts");
  const login = await read("../server/oauth-login.ts");
  assert.match(oauth, /BUDDY_GMAIL_OAUTH_CLIENT_ID/);
  assert.match(oauth, /GMAIL_MODIFY_SCOPE/);
  assert.match(oauth, /app\.post\("\/api\/gmail\/connect\/start"/);
  assert.match(oauth, /Same-origin request required/);
  assert.match(oauth, /code_challenge_method: "S256"/);
  assert.match(oauth, /access_type: "offline"/);
  assert.match(oauth, /prompt: "consent"/);
  assert.doesNotMatch(login, /gmail\.modify/);
  assert.match(oauth, /function isRefreshTokenRow/);
  assert.match(oauth, /function isConnectionStatusRow/);
  assert.doesNotMatch(oauth, /as QueryResult/);
});

test("Gmail refresh tokens are AES-GCM encrypted and owner-scoped at rest", async () => {
  const oauth = await read("../server/gmail-oauth.ts");
  const migration = await read("../migrations/0008_buddy_gmail_connections.sql");
  assert.match(oauth, /BUDDY_GMAIL_TOKEN_ENCRYPTION_KEY/);
  assert.match(oauth, /createCipheriv\("aes-256-gcm"/);
  assert.match(oauth, /createDecipheriv\("aes-256-gcm"/);
  assert.match(oauth, /refresh_token_ciphertext/);
  assert.match(migration, /ENABLE ROW LEVEL SECURITY/);
  assert.match(migration, /FORCE ROW LEVEL SECURITY/);
  assert.match(migration, /current_setting\('app\.owner_id', true\)/);
  assert.doesNotMatch(migration, /refresh_token TEXT/i);
});

test("Gmail disconnect revokes provider credentials before deleting local ciphertext", async () => {
  const oauth = await read("../server/gmail-oauth.ts");
  assert.ok(oauth.indexOf("https://oauth2.googleapis.com/revoke") < oauth.indexOf("DELETE FROM buddy_gmail_connections"));
  assert.match(oauth, /Same-origin request required/);
  assert.match(oauth, /Google token revocation failed; the local connection was retained/);
  assert.match(oauth, /SELECT mailbox_key, refresh_token_ciphertext/);
  assert.match(oauth, /DELETE FROM buddy_gmail_sync_notifications/);
  assert.match(oauth, /DELETE FROM buddy_gmail_processed_threads/);
  assert.match(oauth, /DELETE FROM buddy_gmail_sync_state/);
  assert.doesNotMatch(oauth, /sql\`undefined\`/);
});

test("Gmail integration exposes no send route and returns no access or refresh token", async () => {
  const oauth = await read("../server/gmail-oauth.ts");
  assert.match(oauth, /sendEnabled: false/);
  assert.doesNotMatch(oauth, /app\.(post|get)\(["']\/api\/gmail\/send/);
  assert.doesNotMatch(oauth, /response\.json\(\{[^}]*refresh_token/s);
  assert.doesNotMatch(oauth, /response\.json\(\{[^}]*access_token/s);
});

test("Gmail OAuth routes are registered in the canonical Express server", async () => {
  const routes = await read("../server/routes.ts");
  assert.match(routes, /import \{ registerGmailOAuthRoutes \} from "\.\/gmail-oauth"/);
  const registrations = [...routes.matchAll(/\bregisterGmailOAuthRoutes\(app\);/g)];
  assert.equal(registrations.length, 1, "Gmail route registration must occur exactly once");
  const loginRegistration = routes.indexOf("registerOAuthLoginRoutes(app);");
  const imageRegistration = routes.indexOf("registerImageRoutes(app);");
  assert.ok(loginRegistration >= 0 && imageRegistration >= 0);
  assert.ok(loginRegistration < registrations[0].index);
  assert.ok(registrations[0].index < imageRegistration);
});


test("Gmail watch setup requires owner-authenticated same-origin action and stores only cursor metadata", async () => {
  const oauth = await read("../server/gmail-oauth.ts");
  assert.match(oauth, /app\.post\("\/api\/gmail\/watch"/);
  assert.match(oauth, /setupGmailWatch\(identity\.ownerId\)/);
  assert.match(oauth, /BUDDY_GMAIL_PUBSUB_TOPIC/);
  assert.match(oauth, /labelIds: \["INBOX"\]/);
  assert.match(oauth, /watch_expiration_ms/);
});
