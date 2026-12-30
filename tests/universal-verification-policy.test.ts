import assert from "node:assert/strict";
import test from "node:test";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { failingTestDetails, persistVerificationLog, summarizeVerificationOutput } from "../shared/universal-verification-diagnostics.js";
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
