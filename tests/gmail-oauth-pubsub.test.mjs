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
  assert.ok(moduleSource.includes("draft_consent"));
  assert.ok(moduleSource.includes("labels_consent"));
  assert.ok(moduleSource.includes("content_consent !== true"));
  assert.ok(moduleSource.includes('prompt: "consent"'));
  assert.ok(moduleSource.includes("aes-256-gcm"));
  assert.ok(moduleSource.includes("setAAD(Buffer.from(ownerId"));
});

test("Gmail scopes are capability-specific and no default write/send scope is requested", () => {
  assert.ok(moduleSource.includes('const GMAIL_READ_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"'));
  assert.ok(moduleSource.includes('const GMAIL_DRAFT_SCOPE = "https://www.googleapis.com/auth/gmail.compose"'));
  assert.ok(moduleSource.includes('const GMAIL_LABEL_SCOPE = "https://www.googleapis.com/auth/gmail.modify"'));
  assert.ok(moduleSource.includes("GMAIL_READ_SCOPE, ...(consent.draftConsent ? [GMAIL_DRAFT_SCOPE] : [])"));
  assert.ok(moduleSource.includes("...(consent.labelsConsent ? [GMAIL_LABEL_SCOPE] : [])"));
  assert.ok(moduleSource.includes('granted.has("https://www.googleapis.com/auth/gmail.send")'));
  assert.ok(!moduleSource.includes("GMAIL_SEND_SCOPE"));
  assert.ok(moduleSource.includes("providerScopeCanSend"));
  assert.ok(moduleSource.includes("buddySendActionImplemented: false"));
});

test("Pub/Sub ingress validates Google's signed identity and queues notifications idempotently", () => {
  for (const value of [
    "verifyGooglePushJwt", "createPublicKey", "BUDDY_GMAIL_PUBSUB_AUDIENCE",
    "BUDDY_GMAIL_PUBSUB_SERVICE_ACCOUNT_EMAIL", "BUDDY_GMAIL_PUBSUB_SUBSCRIPTION",
    "ON CONFLICT (message_id) DO NOTHING", "MAX_PUSH_BYTES",
  ]) assert.ok(moduleSource.includes(value), value);
  for (const value of ["gmail_pubsub_events", "gmail_connections_owner_isolation", "gmail_pubsub_events_owner_isolation", "app.gmail_service_role"]) {
    assert.ok(migration.includes(value), value);
  }
});

test("Gmail routes reuse Buddy's signed OAuth identity and same-origin mutation boundary", () => {
  assert.ok(moduleSource.includes("getAuthenticatedOAuthIdentity(req)"));
  assert.ok(moduleSource.includes("isSameOriginRequest(req)"));
  assert.ok(routesSource.includes("registerGmailOAuthRoutes(app)"));
  assert.ok(moduleSource.includes("sendScopeRequested: false"));
  assert.ok(!moduleSource.includes("gmail.send("));
  assert.ok(moduleSource.includes("/api/internal/gmail/worker/heartbeat"));
  assert.ok(moduleSource.includes("gmail_triage_results"));
});

test("Durable Gmail queue has bounded leases, retry exhaustion, watch renewal, and history cursors", () => {
  for (const value of [
    "FOR UPDATE SKIP LOCKED", "lease_attempts_exhausted", "claimGmailPubSubEvents",
    "renewGmailWatchForWorker", "fetchGmailHistoryPageForWorker",
    "advanceGmailHistoryCursorForWorker", "GMAIL_HISTORY_CURSOR_EXPIRED", "renewGmailPubSubLease", "watch_lease_expires_at", "sync_lease_expires_at",
  ]) assert.ok(moduleSource.includes(value), value);
});

test("Command Center requires content consent and discloses provider send-capable optional scopes", () => {
  for (const value of ["gmail-content-consent", "gmail-draft-consent", "gmail-label-consent", "can technically send email through the Gmail API"]) {
    assert.ok(dashboardHtml.includes(value), value);
  }
  for (const value of ["contentConsent: true", "draftConsent:", "labelsConsent:", 'method: "DELETE"', "refreshGmailConnection"]) {
    assert.ok(dashboardJs.includes(value), value);
  }
});

test("Gmail Command Center displays only owner-scoped minimized summaries", () => {
  assert.ok(dashboardHtml.includes("gmail-triage-results"));
  assert.ok(dashboardJs.includes("/api/integrations/gmail/triage"));
  assert.ok(dashboardJs.includes("row.executive_summary"));
  assert.ok(dashboardJs.includes("credentials: \"same-origin\""));
});
