import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
globalThis.window = globalThis;
for (const file of ["world-sims","world-engine","world-view","world-play","maker-words","maker-share"]) await import(`../website/${file}.js`);
const { DreamWorld: W, DreamView: V, DreamWords: D, DreamShare: X } = globalThis;

test("named inspirations create original playable genre prototypes in 3D and 4D", () => {
  for (const [title, kind] of [["Need for Speed","race"],["Call of Duty","shooter"],["Grand Theft Auto","city"]]) {
    for (const dims of [3,4]) {
      const parsed = D.world(`Build an original ${dims}D game inspired by ${title}`);
      assert.equal(parsed.spec.kind, kind);
      assert.equal(parsed.spec.dims, dims);
      assert.match(parsed.note, /not a recreation/);
      assert.notEqual(parsed.spec.title, title);
      const made = W.make(parsed.spec);
      assert.ok(made.test.won);
      assert.ok(W.playtest(made.spec).won);
      assert.ok(V.scene(W.create(made.spec), 16/9).list.length > 0);
    }
  }
});
test("city has street buildings, mission pickups, passive pedestrians, and a vehicle toggle that rewinds", () => {
  const spec = W.make(D.world("Make an original 3D city sandbox with 4 missions and 3 pedestrians").spec).spec;
  const s = W.create(spec);
  assert.equal(s.spec.kind,"city");
  assert.equal(s.need,4);
  assert.equal(s.foes.length,3);
  assert.ok(s.map.walls[0][2][2]);
  assert.ok(W.open(s.map,1,2,0));
  assert.equal(s.vehicle,false);
  W.step(s,{fire:true,x:1},W.STEP);
  assert.equal(s.vehicle,true);
  assert.equal(Math.hypot(s.p.v[0],s.p.v[2]),10);
  W.step(s,{fire:true},W.STEP);
  assert.equal(s.vehicle,true);
  const before = s.hp;
  s.foes[0].at=s.p.at.slice();
  W.step(s,{},W.STEP);
  assert.equal(s.hp,before);
  W.step(s,{fire:true},W.STEP);
  assert.equal(s.vehicle,false);
  assert.ok(W.rewind(s));
  assert.equal(s.vehicle,false);
  assert.ok(W.playtest(spec).won);
});
test("unsupported multiplayer, unknown genres and game mechanics are not silently certified", () => {
  assert.match(D.world("build a multiplayer racing game").note,/local prototype only/);
  assert.match(D.world("build a completely imaginary genre").note,/don't recognize/);
  assert.match(D.world("make a chess game").note,/don't have built-in rules for chess/);
  assert.equal(D.world("a shooter with 4 enemy drones").spec.foes,4);
});
test("authorized telemetry analyzer reports observed motion and rejects invalid frames", () => {
  const frames=[0,.5,1].map(t=>({t,entities:[{id:"opaque",type:"player",pos:[t*6,10-4.905*t*t,0],vel:[6,-9.81*t,0]}]}));
  const report=D.telemetry(frames);
  assert.equal(report.maxObservedHorizontalSpeed,6);
  assert.equal(report.meanObservedVerticalAcceleration,-9.81);
  assert.equal(report.motionSamples,2);
  assert.ok(!JSON.stringify(report).includes("opaque"));
  assert.throws(()=>D.telemetry([frames[1],frames[0]]),/Invalid telemetry/);
  assert.throws(()=>D.telemetry([frames[0],{t:1,entities:[]}]),/No repeated/);
  const bad=structuredClone(frames);
  bad[0].entities[0].vel[0]=Infinity;
  assert.throws(()=>D.telemetry(bad),/Invalid or duplicate/);
});
test("single-file web export round-trips city missions without external assets", async () => {
  globalThis.fetch = async name => ({ok:true,text:async()=>readFileSync(new URL(`../website/${name}`,import.meta.url),"utf8")});
  const spec=W.make(D.world("Make a 4D city sandbox").spec).spec;
  const html=await X.game(spec,null,null);
  assert.deepEqual(X.readBack(html).value,spec);
  assert.ok(html.includes("DreamPlay.attach"));
  assert.ok(!/<script[^>]*src=/.test(html));
  assert.ok(!html.includes("dreamco-song"));
  assert.ok(W.playtest(X.readBack(html).value).won);
});

test("canonical catalog covers all requested families and runs every locally mapped category", () => {
  const catalog = D.genreCatalog();
  const required = "action_adventure platformer fps_tps_shooter rpg_jrpg_arpg rts_grand_strategy moba fighting_brawler racing_vehicle sports_athletics survival_crafting sandbox_voxel horror_stealth puzzle_logic rhythm_music visual_novel_narrative card_board_tabletop roguelike_roguelite city_tycoon_management flight_space_sim mmo_social_party vr_ar_spatial educational_serious engineering_digital_twin tower_defense".split(" ");
  assert.ok(required.every(id => catalog.some(g => g.id === id)));
  assert.equal(new Set(catalog.map(g => g.id)).size, catalog.length);
  assert.ok(catalog.length >= 53);
  for (const g of catalog) {
    assert.equal(D.genreMatches(g.example)[0]?.id, g.id, g.example);
    const parsed = D.world(g.example, null, g.id);
    assert.deepEqual(parsed.genres, [g.id]);
    if (g.status === "custom_required") {
      assert.equal(parsed.customRequired, true, g.id);
      assert.ok(g.missing.length > 0 && parsed.note.includes("requires custom implementation"), g.id);
    } else {
      assert.equal(parsed.customRequired, false, g.id);
      assert.equal(parsed.spec.kind, g.kind, g.id);
      if (g.sim) assert.equal(parsed.spec.sim, g.sim, g.id);
      assert.ok(W.make(parsed.spec).test.won, g.id);
      if (g.status === "local_prototype") assert.ok(parsed.note.includes("local playable slice only"), g.id);
    }
  }
  assert.throws(() => D.world("game", null, "not_a_genre"), /Unknown genre/);
  assert.equal(D.world("Create a sports game with 3 targets").spec.foes, 3);
  assert.equal(D.world("Create a puzzle with 4 switches").spec.items, 4);
});

test("custom category requests cannot be silently satisfied by an unrelated runtime", () => {
  const before = D.world("Create a 3D racing game").spec;
  const parsed = D.world("Make it a rhythm dance game", before);
  assert.equal(parsed.customRequired, true);
  assert.match(parsed.note, /requires custom implementation/);
  assert.equal(D.world("Make a 4D prototype inspired by GTA", null, "puzzle_logic").spec.kind, "puzzle");
});
