import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const html = fs.readFileSync("website/buddy-interface-studio.html", "utf8");
const script = fs.readFileSync("website/buddy-interface-studio.js", "utf8");
const source = JSON.parse(fs.readFileSync("config/buddy/interface-ecosystem.v1.json", "utf8"));
const published = JSON.parse(fs.readFileSync("website/data/buddy-interface-ecosystem.json", "utf8"));
const nav = fs.readFileSync("website/nav.js", "utf8");
const buddy = fs.readFileSync("website/buddy.html", "utf8");

test("Pages interface studio publishes the exact canonical 50-mode registry", () => {
  assert.deepEqual(published, source);
  assert.equal(published.features.length, 50);
  assert.equal(published.features.filter(x => x.collection === "business_first").length, 25);
  assert.equal(published.features.filter(x => x.collection === "revolutionary").length, 25);
  assert.match(script, /data\/buddy-interface-ecosystem\.json/);
});

test("studio exposes accessible search, collection and category filters plus a detail workspace", () => {
  for (const id of ["bis-search", "bis-collection", "bis-category", "bis-grid", "bis-detail", "bis-count"]) {
    assert.match(html, new RegExp('id="' + id + '"'));
  }
  assert.match(html, /aria-live="polite"/);
  assert.match(html, /Buddy Interface Studio/);
  assert.match(nav, /buddy-interface-studio\.html/);
  assert.match(buddy, /buddy-interface-studio\.html/);
});

test("every selected mode can produce a local-only typed task brief without executing actions", () => {
  assert.match(script, /dreamco\.buddy\.interface_task_brief\.v1/);
  assert.match(script, /execution_status: "not_submitted"/);
  assert.match(script, /No provider, account, agent, or external action was invoked/);
  assert.match(script, /Prepare task brief/);
  assert.match(script, /required_dependencies: item\.dependencies/);
});

test("registry data is rendered as text nodes and status never upgrades catalog entries to production", () => {
  assert.doesNotMatch(script, /\.innerHTML\s*=/);
  assert.match(script, /textContent/);
  assert.match(script, /Lifecycle: " \+ item\.lifecycle_status/);
  assert.match(script, /objectiveLabel\.htmlFor = "bis-objective"/);
  assert.match(script, /item\\.evidence_status\\.replaceAll/);
  assert.match(script, /credentials: "same-origin"/);
  assert.match(script, /cache: "no-store"/);
});
