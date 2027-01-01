import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
await import("../website/skill-sim.js");
const { DreamSkill: S } = globalThis;
const { sims } = JSON.parse(readFileSync(new URL("../website/data/skill-sims.json", import.meta.url), "utf8"));
const tire = sims.find((sim) => sim.id === "change-flat-tire");

test("every published simulation passes its checks and the robot can finish it cleanly", () => {
  assert.ok(sims.length >= 3);
  for (const sim of sims) {
    assert.deepEqual(S.check(sim), [], sim.id);
    const played = S.playtest(sim);
    assert.equal(played.ok, true, `${sim.id}: ${played.said || ""}`);
  }
});

test("a wrong move explains why and doesn't advance the job", () => {
  let run = S.start(tire, "learner");
  ({ run } = S.pick(tire, run, "wheel wedges"));
  const wrong = S.act(tire, run, "Stop right where the tire went flat, even on a curve");
  assert.equal(wrong.right, false);
  assert.match(wrong.said, /other drivers/);
  assert.equal(wrong.run.step, 0);
  const right = S.act(tire, wrong.run, tire.steps[0].do);
  assert.equal(right.right, true);
  assert.equal(right.run.step, 1);
});

test("the right move without the right tool is not accepted", () => {
  let run = S.start(tire, "learner");
  ({ run } = S.act(tire, run, tire.steps[0].do));
  const noWedges = S.act(tire, run, tire.steps[1].do);
  assert.equal(noWedges.right, false);
  assert.match(noWedges.said, /wheel wedges/);
  ({ run } = S.pick(tire, noWedges.run, "wheel wedges"));
  assert.equal(S.act(tire, run, tire.steps[1].do).right, true);
});

test("wrong tools are counted and explained", () => {
  const { run, said } = S.pick(tire, S.start(tire), "duct tape");
  assert.match(said, /Tape can't fix/);
  assert.equal(run.mistakes.length, 1);
});

test("choices hold the right move once, in a stable order per seed", () => {
  const run = S.start(tire, "seed-1");
  const a = S.choices(tire, run);
  assert.deepEqual(a, S.choices(tire, S.start(tire, "seed-1")));
  assert.equal(a.filter((choice) => choice === tire.steps[0].do).length, 1);
  assert.equal(a.length, tire.steps[0].wrong.length + 1);
});

test("mastery needs two clean runs at least a day apart", () => {
  const day = 24 * 60 * 60 * 1000;
  assert.equal(S.mastery([]), "new");
  assert.equal(S.mastery([{ clean: false, at: 0 }]), "learning");
  assert.equal(S.mastery([{ clean: true, at: 0 }, { clean: true, at: day / 2 }]), "practiced");
  assert.equal(S.mastery([{ clean: true, at: 0 }, { clean: false, at: 5 }, { clean: true, at: day }]), "mastered");
});

test("hints cost the clean run", () => {
  let run = S.start(tire);
  ({ run } = S.hint(tire, run));
  for (const item of [...tire.tools, ...tire.parts]) ({ run } = S.pick(tire, run, item));
  for (const step of tire.steps) ({ run } = S.act(tire, run, step.do));
  const result = S.score(tire, run);
  assert.equal(result.finished, true);
  assert.equal(result.clean, false);
});

test("a teacher's written steps become a playable draft", () => {
  const { sim, problems } = S.fromSteps(`Title: Check tire pressure
Field: Auto care
Tools: tire gauge
Safety:
1. Park and turn the engine off | Why: You'll be next to the car | Not: Check it while driving - you can't safely reach the tires
2. Press the gauge onto the valve and read it | Why: The gauge shows the pressure | Uses: tire gauge | Not: Guess by squeezing the tire - squeezing can't tell a few PSI apart
3. Compare it with the number on the driver's door sticker | Why: The sticker gives the right pressure for your car | Not: Use the maximum on the tire's side - that's a limit, not the target`);
  assert.deepEqual(problems, []);
  assert.equal(sim.id, "check-tire-pressure");
  assert.equal(sim.status, "draft_needs_review");
  assert.equal(S.playtest(sim).ok, true);
});

test("broken drafts are caught before anyone plays them", () => {
  const { problems } = S.fromSteps("Title: Bad\nTools: saw\n1. Cut it | Risky\n2. Done | Uses: hammer");
  assert.ok(problems.some((p) => /doesn't say why/.test(p)));
  assert.ok(problems.some((p) => /no safety step/.test(p)));
  assert.ok(problems.some((p) => /hammer/.test(p)));
  assert.throws(() => S.start({ id: "x" }), /isn't ready/);
});

test("played runs become lesson records that wait for review", () => {
  let run = S.start(tire);
  ({ run } = S.act(tire, run, "Leave the car in drive with your foot on the brake"));
  ({ run } = S.act(tire, run, tire.steps[0].do));
  const records = S.lessonRecords(tire, run);
  assert.equal(records.length, 2);
  assert.equal(records[0].correct, false);
  assert.match(records[0].reason, /park/);
  assert.ok(records.every((r) => r.training_status === "REVIEW_PENDING_NOT_TRAINING_APPROVED"));
});

test("a step marked both safety and risky does not count as its own safety step", () => {
  const sim = structuredClone(tire);
  const risky = sim.steps.findIndex((step) => step.hazard);
  assert.ok(risky >= 0);
  for (const step of sim.steps) step.safety = false;
  sim.steps[risky].safety = true;
  assert.ok(S.check(sim).some((problem) => /no safety step comes before it/.test(problem)));
});

test("a right move without its tool keeps its reason in the lesson record", () => {
  const step = tire.steps.find((s) => (s.uses || []).length);
  const index = tire.steps.indexOf(step);
  let run = S.start(tire, "learner");
  for (let i = 0; i < index; i += 1) {
    for (const item of tire.steps[i].uses || []) ({ run } = S.pick(tire, run, item));
    ({ run } = S.act(tire, run, tire.steps[i].do));
  }
  ({ run } = S.act(tire, run, step.do));
  ({ run } = S.act(tire, run, "Something that isn't a choice"));
  const records = S.lessonRecords(tire, run);
  const missing = records.find((r) => r.kind === "missing_tool");
  assert.ok(missing);
  assert.match(missing.reason, /needs the/);
  assert.ok(missing.missing.length >= 1);
  const unknown = records.find((r) => r.kind === "unknown_choice");
  assert.ok(unknown && unknown.reason.length > 0);
});
