import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const moduleSource = fs.readFileSync("server/gmail-oauth.ts", "utf8");
const routesSource = fs.readFileSync("server/routes.ts", "utf8");
const migration = fs.readFileSync("migrations/20261217_buddy_gmail_oauth_pubsub.sql", "utf8");
const dashboardHtml = fs.readFileSync("website/buddy-command-center.html", "utf8");
const dashboardJs = fs.readFileSync("website/buddy-command-center.js", "utf8");

test("Gmail OAuth is owner-bound, one-use, offline, and explicitly consented", () => {
  assert.ok(moduleSource.includes("randomBytes(32)"));
  assert.ok(moduleSource.includes("DELETE FROM gmail_oauth_states WHERE state_sha256 = $1 AND expires_at > NOW() RETURNING owner_id"));
  assert.ok(moduleSource.includes('access_type: "offline"'));
  assert.ok(moduleSource.includes("req.body.contentConsent !== true"));
  assert.ok(moduleSource.includes("if (draftConsent || labelsConsent)"));
  assert.ok(moduleSource.includes("return res.status(409).json({ error: \"Gmail write scopes are disabled"));
  assert.ok(moduleSource.includes("draft_consent"));
  assert.ok(moduleSource.includes("labels_consent"));
  assert.ok(moduleSource.includes("content_consent !== true"));
  assert.ok(moduleSource.includes('prompt: "consent"'));
  assert.ok(moduleSource.includes("aes-256-gcm"));
  assert.ok(moduleSource.includes("setAAD(Buffer.from(ownerId"));
});

test("live Command Center requests only Gmail readonly and exposes no write toggles", () => {
  assert.ok(dashboardHtml.includes("Read-only launch boundary"));
  assert.ok(dashboardHtml.includes("gmail.readonly"));
  assert.ok(dashboardHtml.includes("gmail-content-consent"));
  assert.ok(!dashboardHtml.includes("gmail-draft-consent"));
  assert.ok(!dashboardHtml.includes("gmail-label-consent"));
  assert.ok(dashboardJs.includes("contentConsent: true"));
  assert.ok(dashboardJs.includes("draftConsent: false"));
  assert.ok(dashboardJs.includes("labelsConsent: false"));
  assert.ok(moduleSource.includes("sendScopeRequested: false"));
  assert.ok(moduleSource.includes("providerScopeCanSend: false"));
  assert.ok(!moduleSource.includes("GMAIL_SEND_SCOPE"));
  assert.ok(!moduleSource.includes("gmail.send("));
  // Gmail compose/modify scopes are rejected/avoided until a separately approved write path exists.
  assert.ok(moduleSource.includes("scopesForConsent"));
  assert.ok(moduleSource.includes("return [GMAIL_READ_SCOPE]"));
  assert.ok(!moduleSource.includes("gmail.compose"));
  assert.ok(!moduleSource.includes("gmail.modify"));
});

test("Pub/Sub ingress verifies Google's signed identity and queues notifications idempotently", () => {
  for (const value of [
    "verifyGooglePushJwt", "createPublicKey", "BUDDY_GMAIL_PUBSUB_AUDIENCE",
    "BUDDY_GMAIL_PUBSUB_SERVICE_ACCOUNT_EMAIL", "BUDDY_GMAIL_PUBSUB_SUBSCRIPTION",
    "ON CONFLICT (message_id) DO NOTHING", "MAX_PUSH_BYTES",
  ]) assert.ok(moduleSource.includes(value), value);
  for (const value of [
    "gmail_oauth_states", "gmail_connections", "gmail_pubsub_events", "gmail_triage_results",
    "gmail_connections_owner_isolation", "gmail_pubsub_events_owner_isolation",
    "gmail_triage_results_owner_isolation", "app.gmail_service_role",
    "sync_lease_expires_at", "watch_lease_expires_at",
  ]) assert.ok(migration.includes(value), value);
  assert.ok(migration.includes("expires_at TIMESTAMPTZ NOT NULL"));
  assert.ok(migration.includes("triage_ciphertext TEXT NOT NULL"));
  assert.ok(!migration.includes("executive_summary TEXT"));
  assert.ok(moduleSource.includes("encryptOwnerPayload(ownerId"));
  assert.ok(moduleSource.includes("decryptOwnerPayload(identity.ownerId"));
  assert.ok(moduleSource.includes("90 days"));
  assert.ok(migration.includes("owner_id TEXT NOT NULL CHECK (owner_id ~ '^oauth_[a-f0-9]{48}$')"));
});

test("Gmail routes reuse Buddy's signed OAuth identity and same-origin mutation boundary", () => {
  assert.ok(moduleSource.includes("getAuthenticatedOAuthIdentity(req)"));
  assert.ok(moduleSource.includes("isSameOriginRequest(req)"));
  assert.ok(routesSource.includes("registerGmailOAuthRoutes(app)"));
  for (const endpoint of [
    "/api/internal/gmail/worker/claim", "/api/internal/gmail/worker/connection",
    "/api/internal/gmail/worker/access-token", "/api/internal/gmail/worker/history-page",
    "/api/internal/gmail/worker/heartbeat", "/api/internal/gmail/worker/triage-result",
    "/api/internal/gmail/worker/complete", "/api/internal/gmail/worker/fail",
  ]) assert.ok(moduleSource.includes(endpoint), endpoint);
  assert.ok(moduleSource.includes("timingSafeEqual"));
});

test("Durable worker leases serialize per mailbox and history cursors advance only after successful results", () => {
  for (const value of [
    "FOR UPDATE SKIP LOCKED", "lease_attempts_exhausted", "claimGmailPubSubEvents",
    "renewGmailWatchForWorker", "fetchGmailHistoryPageForWorker",
    "advanceGmailHistoryCursorForWorker", "GMAIL_HISTORY_CURSOR_EXPIRED",
    "renewGmailPubSubLease", "sync_lease_expires_at",
  ]) assert.ok(moduleSource.includes(value), value);
});

test("Command Center shows only owner-scoped minimized triage results", () => {
  assert.ok(dashboardHtml.includes("gmail-triage-results"));
  assert.ok(dashboardJs.includes("/api/integrations/gmail/triage"));
  assert.ok(dashboardJs.includes("row.executive_summary"));
  assert.ok(dashboardJs.includes('credentials: "same-origin"'));
  assert.ok(dashboardJs.includes('method: "DELETE"'));
});
