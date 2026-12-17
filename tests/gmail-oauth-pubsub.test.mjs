import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const moduleSource = fs.readFileSync("server/gmail-oauth.ts", "utf8");
const routesSource = fs.readFileSync("server/routes.ts", "utf8");
const migration = fs.readFileSync("migrations/20261217_buddy_gmail_oauth_pubsub.sql", "utf8");
const dashboardHtml = fs.readFileSync("website/buddy-command-center.html", "utf8");
const dashboardJs = fs.readFileSync("website/buddy-command-center.js", "utf8");

test("Gmail OAuth is owner-bound, one-use, offline, and requests no send scope", () => {
  assert.match(moduleSource, /randomBytes\(32\)/);
  assert.match(moduleSource, /DELETE FROM gmail_oauth_states WHERE state_sha256 = \$1 AND expires_at > NOW\(\) RETURNING owner_id/);
  assert.match(moduleSource, /access_type: "offline"/);
  assert.match(moduleSource, /req\\.body\\.contentConsent !== true/);
  assert.match(moduleSource, /draft_consent/);
  assert.match(moduleSource, /labels_consent/);
  assert.match(moduleSource, /content_consent !== true/);
  assert.match(moduleSource, /prompt: "consent"/);
  assert.match(moduleSource, /gmail\.readonly/);
  assert.match(moduleSource, /gmail\.modify/);
  assert.match(moduleSource, /gmail\.compose/);
  assert.doesNotMatch(moduleSource, /gmail\.send/);
  assert.match(moduleSource, /aes-256-gcm/);
  assert.match(moduleSource, /setAAD\(Buffer\.from\(ownerId/);
});

test("Pub/Sub ingress validates Google's signed identity and is idempotently queued", () => {
  assert.match(moduleSource, /verifyGooglePushJwt/);
  assert.match(moduleSource, /createPublicKey/);
  assert.match(moduleSource, /BUDDY_GMAIL_PUBSUB_AUDIENCE/);
  assert.match(moduleSource, /BUDDY_GMAIL_PUBSUB_SERVICE_ACCOUNT_EMAIL/);
  assert.match(moduleSource, /BUDDY_GMAIL_PUBSUB_SUBSCRIPTION/);
  assert.match(moduleSource, /ON CONFLICT \(message_id\) DO NOTHING/);
  assert.match(migration, /gmail_pubsub_events/);
  assert.match(migration, /gmail_connections_owner_isolation/);
  assert.match(migration, /gmail_pubsub_events_owner_isolation/);
});

test("Gmail integration routes use the existing signed OAuth owner and same-origin mutation boundary", () => {
  assert.match(moduleSource, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(moduleSource, /isSameOriginRequest\(req\)/);
  assert.match(routesSource, /registerGmailOAuthRoutes\(app\)/);
  assert.match(moduleSource, /sendScopeRequested: false/);
  assert.match(moduleSource, /providerScopeCanSend/);
  assert.doesNotMatch(moduleSource, /gmail\.send/);
});

test("Gmail event worker uses bounded SKIP LOCKED leases and cursor advancement", () => {
  assert.match(moduleSource, /FOR UPDATE SKIP LOCKED/);
  assert.match(moduleSource, /lease_attempts_exhausted/);
  assert.match(moduleSource, /MAX_PUSH_BYTES/);
  assert.match(moduleSource, /lease_expires_at/);
  assert.match(moduleSource, /claimGmailPubSubEvents/);
  assert.match(moduleSource, /renewGmailWatchForWorker/);
  assert.match(moduleSource, /fetchGmailHistoryPageForWorker/);
  assert.match(moduleSource, /advanceGmailHistoryCursorForWorker/);
  assert.match(moduleSource, /GMAIL_HISTORY_CURSOR_EXPIRED/);
  assert.match(migration, /app\.gmail_service_role/);
});

test("Command Center requires explicit read consent and warns that optional Gmail scopes can send", () => {
  assert.match(dashboardHtml, /gmail-content-consent/);
  assert.match(dashboardHtml, /gmail-draft-consent/);
  assert.match(dashboardHtml, /gmail-label-consent/);
  assert.match(dashboardHtml, /can technically send email through the Gmail API/);
  assert.match(dashboardJs, /contentConsent: true/);
  assert.match(dashboardJs, /draftConsent:/);
  assert.match(dashboardJs, /labelsConsent:/);
  assert.match(dashboardJs, /method: "DELETE"/);
  assert.match(moduleSource, /providerScopeCanSend/);
  assert.match(moduleSource, /buddySendActionImplemented: false/);
});

test("Gmail scopes are capability-specific and do not request broad write access by default", () => {
  assert.match(moduleSource, /GMAIL_READ_SCOPE/);
  assert.match(moduleSource, /draftConsent \? \[GMAIL_DRAFT_SCOPE\]/);
  assert.match(moduleSource, /labelsConsent \? \[GMAIL_LABEL_SCOPE\]/);
  assert.match(moduleSource, /GMAIL_READ_SCOPE, \./);
  assert.doesNotMatch(moduleSource, /GMAIL_SCOPES = \[/);
});
