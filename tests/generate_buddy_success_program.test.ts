import assert from "node:assert/strict";
import test from "node:test";
import { execFileSync } from "node:child_process";
import { mkdtempSync, mkdirSync, writeFileSync, symlinkSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve } from "node:path";
import {
  buildBuddySuccessProgram,
  isResourceInventoryDirectory,
  isResourceInventorySource,
  trackedResourceInventorySources,
} from "../tools/generate_buddy_success_program.ts";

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
    ".git", ".cache", ".next", ".venv", "attached_assets", "build", "coverage",
    "dist", "logs", "node_modules", "out", "playwright-report", "reports",
    "target", "test-results", "tmp",
  ]) {
    assert.equal(isResourceInventoryDirectory(name), false, name);
  }
  assert.equal(isResourceInventoryDirectory("docs"), true);
  assert.equal(isResourceInventoryDirectory("foundry"), true);
});


test("resource inventory uses only tracked regular files under its Git root", () => {
  const root = mkdtempSync(resolve(tmpdir(), "buddy-resource-inventory-"));
  try {
    execFileSync("git", ["init", "-q", root]);
    mkdirSync(resolve(root, "docs"));
    mkdirSync(resolve(root, "config", "generated"), { recursive: true });
    mkdirSync(resolve(root, "reports"));
    for (const path of ["docs/tracked.md", "docs/private-untracked.md", "config/generated/output.json", "reports/temporary.md"]) {
      writeFileSync(resolve(root, path), "Synthetic text\n");
    }
    symlinkSync("private-untracked.md", resolve(root, "docs", "tracked-link.md"));
    execFileSync("git", ["-C", root, "add", "--", "docs/tracked.md", "docs/tracked-link.md", "config/generated/output.json", "reports/temporary.md"]);
    assert.deepEqual(trackedResourceInventorySources(root), [resolve(root, "docs/tracked.md")]);
    // Reject a worktree file replaced by a symlink, even when its index mode is regular.
    rmSync(resolve(root, "docs/tracked.md"));
    symlinkSync("private-untracked.md", resolve(root, "docs/tracked.md"));
    assert.deepEqual(trackedResourceInventorySources(root), []);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});


test("non-resolvable fixture hosts are not public resource candidates", () => {
  const inventory = buildBuddySuccessProgram().resource_inventory;
  assert.ok(inventory.resources.some(resource => resource.host === "github.com"));
  assert.ok(inventory.resources.every(resource => !resource.host.endsWith(".invalid")));
  assert.ok(inventory.resources.every(resource => resource.verified_live === false));
});
