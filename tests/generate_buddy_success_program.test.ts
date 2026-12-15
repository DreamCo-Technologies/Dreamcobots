import assert from "node:assert/strict";
import test from "node:test";
import {
  canonicalFleetDivisions,
  isResourceInventoryDirectory,
  isResourceInventorySource,
} from "../tools/generate_buddy_success_program.ts";

test("supplemental portfolios never leak into the canonical 45-division success program", () => {
  const canonical = { name: "DreamRetail", profile_count: 12, api_candidate_count: 0 };
  const supplemental = { name: "DreamAffiliate", profile_count: 5, api_candidate_count: 0 };
  const result = canonicalFleetDivisions({
    divisions: [canonical, supplemental, canonical],
    supplemental_divisions: [supplemental],
  });
  assert.deepEqual(result.map((division) => division.name), ["DreamRetail"]);
});

test("curriculum generator support files do not pollute public resource inventory", () => {
  for (const name of [
    "build_all_65_courses.py",
    "test_build_all_65_courses.py",
    "PROPOSED_65_LANE_CURRICULUM_GENERATOR.md",
    "proposed-65-lane-curriculum.json",
    "BIOMED_45M_DIVISION_ID_MIGRATION.md",
  ]) {
    assert.equal(isResourceInventorySource(name), false, name);
  }
});

test("normal product and implementation source files remain in inventory", () => {
  assert.equal(isResourceInventorySource("bot_runtime.ts"), true);
  assert.equal(isResourceInventorySource("buddy-guide.md"), true);
  assert.equal(isResourceInventorySource("bot-registry.json"), true);
  assert.equal(isResourceInventorySource("package-lock.json"), false);
});


test("generated and transient build folders do not enter the public resource inventory", () => {
  for (const name of [
    ".git", ".cache", ".next", ".pytest_cache", ".tox", "__pycache__", ".venv",
    "attached_assets", "build", "compiled_bots", "coverage", "dist", "fixtures",
    "logs", "node_modules", "out", "playwright-report", "reports", "systems",
    "target", "test-results", "testdata", "tests", "tmp",
  ]) {
    assert.equal(isResourceInventoryDirectory(name), false, name);
  }
  assert.equal(isResourceInventoryDirectory("docs"), true);
  assert.equal(isResourceInventoryDirectory("foundry"), true);
});
