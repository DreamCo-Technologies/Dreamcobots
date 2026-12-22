import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const html = await readFile(new URL("../website/fortnite-companion.html", import.meta.url), "utf8");
const js = await readFile(new URL("../website/buddy-fortnite.js", import.meta.url), "utf8");

test("Fortnite companion exposes coach, Creative, and match journal workflows", () => {
  for (const id of ["coach-open", "creative-prompt", "verse-download", "match-form", "export-csv", "clear-matches"]) {
    assert.match(html, new RegExp('id="' + id + '"'));
  }
  assert.match(html, /Xbox One X/);
  assert.match(html, /phone as a second screen/);
});

test("match journal is local-only and validates numeric results", () => {
  assert.match(js, /dreamco\.buddy\.fortnite\.matches\.v1/);
  assert.match(js, /Number\.isInteger\(placement\)/);
  assert.match(js, /Number\.isInteger\(eliminations\)/);
  assert.match(html, /stored only in this browser on this device/i);
});

test("companion does not claim live telemetry or store Epic credentials", () => {
  assert.match(html, /does not read live gameplay/i);
  assert.match(html, /Do not enter Epic passwords, access tokens/i);
  assert.match(js, /Do not claim live access to my match, screen, account, or telemetry/);
  assert.doesNotMatch(js, /epic.*password|authorization:\s*Bearer/i);
});

test("Creative workflow downloads a Verse starter without claiming compilation", () => {
  assert.match(js, /buddy_fortnite_device := class\(creative_device\)/);
  assert.match(js, /Compile and test it in UEFN before use/);
});
