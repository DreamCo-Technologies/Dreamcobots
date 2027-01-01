import test from "node:test";
import assert from "node:assert/strict";
globalThis.window = globalThis;
for (const file of ["world-sims", "world-engine", "world-view", "world-play"]) await import(`../website/${file}.js`);
const { DreamWorld: W, DreamSims: S, DreamView: V, DreamPlay: Play } = globalThis;
const spec = (more) => ({ seed: "view", foes: 4, items: 6, questions: [{ q: "2 + 2?", options: ["4", "5"], answer: 0 }], ...more });
const fine = (picture, name) => {
  assert.ok(picture.list.length > 0, name);
  for (const item of picture.list) {
    assert.ok(V.SHAPES.includes(item.s), `${name} ${item.s}`);
    assert.match(item.c, /^#[0-9a-f]{6}$/i, name);
    for (const v of [...item.at, ...item.size]) assert.ok(Number.isFinite(v), name);
  }
  for (const v of [...picture.eye, ...picture.look]) assert.ok(Number.isFinite(v), name);
  assert.ok(Math.hypot(...picture.eye.map((v, i) => v - picture.look[i])) > 1, name);
};

test("every kind of world can be drawn at the start and while it is played", () => {
  for (const dims of [3, 4]) for (const kind of W.KINDS) {
    const s = W.create(spec({ kind, dims }));
    fine(V.scene(s, 16 / 9), kind);
    if (["code", "detective", "simulation"].includes(kind)) continue;
    for (let i = 0; i < 120; i += 1) W.step(s, W.robot(s), W.STEP);
    fine(V.scene(s, 9 / 16), kind);
  }
});

test("every simulation can be drawn at any moment, on a wide or tall screen", () => {
  for (const sim of Object.keys(S.LIST)) {
    const s = W.create(spec({ kind: "simulation", sim }));
    for (const part of [0, 0.5, 1]) for (const wide of [16 / 9, 4 / 5]) { s.frame = (s.run.frames.length - 1) * part; fine(V.scene(s, wide), sim); }
  }
});

test("things in another 4D layer are faint, and things in yours are solid", () => {
  const s = W.create(spec({ kind: "collect", dims: 4 }));
  const walls = V.scene(s, 1.6).list.filter((i) => i.size.join() === "2,1.6,2");
  assert.ok(walls.some((i) => i.a === 0.1) && walls.some((i) => i.a === undefined));
  assert.ok(V.scene(W.create(spec({ kind: "collect", dims: 3 })), 1.6).list.every((i) => i.a === undefined));
});

test("the player explains every kind of game", () => {
  assert.deepEqual(Object.keys(Play.HELP).sort(), [...W.KINDS].sort());
});
