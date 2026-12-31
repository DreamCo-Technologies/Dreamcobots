import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const app = fs.readFileSync("website/command-center/app.js", "utf8");

test("Command Center complaint form uses the authenticated same-origin Buddy API", () => {
  const start = app.indexOf('if (current === "Complaints")');
  const end = app.indexOf('if (current === "Governance")', start);
  assert.ok(start >= 0 && end > start);
  const panel = app.slice(start, end);
  assert.match(panel, /fetch\("\/api\/buddy\/complaints"/);
  assert.match(panel, /method: "POST"/);
  assert.match(panel, /credentials: "same-origin"/);
  assert.match(panel, /consentToDiagnostics/);
  assert.match(panel, /complaint-title/);
  assert.match(panel, /complaint-details/);
});

test("Command Center complaint history escapes returned text and fails closed", () => {
  assert.match(app, /const escapeComplaint =/);
  assert.match(app, /escapeComplaint\(item\.title\)/);
  assert.match(app, /escapeComplaint\(item\.details\)/);
  assert.match(app, /item\.repairStatus/);
  assert.match(app, /item\.verificationStatus/);
  assert.match(app, /Sign in to view your private complaint history/);
  assert.match(app, /Private complaint history is not connected on this host/);
});

// The local export is separate from the authenticated private submission path.
test("Command Center opens the local failure report without sending private intake", () => {
  const start = app.indexOf('if (current === "Complaints")');
  const end = app.indexOf('if (current === "Governance")', start);
  const panel = app.slice(start, end);
  assert.match(panel, /href="buddy-failure-report\.html"/);
  assert.match(panel, /No sign-in or external submission is required for local export/);
  assert.ok(fs.existsSync("website/buddy-failure-report.html"));
  assert.match(panel, /fetch\("\/api\/buddy\/complaints"/);
});
