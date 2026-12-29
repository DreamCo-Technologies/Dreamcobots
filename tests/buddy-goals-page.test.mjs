import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { test } from "node:test";

const source = readFileSync(new URL("../website/goals.js", import.meta.url), "utf8");
const hostile = '<img src=x onerror=alert(1)>';
const row = { goal: hostile, occupation: hostile, soc: hostile, middlemenCut: [hostile] };
function mount(saved = []) {
  const nodes = new Map();
  const node = (id) => {
    if (!nodes.has(id)) nodes.set(id, { innerHTML: "", textContent: "", value: "", addEventListener(type, fn) { this[type] = fn; } });
    return nodes.get(id);
  };
  const occupation = { title: "Software Developer", soc: "15-1252", dream: "software development", zone: 4, division: "engineering", keywords: ["ship"], tasks: ["ship software"], middlemen: ["staffing"], hubQuery: "software" };
  let persisted = JSON.stringify(saved);
  runInNewContext(source, {
    window: { BUDDY_CHAT: { occupations: [occupation, {...occupation, title: 'Second "option"', soc: 'id" onclick="' }], sources: [] } },
    document: { getElementById: node, addEventListener() {} },
    localStorage: { getItem: () => persisted, setItem: (_, value) => { persisted = value; } },
  });
  return { node, saved: () => JSON.parse(persisted) };
}

test("entered goal is displayed as text in plan and persisted goal list", () => {
  const app = mount();
  app.node("goal-text").value = "ship " + hostile;
  app.node("goal-go").click();
  for (const id of ["goal-out", "goal-saved"]) {
    const html = app.node(id).innerHTML;
    assert.ok(html.includes("&lt;img"));
    assert.ok(!html.includes(hostile));
  }
  assert.equal(app.saved()[0].goal, "ship " + hostile);
  assert.ok(app.node("goal-alts").innerHTML.includes("id&quot; onclick=&quot;"));
});
test("saved malformed rows are ignored and hostile values are escaped", () => {
  const app = mount([null, {}, {goal: "broken", occupation: "x", soc: "y", middlemenCut: null}, row]);
  assert.equal(app.node("stat-saved").textContent, "1");
  assert.ok(app.node("goal-saved").innerHTML.includes("&lt;img"));
  assert.ok(!app.node("goal-saved").innerHTML.includes(hostile));
});
test("saved goals remain bounded", () => {
  const app = mount(Array.from({length: 45}, (_, i) => ({ ...row, goal: String(i) })));
  assert.equal(app.node("stat-saved").textContent, "40");
});
