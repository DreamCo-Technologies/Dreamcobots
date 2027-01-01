import test from "node:test";
import assert from "node:assert/strict";
// Stand-ins for the browser's video tools, so the choices made for 4K can be checked without one.
globalThis.window = globalThis;
const asked = [];
class Encoder {
  constructor(set) { this.set = set; this.encodeQueueSize = 0; }
  static async isConfigSupported(config) { asked.push(config.codec); return { supported: true }; }
  configure(config) { this.config = config; }
  encode(frame, options) { this.set.output({ byteLength: 4, copyTo() {}, timestamp: frame.timestamp, duration: frame.duration, type: options?.keyFrame ? "key" : "delta" }, { decoderConfig: { description: new Uint8Array(4) } }); }
  async flush() {}
  close() {}
}
class Frame { constructor(source, set) { Object.assign(this, set ?? source); } close() {} }
Object.assign(globalThis, { VideoEncoder: class extends Encoder {}, AudioEncoder: class extends Encoder {}, VideoFrame: Frame, AudioData: Frame });
globalThis.document = { createElement: () => ({ getContext: () => ({}) }) };
let drawn = 0;
globalThis.DreamMovie = { draw() { drawn += 1; } };
globalThis.DreamMp4 = { write: (video) => [new Uint8Array([video.width & 255])] };
await import("../website/film-export.js");
const film = { seconds: 0.5, scenes: [{ start: 0, end: 1, media: null }] };
const beat = { rate: 48000, left: new Float32Array(24000), right: new Float32Array(24000) };

test("4K asks for the higher video levels, and Full HD keeps the common one", async () => {
  await DreamFilmExport.make(film, beat, { width: 3840, height: 2160, fps: 10 });
  assert.equal(asked.find((c) => c.startsWith("avc1")), "avc1.640033");
  asked.length = 0;
  await DreamFilmExport.make(film, beat, { width: 1080, height: 1920, fps: 10 });
  assert.equal(asked.find((c) => c.startsWith("avc1")), "avc1.640028");
});

test("a game or invention can paint its own frames, in order", async () => {
  drawn = 0;
  const times = [];
  const made = await DreamFilmExport.make(film, beat, { width: 320, height: 180, fps: 10, paint: (pen, w, h, t) => times.push(t) });
  assert.deepEqual([made.frames, made.type, drawn], [5, "mp4", 0]);
  assert.deepEqual(times, [0, 0.1, 0.2, 0.3, 0.4]);
});
