import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
await import("../website/game-rules.js");
await import("../website/vibe-maker.js");
await import("../website/space-4d.js");
const { DreamGame: G, DreamVibe: V, DreamSpace4D: S } = globalThis;
const near = (a, b, by) => assert.ok(Math.abs(a - b) <= by, `${a} is not within ${by} of ${b}`);

test("words become the game that was asked for", () => {
  const made = V.make("A space game with 8 stars and 3 aliens called Star Run");
  assert.equal(made.level.title, "Star Run");
  assert.equal(G.count(made.level, "coin"), 8);
  assert.equal(G.count(made.level, "hazard"), 3);
  assert.equal(G.count(made.level, "goal"), 1);
  assert.equal(made.recipe.theme, "space");
});

test("every game can be won, replaying the robot's own moves", () => {
  for (let i = 0; i < 25; i += 1) {
    const { level } = V.make(`maze ${i} with ${i % 20} coins and ${i % 9} ghosts ${8 + (i % 17)} by ${6 + (i % 11)}`);
    let now = level;
    let status = "playing";
    for (const move of V.playtest(level)) ({ level: now, status } = G.step(now, move));
    assert.equal(status, "won", `game ${i}`);
  }
});

test("changes keep the rest of the game", () => {
  let recipe = V.make("a forest game with 5 apples and 1 monster").recipe;
  const say = (words) => (recipe = V.make(words, recipe).recipe);
  assert.equal(say("make the sky red").style.sky, "#e63946");
  assert.equal(say("add 3 enemies").hazards, 4);
  assert.equal(say("make it bigger").cols, 20);
  assert.equal(say("remove the enemies").hazards, 0);
  assert.deepEqual([recipe.coins, recipe.theme, recipe.style.sky], [5, "forest", "#e63946"]);
  assert.equal(V.make("sing me a song", recipe).level, null);
  assert.throws(() => V.make("  "), /Describe a game/);
});

test("patrolling enemies turn around and are never lost", () => {
  let level = G.blank(8, 6);
  level.cells[3][5] = "hazard";
  level.cells[0][7] = "goal";
  level.patrol = true;
  const seen = new Set();
  for (let i = 0; i < 40; i += 1) {
    ({ level } = G.step(level, "wait"));
    assert.equal(G.count(level, "hazard"), 1);
    seen.add(level.cells[3].indexOf("hazard"));
  }
  assert.equal(seen.size, 8);
});

test("a shared game survives the trip and a broken one is refused", () => {
  const { level } = V.make("ocean maze with 4 fish");
  const back = G.clean(JSON.parse(decodeURIComponent(encodeURIComponent(JSON.stringify(level)))));
  assert.deepEqual(back.cells, level.cells);
  assert.equal(back.patrol, true);
  for (const bad of [null, {}, { cols: 9e9, rows: 9e9, cells: [], player: {} }, { cols: 10, rows: 8, cells: "x", player: {} }]) assert.throws(() => G.clean(bad));
  assert.equal(G.clean({ cols: 10, rows: 8, cells: [["<img>"]], player: { x: 99, y: 0 } }).cells[0][0], "empty");
});

test("4D shapes have their known corners and edges", () => {
  for (const [name, corners, edges] of [["tesseract", 16, 32], ["simplex", 5, 10], ["cross", 8, 24], ["24-cell", 24, 96]]) {
    const shape = S.shape(name);
    assert.deepEqual([shape.points.length, shape.edges.length], [corners, edges], name);
  }
});

test("turning in 4D keeps every length, and a half turn flips w", () => {
  const point = [0.1, 0.2, 0.3, 0.4];
  near(Math.hypot(...S.rotate(point, 0, 3, 1.234)), Math.hypot(...point), 1e-12);
  near(S.rotate(point, 2, 3, Math.PI)[3], -0.4, 1e-12);
  assert.ok(S.flatten([1, 0, 0, 0.5], 2)[0] > S.flatten([1, 0, 0, -0.5], 2)[0]);
});

test("falling matches the physics formula on Earth, the Moon and in free space", () => {
  const start = [{ at: [0, 5, 0], speed: [0, 0, 0] }];
  for (const gravity of [9.81, 1.62, 0]) {
    const { frames, rate } = S.simulate({ gravity, start, seconds: 1 });
    near(frames[rate / 2][0][1], 5 - gravity * 0.125, 1e-6);
  }
});

test("collisions keep momentum, and nothing leaves the box", () => {
  const start = [{ at: [-1, 3, 0], speed: [2, 0, 0] }, { at: [1, 3, 0], speed: [0, 0, 0] }];
  const { last } = S.simulate({ gravity: 0, bounce: 1, start, seconds: 1.2 });
  near(last[0].speed[0], 0, 1e-9);
  near(last[1].speed[0], 2, 1e-9);
  const { frames, half } = S.simulate({ balls: 14 });
  assert.equal(frames[0].length, 14);
  for (const frame of frames) for (const [x, y, z] of frame) assert.ok(Math.abs(x) <= half && Math.abs(z) <= half && y >= 0 && y <= half * 2);
});

test("the pages load their code and are in the menu", () => {
  const read = (name) => readFileSync(new URL(`../website/${name}`, import.meta.url), "utf8");
  for (const [page, scripts] of Object.entries({
    "vibe-game-builder.html": ["game-rules.js", "vibe-maker.js", "game-pad.js", "vibe-game-builder.js"],
    "game-builder.html": ["game-rules.js", "game-pad.js", "game-builder.js"],
    "simulation-4d.html": ["space-4d.js", "simulation-4d.js"],
  })) {
    for (const script of scripts) assert.ok(read(page).includes(`src="${script}"`), `${page} ${script}`);
    assert.ok(read("nav.js").includes(`'${page}'`), page);
  }
});

test("Buddy only takes game requests it can really make", () => {
  for (const yes of ["make me a game", "Buddy, make me a space game with 8 stars", "can you build a maze game", "create a game with 5 coins and 2 ghosts"]) assert.ok(V.wants(yes), yes);
  for (const no of ["build a multiplayer racing game in Unity", "make a chess game", "what game should I play", "write a plan for a construction management game with crews and inspections", "find me a football game tonight"]) assert.ok(!V.wants(no), no);
});
