import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
await import("../website/sim-college-core.js");
const S = globalThis.DreamSimCollege;

test("catalog covers OOH groups, school, OSHA, hobbies, hustles, animals, vehicles", () => {
  const c = S.catalog();
  assert.ok(c.counts.groups >= 23 && c.counts.occupations >= 180);
  assert.ok(c.courses.some(x => x.includes("OSHA")));
  assert.ok(c.school.length >= 20 && c.hobbies.length >= 25 && c.hustles.length >= 25);
  assert.ok(c.animals.length >= 15 && c.vehicles.length >= 25);
  assert.ok(S.search("electrician").some(r => r.kind === "job"));
  assert.ok(S.search("osha").length >= 3);
});
test("Sims life loop: work, study, needs, sourcing to selling", () => {
  const life = S.newLife("Test");
  life.job = "Electrician";
  S.act(life, "work"); assert.ok(life.money > 500 && life.skills.Electrician === 1);
  S.act(life, "study", "OSHA 30 Construction"); assert.equal(life.skills["OSHA 30 Construction"], 1);
  S.act(life, "order"); S.advanceDay(life); S.advanceDay(life);
  assert.deepEqual(life.inventory, ["Product batch"]);
  const before = life.money; S.sell(life); assert.equal(life.money, before + 140);
  S.act(life, "sleep"); assert.equal(life.needs.energy, 100);
});
test("page wires catalog, life actions and honest credential limit", () => {
  const page = readFileSync(new URL("../website/sim-college.html", import.meta.url), "utf8");
  assert.match(page, /Sim College/);
  assert.match(page, /do not certify you/);
  assert.match(page, /Occupational Outlook Handbook/);
});
test("expanded catalog, job profiles, AI student runner", () => {
  const c = S.catalog();
  assert.ok(c.counts.occupations >= 300, String(c.counts.occupations));
  const p = S.jobProfile("Electrician");
  assert.ok(p && p.tools.length && p.equipment.length && p.positions.length && p.safety.length);
  const r = S.runAgent(7, "Electrician", "OSHA 30 Construction");
  assert.ok(r.money > 500 && r.actions === 56 && r.skills.Electrician === 7);
});
test("O*NET data ships with real occupations, tasks, software, skills", () => {
  const d = JSON.parse(readFileSync(new URL("../website/data/onet-occupations.json", import.meta.url), "utf8"));
  assert.ok(d.count >= 1000);
  const e = d.occupations.find(o => o.title === "Electricians");
  assert.ok(e && e.tasks.length >= 3 && e.software.length >= 3 && e.topSkills.length >= 3);
  assert.match(d.source, /O\*NET 31\.1/);
});
