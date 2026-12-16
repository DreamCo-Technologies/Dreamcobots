import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const html = readFileSync(new URL("../website/gametitan-studio.html", import.meta.url), "utf8");
const js = readFileSync(new URL("../website/gametitan-studio.js", import.meta.url), "utf8");

test("GameTitan Studio page exposes offline scene editing and portable JSON", () => {
  for (const id of ["scene-canvas", "object-list", "object-name", "pos-x", "dim-x", "grid-spacing", "export-scene", "import-scene"]) {
    assert.match(html, new RegExp('id="' + id + '"'));
  }
  for (const kind of ["box", "sphere", "cylinder", "plane", "light", "camera", "spawn"]) {
    assert.match(html, new RegExp('data-add-kind="' + kind + '"'));
  }
  assert.match(html, /gametitan-studio\.js/);
  assert.match(html, /Offline CAD-style scene and world editor scaffold/);
});

test("editor persists only local drafts and does not call remote services", () => {
  assert.match(js, /localStorage\.setItem/);
  assert.match(js, /new Blob/);
  assert.match(js, /new FileReader/);
  assert.doesNotMatch(js, /\bfetch\s*\(|XMLHttpRequest|WebSocket|EventSource|sendBeacon/);
  assert.doesNotMatch(html, /https?:\/\//);
});
