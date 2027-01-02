import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
await import("../website/real-city-core.js");
await import("../website/industry-core.js");
await import("../website/game-categories-core.js");
const R = globalThis.DreamRealCity, I = globalThis.DreamIndustry, G = globalThis.DreamGameCategories;

test("real OSM data converts to roads and buildings grid", () => {
  const els = [
    { tags: { highway: "primary", name: "Main St" }, geometry: [{ lat: 41.875, lon: -87.63 }, { lat: 41.875, lon: -87.62 }] },
    { tags: { building: "yes" }, geometry: [{ lat: 41.876, lon: -87.628 }, { lat: 41.876, lon: -87.626 }, { lat: 41.877, lon: -87.626 }] }
  ];
  const g = R.toGrid(els, 41.8755, -87.624, 64, 1400);
  assert.equal(g.roads, 1); assert.equal(g.buildings, 1);
  assert.ok(g.roadCells > 10 && g.buildingCells > 5);
  assert.deepEqual(g.names, ["Main St"]);
  assert.match(R.geocodeUrl("Paris, France"), /nominatim/);
  assert.match(R.overpassQuery(1, 2, 700), /way\[building\]/);
});
test("every industry has structures, equipment, tools, software", () => {
  assert.ok(I.INDUSTRIES.length >= 12);
  for (const ind of I.INDUSTRIES) {
    assert.ok(ind.structures.length >= 4 && ind.equipment.length >= 4 && ind.tools.length >= 3 && ind.software.length >= 3, ind.id);
  }
  assert.equal(I.validatePlan("construction", [{ kind: "structure", name: "Bridge" }, { kind: "equipment", name: "Crane" }, { kind: "software", name: "Revit (BIM)" }]).ok, true);
  assert.ok(I.estimate([{ kind: "structure", name: "Bridge" }]).total > 0);
});
test("every game category is playable with score, hazards, win", () => {
  assert.ok(G.CATEGORIES.length >= 12);
  for (const cat of G.CATEGORIES.filter(c => !c.page)) {
    const s = G.newGame(cat.id, 5);
    s.player.x = s.items[0].x; s.player.y = s.items[0].y;
    G.step(s, {});
    assert.equal(s.score, 100, cat.id);
  }
  const s = G.newGame("puzzle", 5);
  s.items.forEach(i => { i.taken = true; }); s.items[0].taken = false;
  s.player.x = s.items[0].x; s.player.y = s.items[0].y; G.step(s, {});
  assert.equal(s.won, true);
});
test("pages wire real data, industries, categories", () => {
  const rc = readFileSync(new URL("../website/real-city-builder.html", import.meta.url), "utf8");
  const ib = readFileSync(new URL("../website/industry-builder.html", import.meta.url), "utf8");
  const gc = readFileSync(new URL("../website/game-categories.html", import.meta.url), "utf8");
  assert.match(rc, /OpenStreetMap/); assert.match(ib, /Industry Builder/); assert.match(gc, /All game categories/);
});
