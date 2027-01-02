import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
await import("../website/open-city-core.js");
const C = globalThis.DreamCity;
const page = readFileSync(new URL("../website/open-city.html", import.meta.url), "utf8");

test("city has roads, cars, pedestrians and a mission", () => {
  const s = C.newGame(7);
  assert.ok(s.cars.length >= 10 && s.peds.length >= 10);
  assert.equal(C.isRoad(0.5, 0.5), true);
  assert.equal(C.blocked(3.5, 3.5), true); // inside a building block
});
test("player can take a car, drive, and get out", () => {
  const s = C.newGame(7);
  s.player.x = s.cars[0].x + 0.5; s.player.y = s.cars[0].y;
  assert.match(C.toggleCar(s), /got in/);
  assert.ok(s.wanted >= 1); // taking a car raises wanted stars
  const x0 = s.player.x, y0 = s.player.y;
  for (let i = 0; i < 180; i++) C.move(s, { up: true }, 1 / 60);
  assert.ok(Math.hypot(s.player.x - x0, s.player.y - y0) > 1);
  assert.ok(s.police.length >= 1); // police respond
  assert.match(C.toggleCar(s), /got out/);
});
test("missions pay cash and police can bust you", () => {
  const s = C.newGame(3);
  s.player.x = s.mission.x; s.player.y = s.mission.y;
  const before = s.money; C.move(s, {}, 1 / 60);
  assert.ok(s.money > before && s.mission.done === 1);
  const s2 = C.newGame(3); s2.wanted = 3;
  s2.police = [{ x: s2.player.x + 0.5, y: s2.player.y, angle: 0, speed: 0 }];
  for (let i = 0; i < 300 && !s2.over; i++) C.move(s2, {}, 1 / 60);
  assert.match(s2.over, /Busted/);
});
test("page wires controls, minimap and HUD", () => {
  for (const id of ["city", "hud", "car-btn", "restart"]) assert.ok(page.includes(id), id);
  assert.match(page, /minimap/);
  assert.match(page, /Wanted/);
});
