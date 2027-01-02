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
  assert.equal(D.world("make a chess game").customRequired,true);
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
      if (g.activity) { assert.equal(parsed.spec.activity,g.activity,g.id);assert.equal(parsed.spec.dims,2,g.id); }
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
  const parsed = D.world("Make it a VR spatial game", before);
  assert.equal(parsed.customRequired, true);
  assert.match(parsed.note, /requires custom implementation/);
  assert.equal(D.world("Make a 4D prototype inspired by GTA", null, "puzzle_logic").spec.kind, "puzzle");
});

test("favorite titles suggest generic mechanics without assuming the user likes them", () => {
  const parts = D.gamePartSuggestions("Need for Speed, Call of Duty, Grand Theft Auto");
  for (const id of ["racing_laps","city_missions","arena_action"]) {
    const p = parts.find(p => p.id === id);
    assert.ok(p, id);
    assert.equal(p.rating, 0, id);
  }
  const explicit = D.gamePartSuggestions("I love racing and city missions, but dislike multiplayer");
  assert.equal(explicit.find(p => p.id === "racing_laps").rating,3);
  assert.equal(explicit.find(p => p.id === "city_missions").rating,3);
  assert.equal(explicit.find(p => p.id === "online_play").rating,-1);
  const customization = D.gamePartSuggestions("I like car customization");
  assert.equal(customization.find(p=>p.id==="vehicle_customization").rating,3);
  assert.ok(!customization.some(p=>p.id==="driving" && p.rating>0));
  const mixed = D.gamePartSuggestions("I like driving and hate racing");
  assert.equal(mixed.find(p=>p.id==="driving").rating,3);
  assert.equal(mixed.find(p=>p.id==="racing_laps").rating,-1);
  const unknown = D.gamePartSuggestions("An unknown title");
  assert.ok(unknown.length && unknown.every(p=>p.rating===0));
  for (const genre of D.genreCatalog()) assert.ok(D.gamePartSuggestions(genre.example).length, genre.id);
});

test("confirmed parts rank a compatible runtime, honor exclusions and preserve missing features", () => {
  const ratings = [
    {id:"city_missions",rating:3}, {id:"driving",rating:2}, {id:"racing_laps",rating:1},
    {id:"arena_action",rating:1}, {id:"vehicle_customization",rating:3}, {id:"online_play",rating:-1}
  ];
  const plan = D.planGameParts(ratings,4);
  assert.equal(plan.runtime,"city");
  assert.deepEqual(plan.local.map(p=>p.id),["city_missions","driving"]);
  assert.deepEqual(new Set(plan.remaining.map(p=>p.id)),new Set(["racing_laps","arena_action","vehicle_customization"]));
  assert.equal(plan.customRequired,true);
  assert.match(plan.brief,/Avoid: Online multiplayer/);
  assert.deepEqual(plan,D.planGameParts(ratings.slice().reverse(),4));
  assert.ok(!/Need for Speed|Call of Duty|Grand Theft Auto/.test(plan.brief));
  assert.ok(W.make(D.world(plan.preview.prompt,null,plan.preview.genre_id).spec).test.won);
  const different = D.planGameParts([{id:"racing_laps",rating:3},{id:"city_missions",rating:1}]);
  assert.equal(different.runtime,"race");
  const avoid = D.planGameParts([{id:"driving",rating:3},{id:"racing_laps",rating:-1}]);
  assert.equal(avoid.runtime,"city");
  assert.equal(D.planGameParts([{id:"driving",rating:3},{id:"racing_laps",rating:-1},{id:"city_missions",rating:-1}]).preview,null);
  assert.equal(D.planGameParts([{id:"crafting",rating:3}]).preview,null);
  for(const bad of [[],[{id:"bad",rating:3}],[{id:"driving",rating:4}],[{id:"driving",rating:1},{id:"driving",rating:2}]]) assert.throws(()=>D.planGameParts(bad));
});

test("the maker exposes user confirmation, a separate local preview and custom design handoff", () => {
  const page = readFileSync(new URL("../website/dream-maker.js",import.meta.url),"utf8");
  assert.match(page,/Confirm ratings and make a design/);
  assert.match(page,/Use local preview only/);
  assert.match(page,/Open full design in coding builder/);
  assert.match(page,/D\.planGameParts\(Array\.from\(ratings/);
});

test("favorite-parts UI confirmation, preview selection, handoff and stale design reset", async () => {
  // Exercise the actual panel function and event callbacks with lightweight DOM
  // doubles; this is not a browser layout or rendering certification.
  class Element {
    constructor(tag,text,attrs) { this.tag=tag; this.textContent=text; this.children=[]; this.handlers={}; this.value=""; Object.assign(this,attrs); }
    append(...children) { this.children.push(...children); }
    replaceChildren(...children) { this.children=children; }
    setAttribute(key,value) { this[key]=value; }
    addEventListener(name,cb) { this.handlers[name]=cb; }
    click() { return this.handlers.click?.(); }
  }
  const el=(tag,text="",attrs={})=>new Element(tag,text,attrs);
  const button=(text,act)=>{const node=el("button",text);node.addEventListener("click",act);return node;};
  const row=(...nodes)=>{const node=el("div");node.append(...nodes);return node;};
  const find=(node,fn)=>fn(node)?node:node.children.map(n=>find(n,fn)).find(Boolean);
  const idea={value:"Create a game inspired by Need for Speed and GTA"};
  let mode, notice;
  const page = readFileSync(new URL("../website/dream-maker.js",import.meta.url),"utf8");
  const body=page.slice(page.indexOf("  function gamePartsPanel()"),page.indexOf("  function choose(next, keep)"));
  const mod=await import("data:text/javascript,"+encodeURIComponent("export const make=({D,el,button,row,by,setMode,say})=>{"+body+"return gamePartsPanel();}"));
  const panel=mod.make({D,el,button,row,by:id=>{assert.equal(id,"idea");return idea;},setMode:value=>mode=value,say:value=>notice=value});
  const analyze=find(panel,n=>n.id==="game-parts-analyze");
  analyze.click();
  for (const label of ["City missions and pickups","Arcade driving","Vehicle customization"]) {
    const node=find(panel,n=>n["aria-label"]==="Rate "+label);
    assert.ok(node,label);node.value="3";node.handlers.change();
  }
  find(panel,n=>n.textContent==="Confirm ratings and make a design").click();
  const handoff=find(panel,n=>n.textContent==="Open full design in coding builder");
  const brief=decodeURIComponent(handoff.href.split("idea=")[1]);
  assert.match(brief,/Vehicle customization/);
  assert.doesNotMatch(brief,/Need for Speed|GTA/);
  find(panel,n=>n.textContent==="Use local preview only").click();
  assert.equal(mode,"vibe");
  assert.match(idea.value,/city sandbox/);
  assert.match(notice,/unimplemented mechanics are excluded/);
  const input=find(panel,n=>n.id==="game-part-ideas");
  input.value="Something different";input.handlers.input();
  assert.equal(find(panel,n=>n.textContent==="Open full design in coding builder"),undefined);
});

test("all 17 original 2D activities have legal actions, objectives, and deterministic robot wins", () => {
  const names=Object.keys(W.BOARD_NAMES);
  assert.equal(names.length,17);
  for(const activity of names) for(const seed of ["board-a","board-b","board-c"]){
    const built=W.make({kind:"tabletop",activity,dims:4,seed});
    assert.equal(built.spec.dims,2,activity);
    assert.equal(built.spec.activity,activity);
    assert.ok(built.test.won,activity);
    assert.deepEqual(W.playtest(built.spec),built.test,activity);
    const s=W.create(built.spec);
    assert.ok(W.boardView(s).actions.length);
    const before=JSON.stringify(s.board);
    assert.equal(W.boardAction(s,"invalid"),false,activity);
    assert.equal(JSON.stringify(s.board),before,activity);
    assert.ok(V.scene(s,1.6).list.length,activity);
  }
  assert.throws(()=>W.create({kind:"tabletop",activity:"not-a-rule"}),/Unknown 2D/);
});

test("turn actions implement real economic, combat, construction and loss conditions", () => {
  const make=activity=>W.create({kind:"tabletop",activity,seed:"mechanics"});
  const act=(s,id)=>assert.equal(W.boardAction(s,id),true,id);
  let s=make("tower");
  act(s,"wave");assert.equal(s.status,"lost");
  s=make("tower");act(s,"tower:0");assert.equal(s.board.gold,6);assert.equal(s.board.lanes[0],1);assert.ok(W.rewind(s));assert.equal(s.board.gold,9);assert.equal(s.board.lanes[0],0);
  s=make("deck");act(s,"draft:blade");act(s,"card:0");assert.equal(s.board.enemy,15);assert.equal(s.board.energy,2);act(s,"end");assert.equal(s.board.hp,12);
  s=make("factory");act(s,"run");assert.equal(s.board.goods,0);act(s,"place:0:belt");act(s,"place:1:processor");act(s,"place:2:belt");for(let j=0;j<3;j++)act(s,"run");assert.equal(s.status,"won");
  s=make("build");assert.equal(W.boardAction(s,"place:0"),false);for(const i of [13,14,15,16])act(s,"place:"+i);assert.equal(s.status,"won");assert.ok(W.rewind(s));assert.equal(s.status,"playing");
  s=make("story");act(s,"rush");act(s,"alone");act(s,"repair");assert.equal(s.status,"lost");
  s=make("life");for(let i=0;i<8&&s.status==="playing";i++)act(s,"work");assert.equal(s.status,"lost");
  s=make("social");const wrong=(s.board.hidden+1)%3;act(s,"vote:"+wrong);assert.equal(s.status,"lost");
  s=make("moba");act(s,"ability");assert.equal(s.board.cool,3);assert.equal(s.board.minions[1],0);assert.equal(W.boardAction(s,"ability"),false);
  s=make("vehicle");act(s,"boost");assert.equal(s.board.speed,2);assert.equal(s.board.distance,5);
  s=make("rhythm");for(let j=0;j<500&&s.status==="playing";j++)W.step(s,{},W.STEP);assert.equal(s.status,"lost");
});

test("2D preference parts can produce real rules games without falsely allowing 4D", () => {
  const plan=D.planGameParts([{id:"tower_waves",rating:3}],2);
  assert.equal(plan.runtime,"tabletop:tower");assert.equal(plan.preview.dims,2);assert.equal(plan.customRequired,false);
  const four=D.planGameParts([{id:"tower_waves",rating:3}],4);
  assert.equal(four.preview.dims,2);assert.equal(four.customRequired,true);
  const parsed=D.world("Make a 4D rhythm dance game");
  assert.equal(parsed.spec.kind,"tabletop");assert.equal(parsed.spec.activity,"rhythm");assert.equal(parsed.spec.dims,2);
  assert.match(parsed.note,/preview is 2D/);
  assert.ok(!parsed.did.includes("4D: on"));
  assert.equal(D.world("Make a chess game").customRequired,true);
});

test("visual rhythm uses the requested BPM and actual cue windows", () => {
  const parsed=D.world("Make a 128 BPM rhythm dance game");
  assert.equal(parsed.spec.bpm,128);
  const s=W.create(parsed.spec);
  assert.ok(Math.abs(s.board.cues[1].t-s.board.cues[0].t-60/128)<1e-9);
  assert.equal(W.clean({kind:"tabletop",activity:"rhythm",bpm:300}).bpm,180);
  assert.ok(W.playtest(parsed.spec).won);
});
