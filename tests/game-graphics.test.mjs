import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
await import("../website/game-rules.js");
await import("../website/game-graphics.js");
const {DreamGameGraphics:g,DreamGame:game}=globalThis;

test("visual prompts compile deterministic original game packs with distinct themes",()=>{
  const names=["space","forest","ocean","desert","arcade"];
  const packs=names.map(n=>g.make("pixel "+n));
  assert.deepEqual(packs.map(p=>p.theme),names);
  assert.equal(new Set(packs.map(p=>p.graphics.texture)).size,5);
  assert.deepEqual(g.make("pixel forest"),g.make("pixel forest"));
  assert.equal(g.make("angular desert").graphics.sprite,"angular");
  assert.equal(g.make("rounded ocean").graphics.sprite,"rounded");
  assert.equal(g.make("pixel forest wall red sky #204060").palette.wall,"#dc3545");
  assert.equal(g.make("pixel forest wall red sky #204060").palette.sky,"#204060");
  assert.throws(()=>g.make("unknown visual format"),/supported/);
  assert.throws(()=>g.make(""),/Describe/);
});
test("asset atlas is original, bounded and contains no input image or active markup",()=>{
  const pack=g.make("pixel forest with <script>alert(1)</script>");
  const {svg,manifest}=g.atlas(pack);
  assert.deepEqual(manifest.assets.map(x=>x.role),g.ROLES);
  assert.equal(manifest.width,7*64);
  assert.equal(manifest.height,64);
  assert.deepEqual(manifest.assets.map(x=>x.x),[0,64,128,192,256,320,384]);
  assert.equal(manifest.assets.find(x=>x.role==="player").transparent,true);
  assert.equal(manifest.externalAssets,false);
  assert.doesNotMatch(svg,/<script|<image|href=|alert\(1\)|data:|foreignObject/i);
  assert.throws(()=>g.atlas({...pack,palette:{...pack.palette,wall:'" onload="bad()'}}),/Invalid color/);
});
test("studied aggregate colors only influence explicit theme blend, not original sprites",()=>{
  const before=g.make("pixel forest");
  const after=g.make("pixel forest",["#000000","#ffffff"]);
  assert.notEqual(after.palette.sky,before.palette.sky);
  assert.equal(after.palette.coin,before.palette.coin);
  assert.deepEqual(after.graphics,before.graphics);
  assert.throws(()=>g.make("forest",[]),/valid studied palette/);
  assert.throws(()=>g.make("forest",["javascript:evil"]),/valid studied palette/);
});
test("canvas game graphics draw measurable independent texture and sprite shapes",()=>{
  const calls=[];
  const ctx={fillRect(...x){calls.push(["rect",...x,this.fillStyle]);},beginPath(){},arc(...x){calls.push(["arc",...x,this.fillStyle]);},moveTo(){},lineTo(){},closePath(){},fill(){calls.push(["fill",this.fillStyle]);}};
  const pack=g.make("rounded ocean");
  g.draw(ctx,"floor",10,20,32,pack.palette,pack.graphics);
  assert.deepEqual(calls[0],["rect",10,20,32,32,pack.palette.floor]);
  const floorCount=calls.length;assert.ok(floorCount>1);
  g.draw(ctx,"player",40,20,32,pack.palette,pack.graphics);
  assert.ok(calls.slice(floorCount).some(a=>a[0]==="arc"));
  assert.throws(()=>g.draw(ctx,"evil",0,0,1,pack.palette,pack.graphics),/Unknown game asset/);
});
function png(width,height){
  const b=new Uint8Array(33);b.set([137,80,78,71,13,10,26,10]);let d=new DataView(b.buffer);
  d.setUint32(8,13);b.set([73,72,68,82],12);d.setUint32(16,width);d.setUint32(20,height);return b;
}
test("rights and bounded raster formats are checked before decoding",()=>{
  assert.throws(()=>g.header(png(64,64),false),/permission/);
  assert.throws(()=>g.header(png(64,64),"true"),/permission/);
  assert.deepEqual(g.header(png(64,32),true),{format:"png",width:64,height:32,mime:"image/png"});
  assert.throws(()=>g.header(png(5000,32),true),/bounds/);
  assert.throws(()=>g.header(png(0,3),true),/bounds/);
  const bogus=new Uint8Array(33);bogus.set([137,80,78,71]);assert.throws(()=>g.header(bogus,true),/Only PNG/);
  assert.throws(()=>g.header(new TextEncoder().encode('<svg onload="evil()"></svg>'),true),/Only PNG/);
  const jpeg=new Uint8Array([255,216,255,192,0,11,8,0,32,0,64,1,1,17,0,255,217]);
  assert.deepEqual(g.header(jpeg,true),{format:"jpeg",width:64,height:32,mime:"image/jpeg"});
  jpeg[5]=255;assert.throws(()=>g.header(jpeg,true),/Malformed JPEG/);
});
test("raster sample yields colors, transparency and edges; no source pixels retained",()=>{
  const data=new Uint8ClampedArray([255,255,255,255,0,0,0,255,255,0,0,0,0,0,0,255]);
  const m=g.analyze(data,2,2,true);
  assert.deepEqual(m.palette.map(p=>p.color),["#000000","#ffffff"]);
  assert.equal(m.transparentFraction,.25);
  assert.equal(m.edgeDensity,.5);
  assert.equal(m.sourcePixelsRetained,false);
  assert.deepEqual(m.visibleSampleBounds,{x:0,y:0,width:2,height:2});
  assert.throws(()=>g.analyze(data,2,2,false),/permission/);
  assert.throws(()=>g.analyze(data,129,2,true),/bounded/);
  assert.equal(g.analyze(new Uint8ClampedArray(4),1,1,true).meanLuminance,null);
});
test("tile grid is declared by user, never guessed, and rejects partial cells",()=>{
  assert.deepEqual(g.grid(128,64,32),{tileSize:32,columns:4,rows:2,cells:8,inferred:false});
  assert.equal(g.grid(129,64,32),null);
  assert.equal(g.grid(128,64,"32"),null);
  assert.equal(g.grid(128,64,0),null);
});
test("graphics recipe survives saves, moves, resizing and sanitizes untrusted metadata",()=>{
  const pack=g.make("pixel forest"),level=game.preset("collect");
  level.style={...pack.palette,graphics:pack.graphics,win:"Keep my win text",wallHeight:2.2,light:.8};
  const loaded=game.clean(JSON.parse(JSON.stringify(level)));
  assert.deepEqual(loaded.style.graphics,pack.graphics);
  assert.deepEqual(game.resize(loaded,12,8).style.graphics,pack.graphics);
  assert.deepEqual(game.step(loaded,"right").level.style.graphics,pack.graphics);
  assert.equal(loaded.style.win,"Keep my win text");
  assert.equal(loaded.style.light,.8);
  assert.equal(game.styleOf({style:{graphics:{texture:"<script>",sprite:"pixel"}}}).graphics,undefined);
  assert.equal(game.styleOf(game.preset("collect")).graphics,undefined);
});
test("existing GameTitan and vibe-builder routes reach the actual graphics controls",()=>{
  const read=p=>readFileSync(new URL("../website/"+p,import.meta.url),"utf8");
  const page=read("game-builder.html"),ui=read("game-graphics-ui.js"),builder=read("game-builder.js");
  for(const id of ["graphics-prompt","graphics-rights","graphics-source","graphics-study","graphics-build","graphics-apply","graphics-preview","graphics-svg","graphics-png","graphics-json","game-png-4k"])assert.match(page,new RegExp('id="'+id+'"'));
  assert.match(page,/src="game-graphics\.js"/);
  assert.match(page,/src="game-graphics-ui\.js"/);
  assert.match(builder,/artist\.draw\(target/);
  assert.match(builder,/drawBoard\(context, canvas\.width, canvas\.height, false\)/);
  assert.match(builder,/drawBoard\(target, output\.width, output\.height, true\)/);
  assert.match(builder,/output\.width = 3840;/);
  assert.match(builder,/output\.height = 2160;/);
  assert.match(builder,/DreamGameGraphicsUI\.attach/);
  for(const source of ["gametitan-studio.html","vibe-game-builder.html"])assert.match(read(source),/game-builder\.html#game-graphics/);
  assert.doesNotMatch(ui,/\bfetch\s*\(|XMLHttpRequest|WebSocket|localStorage|sendBeacon/);
});
