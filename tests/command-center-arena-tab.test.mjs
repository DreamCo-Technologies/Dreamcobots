import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const app = fs.readFileSync("website/command-center/app.js", "utf8");

test("Command Center exposes an Arena tab backed by the evidence projection", () => {
  assert.match(app, /"Arena"/);
  assert.match(app, /data\/command-center\/benchmarks\.json/);
  assert.match(app, /benchmarkBundle\.language_arena/);
  assert.match(app, /cache: "no-store"/);
  assert.match(app, /No published evidence snapshot is available/);
});

test("Arena leaderboard distinguishes unavailable, legacy, and verified evidence", () => {
  assert.match(app, /data\.status !== "evidence_available"/);
  assert.match(app, /item\.elo_rating == null \? "Not rated"/);
  assert.match(app, /item\.peak_rss_status === "MEASURED" && item\.peak_rss_bytes != null \? safe\(item\.peak_rss_bytes\) \+ " bytes" : "Unavailable"/);
  assert.match(app, /item\.peak_rss_status === "MEASURED"/);
  assert.match(app, /item\.score == null \? "Unavailable"/);
  assert.match(app, /safe\(item\.source_commit\)/);
  assert.doesNotMatch(app, /safe\(item\.test_input_sha256\)/);
});

test("Arena leaderboard escapes data before rendering HTML", () => {
  assert.match(app, /const safe = \(value\) => String\(value \?\? ""\)\.replace/);
  assert.match(app, /safe\(item\.owner_repo\)/);
  assert.match(app, /safe\(challenge\.challenge_id\)/);
});
