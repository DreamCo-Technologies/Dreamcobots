import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const routes = fs.readFileSync("server/routes.ts", "utf8");
const complaintModule = fs.readFileSync("server/buddy-complaints.ts", "utf8");

test("Buddy complaint writes require same-origin OAuth and strict bounded validation", () => {
  const start = routes.indexOf('app.post("/api/buddy/complaints"');
  const end = routes.indexOf('app.get("/api/buddy/complaints"', start);
  assert.ok(start >= 0 && end > start);
  const block = routes.slice(start, end);
  assert.match(block, /isSameOriginRequest\(req\)/);
  assert.match(block, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(block, /buddyComplaintSubmissionSchema\.safeParse\(req\.body\)/);
  assert.match(block, /withBuddyConversationOwner\(identity\.ownerId/);
  assert.match(block, /recordType:\\s*"buddy_complaint"/);
  assert.match(block, /onConflictDoUpdate/);
  assert.match(block, /jsonb_build_object/);
  assert.match(block, /occurrenceCount/);
  assert.doesNotMatch(block, /tx\.select\(\)\.from\(commandCenterRecords\)/);
  assert.match(block, /503/);
  assert.doesNotMatch(block, /openai|anthropic|fetch\(/i);
});

test("Buddy complaint reads are authenticated, owner-scoped, private, and bounded", () => {
  const start = routes.indexOf('app.get("/api/buddy/complaints"');
  const end = routes.indexOf("const localTestEntitlement", start);
  assert.ok(start >= 0 && end > start);
  const block = routes.slice(start, end);
  assert.match(block, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(block, /withBuddyConversationOwner\(identity\.ownerId/);
  assert.match(block, /record_type = 'buddy_complaint'/);
  assert.match(block, /limit\(100\)/);
  assert.match(block, /Cache-Control.*no-store, private/);
  assert.doesNotMatch(block, /db\.(?:select|insert|delete)/);
});

test("complaint payloads redact secrets and cannot self-authorize training", () => {
  assert.match(complaintModule, /redactComplaintText/);
  assert.match(complaintModule, /trainingEligible: false/);
  assert.match(complaintModule, /ownerScoped: true/);
  assert.match(complaintModule, /rawRequestNotLogged: true/);
});
