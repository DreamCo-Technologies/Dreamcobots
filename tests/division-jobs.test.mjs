import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
await import("../website/skill-sim.js");
const S = globalThis.DreamSkill;
const read = (p) => JSON.parse(readFileSync(new URL(`../${p}`, import.meta.url), "utf8"));
const { sims } = read("website/data/division-jobs.json");
const divisions = read("config/generated/masterbot-55-domain-crosswalk.json").domains.map((d) => d.domain_id);

test("every division has at least one practice job", () => {
  assert.equal(divisions.length, 55);
  for (const id of divisions) assert.ok(sims.some((job) => job.division === id), id);
});

test("every division job passes its checks and the robot player finishes it cleanly", () => {
  for (const job of sims) {
    assert.deepEqual(S.check(job), [], job.id);
    assert.equal(S.playtest(job).ok, true, job.id);
    for (const step of job.steps) assert.ok(step.why.length > 20, `${job.id}: a step's reason is too thin`);
  }
});

test("job ids are unique", () => {
  assert.equal(new Set(sims.map((j) => j.id)).size, sims.length);
});

test("the published file matches its plain-text source", () => {
  execFileSync(process.execPath, [new URL("../tools/build_division_jobs.mjs", import.meta.url).pathname, "--check"], { stdio: "pipe" });
});

test("each division's training course uses its practice job", () => {
  const { courses } = read("config/bot-training-courses.json");
  for (const id of divisions) {
    const course = courses.find((c) => c.kind === "domain" && c.program_ids.includes(`division-${id}`)) || courses.find((c) => c.kind === "domain" && c.practice_job && c.practice_job.startsWith(`${id}-`));
    assert.ok(course && course.practice_job, `${id} course has no practice job`);
    assert.equal(course.stages.find((s) => s.id === "T3").runnable, true, id);
  }
});
