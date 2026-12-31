import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

const read = (name) => readFileSync(new URL(`../website/${name}`, import.meta.url), "utf8");
const run = (context, ...files) => { for (const file of files) vm.runInContext(read(file), context); return context; };

// Stand-ins for the browser's encoders: each piece carries the time it was given.
class Piece {
  constructor(timestamp, duration, type) { Object.assign(this, { timestamp, duration, type, byteLength: 4 }); }
  copyTo(data) { data.set([1, 2, 3, 4]); }
}
function encoder(log) {
  return class {
    static async isConfigSupported() { return { supported: true }; }
    constructor(out) { this.out = out; this.encodeQueueSize = 0; }
    configure() {}
    encode(frame, options) {
      log.push({ at: frame.timestamp, key: Boolean(options?.keyFrame) });
      this.out.output(new Piece(frame.timestamp, frame.duration, options?.keyFrame ? "key" : "delta"), { decoderConfig: { description: Uint8Array.of(1, 100, 0, 40) } });
    }
    async flush() {}
    close() {}
  };
}
class Frame { constructor(first, second) { Object.assign(this, second ?? first); } close() {} }

function studio(extra = {}) {
  const drawn = [];
  const context = vm.createContext({
    setTimeout, clearTimeout, Uint8Array, Float32Array, Blob,
    document: { createElement: () => ({ getContext: () => ({}) }) },
    ...extra,
  });
  context.window = context;
  run(context, "mp4-writer.js", "film-export.js");
  context.DreamMovie = { draw: (pen, width, height, film, t) => drawn.push(t) };
  return { context, drawn };
}
const film = { seconds: 1, scenes: [{ start: 0, end: 1, media: null }] };
const beat = { rate: 48000, left: new Float32Array(48000), right: new Float32Array(48000) };

test("a film is drawn frame by frame and packed into an MP4", async () => {
  const pictures = [], sounds = [], steps = [];
  const { context, drawn } = studio({ VideoEncoder: encoder(pictures), AudioEncoder: encoder(sounds), VideoFrame: Frame, AudioData: Frame });
  const result = await context.DreamFilmExport.make(film, beat, { width: 64, height: 64, fps: 10, progress: (n) => steps.push(n) });
  assert.deepEqual([result.type, result.frames, result.seconds, result.way], ["mp4", 10, 1, "frame by frame"]);
  assert.deepEqual(drawn, Array.from({ length: 10 }, (_, i) => i / 10));
  assert.deepEqual(pictures.map((p) => p.at), Array.from({ length: 10 }, (_, i) => i * 100000));
  assert.ok(pictures[0].key, "the film must start on a full picture");
  assert.equal(sounds.length, 10);
  assert.equal(steps.at(-1), 1);
  const bytes = new Uint8Array(await result.blob.arrayBuffer());
  assert.equal(String.fromCharCode(...bytes.slice(4, 8)), "ftyp");
});

test("stopping an export gives no file, and old browsers get a plain message", async () => {
  const { context } = studio({ VideoEncoder: encoder([]), AudioEncoder: encoder([]), VideoFrame: Frame, AudioData: Frame });
  assert.equal(await context.DreamFilmExport.make(film, beat, { fps: 10, stopped: () => true }), null);
  await assert.rejects(studio().context.DreamFilmExport.make(film, beat, { fps: 10 }), /can't make video files/);
});

test("the 4D page plays, stops at the end, and switches to true 4D shapes", () => {
  const html = read("simulation-4d.html");
  const nodes = {};
  const pen = new Proxy({}, { get: (own, name) => own[name] ?? (() => ({ addColorStop() {} })), set: (own, name, value) => { own[name] = value; return true; } });
  for (const [, id] of html.matchAll(/id="([\w-]+)"/g)) {
    const value = html.match(new RegExp(`id="${id}"[^>]*value="([^"]*)"`))?.[1] ?? html.match(new RegExp(`id="${id}"><option value="([^"]*)"`))?.[1] ?? "";
    const heard = {};
    nodes[id] = { value, textContent: "", hidden: false, getContext: () => pen, setAttribute() {}, setPointerCapture() {}, addEventListener: (name, act) => { heard[name] = act; }, fire: (name) => heard[name]() };
  }
  let next;
  const context = vm.createContext({ document: { getElementById: (id) => nodes[id] }, requestAnimationFrame: (act) => { next = act; } });
  context.window = context;
  run(context, "space-4d.js", "simulation-4d.js");
  const play = (from, seconds) => { for (let t = 0; t <= seconds * 10; t += 1) next(from + t * 100); };

  assert.equal(nodes.play.textContent, "Pause");
  play(0, 1);
  assert.equal(nodes.clock.textContent, "1.0 s");
  play(1000, 30);
  assert.equal(nodes.play.textContent, "Play", "it must stop at the end of time");
  assert.equal(nodes.time.value, nodes.time.max);
  nodes.time.value = "0";
  nodes.time.fire("input");
  assert.equal(nodes.clock.textContent, "0.0 s");

  nodes["mode-space"].fire("click");
  assert.deepEqual([nodes["time-tools"].hidden, nodes["space-tools"].hidden], [true, false]);
  nodes.shape.value = "24-cell";
  nodes.shape.fire("change");
  assert.equal(nodes.facts.textContent, "24 corners and 96 edges.");
});
