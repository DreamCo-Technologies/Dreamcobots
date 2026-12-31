import assert from "node:assert/strict";
import test from "node:test";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { failingTestDetails, persistVerificationLog, summarizeVerificationOutput } from "../shared/universal-verification-diagnostics.js";
import { allVerificationChecksPassed, inspectTestSkips, scopeSkip } from "../shared/universal-verification-skip-audit.js";
import type { VerificationExpectation } from "../shared/universal-verification-contract.js";
import { isVerificationRunSuccessful } from "../shared/universal-verification-policy.js";

test("quick mode passes completed selected checks without claiming merge readiness", () => {
  assert.equal(isVerificationRunSuccessful({
    mode: "quick",
    failed: 0,
    blocked: 0,
    mergeReady: false,
    productionReady: false,
  }), true);
});

test("quick mode fails any selected failure or blocked check", () => {
  assert.equal(isVerificationRunSuccessful({
    mode: "quick",
    failed: 1,
    blocked: 0,
    mergeReady: false,
    productionReady: false,
  }), false);
  assert.equal(isVerificationRunSuccessful({
    mode: "quick",
    failed: 0,
    blocked: 1,
    mergeReady: false,
    productionReady: false,
  }), false);
});

test("ci and full modes retain their stronger readiness gates", () => {
  assert.equal(isVerificationRunSuccessful({
    mode: "ci",
    failed: 0,
    blocked: 0,
    mergeReady: true,
    productionReady: false,
  }), true);
  assert.equal(isVerificationRunSuccessful({
    mode: "full",
    failed: 0,
    blocked: 0,
    mergeReady: true,
    productionReady: false,
  }), false);
});

test("verification diagnostics preserve complete failure output in an artifact-ready log", () => {
  const root = mkdtempSync(join(tmpdir(), "dreamco-verification-"));
  try {
    const output = "first line\nnot ok 7 - a representative regression\nfull stack details";
    const path = persistVerificationLog(root, "governed-tests", output);
    assert.equal(readFileSync(path, "utf8"), output);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test("verification diagnostics reject unsafe expectation IDs", () => {
  const root = mkdtempSync(join(tmpdir(), "dreamco-verification-"));
  try {
    assert.throws(() => persistVerificationLog(root, "../escape", "output"), /Invalid verification expectation ID/);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test("repository inventory audit runs before governed tests can create workspace artifacts", () => {
  const source = readFileSync(new URL("../tools/run_universal_verification.ts", import.meta.url), "utf8");
  const audit = source.indexOf('id: "repository-audit"');
  const governed = source.indexOf('id: "governed-tests"');
  assert.notEqual(audit, -1);
  assert.notEqual(governed, -1);
  assert.ok(audit < governed);
});

test("failing test entries survive when the end of the log is all passes", () => {
  const passes = Array.from({ length: 5000 }, (_, index) => `ok ${index + 2} - later pass`).join("\n");
  const details = failingTestDetails(`not ok 1 - early failure\n  error: 'boom'\n${passes}`);
  assert.match(details, /early failure/);
  assert.match(details, /boom/);
  assert.doesNotMatch(details, /later pass/);
  assert.equal(failingTestDetails(passes), "");
});


test("verification summary preserves failure blocks before the tail", () => {
  const noise = Array.from({ length: 4000 }, (_, index) => "noise " + index).join("\n");
  const output = [
    "header",
    noise,
    "not ok 7 - a representative regression",
    "  error: AssertionError",
    "  stack: useful failure details",
    "# fail 13",
    "final summary",
  ].join("\n");
  const summary = summarizeVerificationOutput(output, 4000);
  assert.match(summary, /not ok 7 - a representative regression/);
  assert.match(summary, /AssertionError/);
  assert.match(summary, /# fail 13/);
  assert.match(summary, /final summary/);
});

test("verification diagnostics redact credentials before persisting", () => {
  const root = mkdtempSync(join(tmpdir(), "dreamco-verification-"));
  try {
    const output = [
      "ghp" + "_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456",
      "Authorization: Bearer abcdefghijklmnopqrstuvwxyz012345",
      "password=example-secret-value",
    ].join("\n");
    const path = persistVerificationLog(root, "governed-tests", output);
    const saved = readFileSync(path, "utf8");
    assert.doesNotMatch(saved, /ghp_/);
    assert.doesNotMatch(saved, /abcdefghijklmnopqrstuvwxyz012345/);
    assert.doesNotMatch(saved, /example-secret-value/);
    assert.match(saved, /REDACTED/);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test("failing test details are redacted before they are printed", () => {
  const details = failingTestDetails("not ok 1 - early failure\n  error: password=example-secret-value");
  assert.match(details, /early failure/);
  assert.doesNotMatch(details, /example-secret-value/);
});

const testExpectation: VerificationExpectation = {
  id: "fleet-e2e", owner: "fleet", level: "e2e",
  description: "Representative deferred check", command: "npm run buddy:fleet:e2e",
  requiredForMerge: false, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 3600,
};

test("merge-scope deferral is explicit and full mode selects the same check", () => {
  const skipped = scopeSkip("ci", testExpectation);
  assert.equal(skipped?.reason, "merge_scope");
  assert.equal(skipped?.disposition, "scope_deferred");
  assert.equal(skipped?.owner, "fleet");
  assert.match(skipped?.nextAction ?? "", /full verification/);
  assert.equal(scopeSkip("full", testExpectation), null);
  assert.equal(scopeSkip("production", testExpectation), null);
  assert.equal(scopeSkip("quick", testExpectation)?.reason, "quick_scope");
});

test("nested skip investigations distinguish setup failures, optional fixtures and unknown reasons", () => {
  const report = inspectTestSkips(testExpectation, [
    "ok 2 - private fixture # SKIP DATABASE_ADMIN_URL and BUDDY_APP_DATABASE_URL are required",
    "ok 3 - no reason # SKIP",
    "ok 4 - boot # SKIP server/routes.ts cannot be imported on this base commit: private sample",
    "# skipped 3",
    "﹣ local case (0.09ms) # DATABASE_ADMIN_URL is required",
    "ℹ skipped 1",
    "Skipped optional SQL migration (requires unavailable extension \"vector\"): fixture.sql",
    "3 passed, 2 skipped in 0.5s",
    "SKIPPED [1] tests/test_x.py: optional dependency not installed",
    "5 passed, 1 skipped in 0.5s",
    "test_case (test_mod) ... skipped 'missing dependency'",
    "OK (skipped=1)",
  ].join("\n"));
  assert.deepEqual(report.observations.map(row => [row.reason, row.count]), [
    ["missing_setup", 1], ["unexplained_skip", 1], ["broken_test_setup", 1],
    ["missing_setup", 1], ["optional_extension", 1], ["unexplained_skip", 2], ["missing_setup", 1], ["missing_setup", 1],
  ]);
  assert.ok(report.observations.every(row => row.disposition === "investigate"));
  assert.equal(report.omittedObservationCount, 0);
  assert.doesNotMatch(JSON.stringify(report), /private sample|DATABASE_ADMIN_URL|fixture.sql/);
});

test("summary-only and capped skip evidence remain explicit", () => {
  const summaries = inspectTestSkips(testExpectation, "# skipped 7\nOK (skipped=2)");
  assert.deepEqual(summaries.observations.map(row => row.count), [7, 2]);
  const capped = inspectTestSkips(testExpectation, Array.from({ length: 1003 }, (_, i) => `ok ${i + 1} - example # SKIP`).join("\n"));
  assert.equal(capped.observations.length, 1000);
  assert.equal(capped.omittedObservationCount, 3);
});

test("full software verification comes only from exact complete results, not an empty or duplicate set", () => {
  const second = { ...testExpectation, id: "connections" };
  const expected = [testExpectation, second];
  const actual = expected.map(item => ({ expectationId: item.id, state: "passed" }));
  assert.equal(allVerificationChecksPassed(expected, actual), true);
  assert.equal(allVerificationChecksPassed([], []), false);
  assert.equal(allVerificationChecksPassed(expected, [actual[0]]), false);
  assert.equal(allVerificationChecksPassed(expected, [actual[0], actual[0]]), false);
  assert.equal(allVerificationChecksPassed(expected, [actual[0], { ...actual[1], state: "skipped" }]), false);
  assert.equal(isVerificationRunSuccessful({ mode: "full", failed: 0, blocked: 0, skipped: 0,
    mergeReady: true, productionReady: false, softwareVerified: allVerificationChecksPassed(expected, actual) }), true);
});
