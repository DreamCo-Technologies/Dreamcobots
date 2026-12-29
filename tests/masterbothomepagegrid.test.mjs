import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
test("homepage distinguishes registrations from verified training readiness",()=>{
  const view=fs.readFileSync("client/src/components/MasterBotHomepageGrid.tsx","utf8");
  assert.ok(view.includes("Routing and training readiness require verified evidence."));
  assert.ok(!view.includes("ready for routing and benchmark training"));
});
