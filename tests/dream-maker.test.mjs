import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
globalThis.window = globalThis;
for (const file of ["world-sims", "world-engine", "world-view", "beat-engine", "movie-engine", "reverse-reader", "reverse-studio", "reverse-deep", "maker-words", "maker-invent", "maker-people", "maker-study", "maker-share", "maker-lesson"]) await import(`../website/${file}.js`);
const { DreamWorld: W, DreamSims: S, DreamView: V, DreamWords: D, DreamInvent: I, DreamPeople: P, DreamLearn: L, DreamShare: X, DreamDeep: Deep, DreamBeats: B, DreamLesson: Lesson } = globalThis;
const read = (name) => readFileSync(new URL(`../website/${name}`, import.meta.url), "utf8");
const bytes = (value) => new TextEncoder().encode(value);

test("every kind of game can be won in 3D and in 4D", () => {
  for (const dims of [3, 4]) for (const kind of W.KINDS) for (const hard of [0, 2]) {
    const made = W.make({ kind, dims, hard, seed: "all", foes: 4, items: 6, questions: [{ q: "2 + 2?", options: ["4", "5"], answer: 0 }] });
    assert.equal(W.playtest(made.spec).won, true, `${kind} ${dims}D ${hard}`);
  }
});

test("a 4D world can only be crossed through the fourth direction", () => {
  const { map } = W.create({ kind: "collect", dims: 4, seed: "wall" });
  const flat = { ...map, walls: [map.walls[0]], layers: 1 };
  const key = (c) => c.join(",");
  assert.ok(W.paths(map, map.start).seen.has(key(map.goal)));
  const sameLayer = [map.goal[0], map.goal[1], 0];
  assert.ok(!W.paths(flat, map.start).seen.has(key(sameLayer)));
});

test("rewinding time puts the game back exactly", () => {
  const s = W.create({ kind: "shooter", seed: "back", foes: 4 });
  for (let i = 0; i < 60; i += 1) W.step(s, W.robot(s), W.STEP);
  const before = s.past.length;
  const kept = JSON.stringify([s.past.at(-1).p, s.past.at(-1).foes]);
  assert.ok(before > 5);
  assert.equal(W.rewind(s), true);
  assert.equal(JSON.stringify([s.p, s.foes]), kept);
});

test("programs only move the robot, and endless ones are stopped", () => {
  const s = W.create({ kind: "code", seed: "code" });
  assert.equal(W.runProgram(s, W.solveProgram(s)).ok, true);
  assert.match(W.runProgram(s, "while clear { }").say, /never stops/);
  assert.throws(() => W.readProgram("alert(1)"), /don't know the word/);
  assert.throws(() => W.readProgram("repeat 3 { forward"), /missing/);
});

test("words choose the right game, and unknown kinds are admitted", () => {
  for (const [words, kind] of [["a racing game with 3 laps", "race"], ["space shooter with 6 aliens", "shooter"], ["a zombie survival game", "survival"], ["a platform jumping game", "platform"], ["a vibe coding game", "code"], ["a reverse engineering game", "detective"], ["times tables quiz", "quiz"], ["simulate a flu outbreak", "simulation"], ["a haunted maze", "collect"]]) assert.equal(D.world(words).spec.kind, kind, words);
  assert.match(D.world("make me a chess game").note, /don't have built-in rules for chess/);
  const first = D.world("a space shooter with 4 aliens called Star Run").spec;
  const next = D.world("add 3 enemies, red sky, 4D", first).spec;
  assert.deepEqual([next.foes, next.style.sky, next.dims, next.title], [7, "#e63946", 4, "Star Run"]);
});

test("a teacher's own questions keep the right answer after mixing", () => {
  const { spec } = D.world("Capital of Texas? Austin | Dallas | Houston\nWhat is H2O? water | gold");
  assert.deepEqual(spec.questions.map((q) => q.options[q.answer]), ["Austin", "water"]);
});

test("every simulation has settings that reach its goal, and does not start already won", () => {
  for (const [name, sim] of Object.entries(S.LIST)) {
    const found = S.solve(name, "x");
    assert.ok(found && S.run(name, found, "x").win, name);
    for (const frame of S.run(name, found, "x").frames) for (const v of Object.values(frame)) assert.ok(Number.isFinite(v), name);
    if (name !== "hustle") assert.equal(S.run(name, Object.fromEntries(sim.params.map((p) => [p.id, p.value])), "x").win, false, name);
  }
});

test("a satellite's orbit matches the circular speed formula", () => {
  const circle = Math.sqrt(398600 / 7970);
  assert.equal(S.run("orbit", { speed: Math.round(circle * 10) / 10, angle: 0 }, "x").win, true);
  assert.equal(S.run("orbit", { speed: 11.5, angle: 0 }, "x").win, false);
});

test("damaged shared files are refused or made safe", () => {
  for (const bad of [null, {}, { kind: "nope" }, { kind: "quiz", questions: [] }]) assert.throws(() => W.clean(bad));
  const s = W.clean({ kind: "race", cols: 1e9, laps: -4, title: "x".repeat(999), style: { sky: "url(x)" } });
  assert.deepEqual([s.cols, s.laps, s.title.length, s.style.sky], [25, 1, 60, "#1b2b5a"]);
  assert.throws(() => I.clean({ parts: [] }));
});

test("a downloaded game carries its design, and a title can't add code to the page", async () => {
  globalThis.fetch = async (name) => ({ ok: true, text: async () => read(name) });
  const spec = W.clean({ kind: "race", title: "</script><img src=x onerror=alert(1)>", seed: "a" });
  const page = await X.game(spec, B.recipe({ seed: "a", genre: "house", seconds: 20 }), "");
  assert.ok(!page.includes("<img src=x"));
  assert.ok(!/src="https?:/.test(page));
  assert.deepEqual(X.readBack(page).value, spec);
});

test("inventions list parts, power and steps, and flag what is unsafe", () => {
  const d = I.design("a solar powered backpack with a light, a screen and a heater");
  const keys = d.parts.map((p) => p.key);
  for (const key of ["body", "strap", "solar", "light", "screen", "battery", "wires", "screws"]) assert.ok(keys.includes(key), key);
  const c = I.check(d);
  assert.ok(c.cost > 0 && c.kg > 0 && c.hours > 0);
  assert.match(c.tips.join(" "), /thermal cut-off/);
  assert.match(I.steps(d)[0].text, /^Make the shell/);
  const start = I.scene(d, 0.1).list.length, end = I.scene(d, I.length(d)).list.length;
  assert.ok(end > start);
  assert.match(I.report(d), /has not been tested for strength or safety/);
  const flying = I.check(I.design("a flying drone with a water tank and pump"));
  assert.match(flying.tips.join(" "), /Too heavy to fly/);
});

test("the parts spreadsheet can't start a formula", () => {
  const d = I.design("a desk");
  d.parts[0].name = "=HYPERLINK(\"x\")";
  assert.ok(!/(^|,|\n)=/.test(I.csv(d)));
});

test("3D files keep their size on the way out and back", () => {
  const d = I.design("a red robot with wheels");
  const body = d.parts[0];
  const back = L.solid(X.stl(body), "body.stl");
  assert.deepEqual(back.size, [body.size[0] * 10, body.size[2] * 10, body.size[1] * 10]);
  assert.equal(back.volume, body.size[0] * body.size[1] * body.size[2] * 1000);
  const glb = L.solid(X.glb([{ s: "box", at: [0, 1, 0], size: [2, 4, 6], c: "#ff0000" }]), "x.glb");
  assert.deepEqual([glb.size, glb.triangles], [[2, 4, 6], 12]);
});

test("voices and pictures are only used for what their owner agreed to", () => {
  const good = { id: "1", name: "Ana", kind: "voice", who: "other", said: "Signed form, December 31", adult: true, uses: ["lesson"], blob: null };
  const kept = P.check(good);
  assert.equal(P.allowed(kept, "lesson"), kept);
  assert.throws(() => P.allowed(kept, "ad"), /did not say yes to ads/);
  assert.throws(() => P.allowed(undefined, "ad"), /removed/);
  assert.throws(() => P.check({ ...good, said: "" }), /how Ana said yes/);
  assert.throws(() => P.check({ ...good, adult: false }), /adult/);
  assert.throws(() => P.check({ ...good, uses: [] }), /at least one/);
  assert.match(P.notice([{ ...kept, made: "clone" }]), /AI-made voice/);
  assert.equal(P.notice([kept]), "");
});

test("ads only say what the owner typed", () => {
  const brief = D.adBrief("Make an ad for Fresh Cuts barber shop, $20 fades, open Saturdays, call 555-0142");
  assert.deepEqual(brief, { name: "Fresh Cuts barber shop", points: ["$20 fades", "Open Saturdays"], action: "Call 555-0142" });
  const film = D.ad(brief);
  assert.deepEqual(film.scenes.flatMap((s) => s.lines), ["Meet Fresh Cuts barber shop.", "$20 fades", "Open Saturdays", "Call 555-0142"]);
  assert.equal(film.ending, "Call 555-0142");
});

test("hustle sums are right, and losing money is said plainly", () => {
  const h = D.hustle("mowing lawns for $40");
  assert.equal(h.price, 40);
  assert.deepEqual(D.hustleSums({ ...h, cost: 10, hours: 2, jobs: 5, ads: 0, start: 300 }), { each: 30, week: 150, hourly: 15, back: 10, weeks: 2 });
  assert.match(D.hustlePlan({ ...h, cost: 50 }), /you lose money on every job/);
  assert.match(D.hustlePlan(h), /not a promise of income/);
});

test("studying a song finds its speed, and the new song is a different tune", () => {
  let right = 0;
  const genres = Object.keys(B.GENRES);
  for (const genre of genres) {
    const beat = B.render(B.recipe({ genre, seed: "study", seconds: 20 }));
    const found = L.sound(beat.left, beat.rate);
    const bpm = beat.song.recipe.bpm;
    if ([1, 2, 0.5].some((k) => Math.abs(found.bpm - bpm * k) < bpm * k * 0.03)) right += 1;
    const next = L.recipeFrom(found, "mine");
    assert.ok(next.bpm >= 55 && next.bpm <= 180);
    assert.notEqual(next.seed, "study");
  }
  assert.ok(right >= genres.length - 1, `${right} of ${genres.length}`);
  assert.throws(() => L.sound(new Float32Array(48000 * 10), 48000), /silent/);
});

test("studying a video finds its cuts", () => {
  const frame = (at, c) => ({ at, data: Uint8ClampedArray.from({ length: 48 * 27 * 4 }, (_, i) => (i % 4 === 3 ? 255 : c[i % 4])) });
  const frames = Array.from({ length: 40 }, (_, i) => frame(i * 0.25, i < 16 ? [200, 40, 40] : i < 28 ? [30, 60, 200] : [40, 190, 60]));
  const s = L.pictures(frames);
  assert.deepEqual([s.scenes, s.cuts, s.seconds], [3, [4, 7], 10]);
});

test("sales records become a price, a cost and customers a week", () => {
  assert.deepEqual(L.sales('date,price,cost\n2026-01-01,40,5\n2026-01-14,"$60",7\n'), { sales: 2, price: 50, cost: 6, week: 1 });
  assert.throws(() => L.sales("name\nAna"), /price, amount or total/);
});

function asar(files) {
  const tree = { files: {} };
  let at = 0;
  for (const [name, body] of Object.entries(files)) { tree.files[name] = { size: body.length, offset: String(at) }; at += body.length; }
  const json = Buffer.from(JSON.stringify(tree)), pad = (4 - (json.length % 4)) % 4, head = Buffer.alloc(16);
  [4, 8 + json.length + pad, 4 + json.length + pad, json.length].forEach((v, i) => head.writeUInt32LE(v, i * 4));
  return new Uint8Array(Buffer.concat([head, json, Buffer.alloc(pad), ...Object.values(files).map(Buffer.from)]));
}

test("a desktop web app gives up its messages and unsafe settings", async () => {
  const app = asar({ "package.json": '{"name":"notes","version":"2.1.0","main":"main.js"}', "main.js": "ipcMain.handle('save',f);new BrowserWindow({webPreferences:{nodeIntegration:true}})", "page.js": "ipcRenderer.invoke('save');ipcRenderer.invoke('lost')" });
  const found = await Deep.look(app, "app.asar");
  assert.deepEqual([found.messages.answers, found.messages.asks], [["save"], ["save", "lost"]]);
  assert.match(found.facts.join(" "), /No answer was found for: lost.*nodeIntegration is on/);
});

test("packed code, source maps and web games are understood", async () => {
  const code = '/***/ "./src/player.js":\n__webpack_require__(1);const game=new Phaser.Game({});class Level1 extends Phaser.Scene{};const gravity = 900;addEventListener("keydown",e=>e.code==="Space")';
  const found = await Deep.look(bytes(code), "game.js");
  assert.match(found.facts.join(" "), /webpack.*src\/player\.js.*Phaser.*Space.*Level1.*gravity = 900/);
  const map = await Deep.look(bytes(JSON.stringify({ version: 3, sources: ["webpack://x/./src/a.ts", "webpack://x/./node_modules/y.js"], mappings: "" })), "a.js.map");
  assert.match(map.facts[0], /2 original files. 1 are the app's own: src\/a\.ts/);
});

test("a Godot game lists its scenes, and a locked one stays closed", async () => {
  const make = (flags) => {
    const names = ["res://main.tscn", "res://player.gd"], parts = [Buffer.from("GDPC"), Buffer.alloc(28), Buffer.alloc(64), Buffer.from([2, 0, 0, 0])];
    [2, 4, 2, 1, flags].forEach((v, i) => parts[1].writeUInt32LE(v, i * 4));
    for (const name of names) { const n = Buffer.alloc(16); n.write(name); const row = Buffer.alloc(36); row.writeBigUInt64LE(9n, 8); parts.push(Buffer.from([16, 0, 0, 0]), n, row); }
    return new Uint8Array(Buffer.concat(parts));
  };
  const found = await Deep.look(make(0), "game.pck");
  assert.deepEqual([found.scenes, found.files.length], [["main.tscn"], 2]);
  assert.match(found.facts[0], /Godot 4\.2\.1/);
  assert.match((await Deep.look(make(1), "game.pck")).facts.join(" "), /locked, so I left it closed/);
});

test("damaged files never crash the deep reader", async () => {
  const random = W.randomFrom("fuzz");
  const app = asar({ "package.json": "{}", "a.js": "ipcMain.on('x')" });
  for (const start of ["MZ", "GDPC", "FORM", "\0asm\x01\0\0\0", "UnityFS\0", "NES\x1a", "{"]) for (let i = 0; i < 60; i += 1) {
    const b = i % 2 ? app.slice() : new Uint8Array(900).map(() => Math.floor(random() * 256));
    for (let k = 0; k < 8; k += 1) b[Math.floor(random() * b.length)] = Math.floor(random() * 256);
    if (!(i % 2)) b.set([...start].map((c) => c.charCodeAt(0)));
    await Deep.look(b, "x.bin");
  }
});

test("two versions show what was added and removed", () => {
  assert.deepEqual(Deep.compare({ functions: ["a", "b"] }, { functions: ["b", "c"] }), ["New functions: c.", "Removed functions: a."]);
});

test("a lesson only accepts sound and picture data", () => {
  const l = Lesson.clean({ schema: "dreamco.lesson.v1", title: "T", steps: [{ text: "x", voice: "javascript:alert(1)", picture: "data:image/png;base64,AA" }] });
  assert.deepEqual([l.steps[0].voice, l.steps[0].picture], ["", "data:image/png;base64,AA"]);
});

test("every shape is drawn with finite points inside its box", () => {
  for (const kind of V.SHAPES) for (const v of V.mesh(kind)) assert.ok(Number.isFinite(v) && Math.abs(v) <= 1.000001, kind);
  assert.deepEqual(V.SIZES["4k"], [3840, 2160]);
});

test("the page loads its code, works offline and is in the menu", () => {
  const page = read("dream-maker.html"), worker = read("service-worker.js");
  for (const [, script] of page.matchAll(/<script src="([^"]+)"/g)) { read(script); if (script !== "nav.js") assert.ok(worker.includes(`'./${script}'`), script); }
  assert.ok(worker.includes("'./dream-maker.html'"));
  assert.ok(read("nav.js").includes("'dream-maker.html'"));
  for (const file of ["dream-maker.js", "world-engine.js", "world-view.js", "maker-words.js", "maker-invent.js", "maker-people.js", "maker-study.js", "reverse-deep.js"]) assert.ok(!/\beval\(|new Function\(|XMLHttpRequest|sendBeacon/.test(read(file)), file);
});
