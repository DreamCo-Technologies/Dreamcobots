import assert from "node:assert/strict";
import test from "node:test";
import { isResourceInventorySource } from "../tools/generate_buddy_success_program.ts";

test("curriculum generator support files do not pollute public resource inventory", () => {
  for (const name of [
    "build_all_65_courses.py",
    "test_build_all_65_courses.py",
    "PROPOSED_65_LANE_CURRICULUM_GENERATOR.md",
    "proposed-65-lane-curriculum.json",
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
