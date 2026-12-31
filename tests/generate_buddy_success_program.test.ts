import assert from "node:assert/strict";
import test from "node:test";
import {
  buildBuddySuccessProgram,
  isResourceInventoryDirectory,
  isResourceInventorySource,
} from "../tools/generate_buddy_success_program.ts";

test("curriculum generator support files do not pollute public resource inventory", () => {
  for (const name of [
    "build_all_65_courses.py",
    "test_build_all_65_courses.py",
    "PROPOSED_65_LANE_CURRICULUM_GENERATOR.md",
    "proposed-65-lane-curriculum.json",
    "BIOMED_45M_DIVISION_ID_MIGRATION.md",
    "generate_buddy_success_program.test.ts",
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
    ".git", ".cache", ".next", ".venv", "attached_assets", "build", "coverage",
    "dist", "logs", "node_modules", "out", "playwright-report", "reports",
    "target", "test-results", "tmp",
  ]) {
    assert.equal(isResourceInventoryDirectory(name), false, name);
  }
  assert.equal(isResourceInventoryDirectory(".buddy-local"), false);
  assert.equal(isResourceInventoryDirectory("docs"), true);
  assert.equal(isResourceInventoryDirectory("foundry"), true);
});


test("inventory ignores its own fixtures and does not certify references", () => {
  const program = buildBuddySuccessProgram();
  const fixture = new URL("https://buddy-success-fixture-only.invalid").hostname;
  assert.ok(!program.resource_inventory.resources.some((resource) => resource.host === fixture));
  assert.ok(program.resource_inventory.resources.every((resource) => !resource.verified_live && resource.health_check_evidence === null));
  assert.equal(program.summary.verified_live_resource_hosts, 0);
  assert.equal(program.summary.production_ready_divisions, 0);
});
