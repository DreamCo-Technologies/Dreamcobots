import test from "node:test";
import assert from "node:assert/strict";
globalThis.window = globalThis;
for (const file of ["world-sims", "world-engine", "world-view", "world-play"]) await import(`../website/${file}.js`);
const { DreamWorld: W, DreamSims: S, DreamView: V, DreamPlay: Play } = globalThis;
const spec = (more) => ({ seed: "view", foes: 4, items: 6, questions: [{ q: "2 + 2?", options: ["4", "5"], answer: 0 }], ...more });
const fine = (picture, name) => {
  assert.ok(picture.list.length > 0, name);
  for (const item of picture.list) {
    assert.ok(V.SHAPES.includes(item.s), `${name} ${item.s}`);
    assert.match(item.c, /^#[0-9a-f]{6}$/i, name);
    for (const v of [...item.at, ...item.size]) assert.ok(Number.isFinite(v), name);
  }
  for (const v of [...picture.eye, ...picture.look]) assert.ok(Number.isFinite(v), name);
  assert.ok(Math.hypot(...picture.eye.map((v, i) => v - picture.look[i])) > 1, name);
};

test("every kind of world can be drawn at the start and while it is played", () => {
  for (const dims of [3, 4]) for (const kind of W.KINDS) {
    const s = W.create(spec({ kind, dims }));
    fine(V.scene(s, 16 / 9), kind);
    if (["code", "detective", "simulation"].includes(kind)) continue;
    for (let i = 0; i < 120; i += 1) W.step(s, W.robot(s), W.STEP);
    fine(V.scene(s, 9 / 16), kind);
  }
});

test("every simulation can be drawn at any moment, on a wide or tall screen", () => {
  for (const sim of Object.keys(S.LIST)) {
    const s = W.create(spec({ kind: "simulation", sim }));
    for (const part of [0, 0.5, 1]) for (const wide of [16 / 9, 4 / 5]) { s.frame = (s.run.frames.length - 1) * part; fine(V.scene(s, wide), sim); }
  }
});

test("things in another 4D layer are faint, and things in yours are solid", () => {
  const s = W.create(spec({ kind: "collect", dims: 4 }));
  const walls = V.scene(s, 1.6).list.filter((i) => i.size.join() === "2,1.6,2");
  assert.ok(walls.some((i) => i.a === 0.1) && walls.some((i) => i.a === undefined));
  assert.ok(V.scene(W.create(spec({ kind: "collect", dims: 3 })), 1.6).list.every((i) => i.a === undefined));
});

test("the player explains every kind of game", () => {
  assert.deepEqual(Object.keys(Play.HELP).sort(), [...W.KINDS].sort());
});

test("switch puzzle labels reflect the actual activation order and exit rule", () => {
  for (const dims of [3, 4]) {
    const s = W.create(spec({ kind: "puzzle", dims, items: 3 }));
    assert.equal(s.foes.length, 0);
    assert.ok(s.items.length >= 2);
    s.p.at = s.items[1].at.slice();
    const labels = V.scene(s, 1.6).labels;
    assert.ok(labels.some(label => label.text === "Switch 2"));
    W.step(s, {}, W.STEP);
    assert.equal(s.score, 0);
    s.p.at = s.items[0].at.slice();
    W.step(s, {}, W.STEP);
    assert.equal(s.score, 1);
    assert.match(s.say, /Next switch: 2/);
    assert.match(Play.HELP.puzzle, /numbered switches in order/);
    assert.ok(W.playtest(W.make(spec({kind:"puzzle", dims})).spec).won);
  }
});

test("sports targets have a distinct rendering and never attack the player", () => {
  for (const dims of [3, 4]) {
    const s = W.create(spec({kind:"target", dims}));
    assert.ok(s.foes.length);
    const t = s.foes[0];
    s.p.at = t.at.slice();
    const hp = s.hp, start = t.at.slice();
    for (let i = 0; i < 60; i++) W.step(s, {}, W.STEP);
    assert.equal(s.hp, hp);
    assert.deepEqual(t.at, start);
    assert.ok(V.scene(s, 1.6).list.some(item => item.s === "tube" && item.size.join() === "1.2,1.3,1.2"));
    assert.match(Play.HELP.target, /Space or the Throw button/);
    W.step(s, {fire:true}, W.STEP);
    assert.ok(s.events.includes("shot"));
    assert.ok(W.playtest(W.make(spec({kind:"target", dims})).spec).won);
  }
});

test("2D rules game ships a real no-WebGL UI with action buttons, undo and restart", () => {
  class Element {
    constructor(tag){this.tag=tag;this.children=[];this.handlers={};this.style={};this.dataset={};}
    append(...nodes){this.children.push(...nodes);}
    replaceChildren(...nodes){this.children=nodes;}
    setAttribute(k,v){this[k]=v;}
    addEventListener(k,v){this.handlers[k]=v;}
    removeEventListener(k){delete this.handlers[k];}
    click(){return this.handlers.click?.();}
  }
  const old=globalThis.document;
  const head=new Element("head"),holder=new Element("holder");
  globalThis.document={createElement:tag=>new Element(tag),head,getElementById:()=>null};
  const find=(n,text)=>n.textContent===text?n:n.children.map(c=>find(c,text)).find(Boolean);
  try {
    const ui=Play.attach(holder,{kind:"tabletop",activity:"story",title:"Beacon",seed:"ui"});
    assert.equal(ui.canvas,null);
    find(holder,"Pack supplies").click();
    assert.equal(ui.state().board.chapter,"crossing");
    find(holder,"Undo last action").click();
    assert.equal(ui.state().board.chapter,"arrival");
    find(holder,"Pack supplies").click();
    find(holder,"Help the stranded courier").click();
    find(holder,"Repair the beacon").click();
    assert.equal(ui.state().status,"won");
    find(holder,"Restart").click();
    assert.equal(ui.state().status,"playing");
    ui.stop();assert.equal(holder.children.length,0);
  }finally{globalThis.document=old;}
});
