import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

for (const path of ["command-center/app.js", "website/command-center/app.js"]) {
  const source = fs.readFileSync(path, "utf8");
  test(path + " exposes evidence-backed Markdown status percentages", () => {
    assert.match(source, /"Docs"/);
    assert.match(source, /documentation-status\.json/);
    assert.match(source, /classification_coverage_percent/);
    assert.match(source, /needs_testing/);
    assert.match(source, /exact current commit/);
  });
  test(path + " sends the Vibe builder's actual API contract", () => {
    assert.match(source, /project_name:/);
    assert.match(source, /domain:/);
    assert.match(source, /vibe_prompt:/);
    assert.match(source, /constraints: \[\]/);
    assert.match(source, /Download project ZIP/);
    assert.match(source, /Scaffolding is not a passing test/);
    assert.doesNotMatch(source, /JSON\.stringify\(\{ mode: document\.getElementById/);
  });
}
