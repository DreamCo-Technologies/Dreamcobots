import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const html = readFileSync(new URL("../public_radar/index.html", import.meta.url), "utf8");

test("public radar viewer has no remote scripts or stylesheet dependencies", () => {
  assert.doesNotMatch(html, /<script[^>]+src=/i);
  assert.doesNotMatch(html, /<link[^>]+href=["']https?:/i);
  assert.doesNotMatch(html, /https?:\/\//i);
});

test("public radar viewer uses text-only DOM insertion", () => {
  assert.match(html, /textContent/);
  assert.doesNotMatch(html, /\.innerHTML\s*=|document\.write\s*\(|\beval\s*\(/i);
});

test("public radar viewer fetches only the four allow-listed local feeds", () => {
  for (const name of ["fleet_health.json", "model_leaderboard.json", "data_factory_stats.json", "capability_catalog.json"]) {
    assert.ok(html.includes(name), "missing feed " + name);
  }
  assert.match(html, /fetch\("\.\/"\+name/);
  assert.doesNotMatch(html, /fetch\(["']https?:/i);
});

test("public radar viewer preserves unknown values and readiness truth boundaries", () => {
  assert.match(html, /"—"/);
  assert.match(html, /Unknown values remain unknown/);
  assert.match(html, /not production certification/);
  assert.match(html, /GitHub Pages is not enabled/);
});


test("public radar reports a limited workflow window and manual approvals", () => {
  assert.match(html, /limited observation window/);
  assert.match(html, /awaiting approval/);
  assert.match(html, /No workflow evidence/);
  assert.match(html, /action_required_count/);
  assert.doesNotMatch(html, /success_count\|\|0/);
});
