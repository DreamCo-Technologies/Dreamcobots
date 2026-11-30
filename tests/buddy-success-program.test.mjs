import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

test("Buddy Success public program projection matches its canonical generated JSON", () => {
  const source = readFileSync("website/data/buddy-success-program.js", "utf8");
  const canonical = JSON.parse(readFileSync("config/generated/buddy_success_program.json", "utf8"));
  const context = { window: {} };
  vm.runInNewContext(source, context);
  const published = context.window.BUDDY_SUCCESS_PROGRAM;
  assert.ok(published);
  assert.deepEqual(JSON.parse(JSON.stringify(published)), canonical);
  assert.equal(published.truth_contract.external_resource_reference_means_connected, false);
  assert.equal(published.summary.verified_live_resource_hosts, 0);
});
