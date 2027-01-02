// DreamCo's own 3D and 4D game rules. No pictures here, so the same code runs in a page, a test or a saved game.
// "4D" is real: a point has x, y, z and w. Walls and platforms can exist in one part of w and not in another,
// and time can also be moved backwards.
(function (root) {
  const CELL = 2;
  const TAU = Math.PI * 2;
  const KINDS = ["collect", "city", "puzzle", "target", "race", "shooter", "survival", "platform", "quiz", "code", "detective", "simulation"];
  const SIZE = 0.55;
  const STEP = 1 / 60;
  const clamp = function (v, a, b) { return Math.max(a, Math.min(b, v)); };
  const far = function (a, b) { return Math.hypot(a[0] - b[0], a[2] - b[2]); };

  function randomFrom(text) {
    let seed = 2166136261;
    for (const letter of String(text)) seed = Math.imul(seed ^ letter.charCodeAt(0), 16777619) >>> 0;
    return function () {
      seed = (seed + 0x6d2b79f5) >>> 0;
      let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function shuffle(list, random) { for (let i = list.length - 1; i > 0; i -= 1) { const j = Math.floor(random() * (i + 1)); const keep = list[i]; list[i] = list[j]; list[j] = keep; } return list; }

  /** Fill in and limit every setting, so a saved or shared file can never break the engine. */
  function clean(raw) {
    if (!raw || typeof raw !== "object" || KINDS.indexOf(raw.kind) === -1) throw new Error("That is not a DreamCo world.");
    const whole = function (value, low, high, normal) { const n = Number(value); return Number.isFinite(n) ? clamp(Math.round(n), low, high) : normal; };
    const text = function (value, most, normal) { return typeof value === "string" && value.trim() ? value.trim().slice(0, most) : normal; };
    const hex = /^#[0-9a-fA-F]{6}$/;
    const base = { sky: "#1b2b5a", low: "#6f8fd6", floor: "#44506e", wall: "#7a89b8", item: "#ffd23f", foe: "#ff4d6d", goal: "#3dffa2", player: "#5ec8ff", light: "#fff4dc" };
    const style = {};
    Object.keys(base).forEach(function (key) { style[key] = raw.style && hex.test(raw.style[key]) ? raw.style[key] : base[key]; });
    const dims = Number(raw.dims) === 4 ? 4 : 3;
    const spec = {
      schema: "dreamco.world.v1", kind: raw.kind, dims: dims, title: text(raw.title, 60, "My world"), by: text(raw.by, 60, ""), theme: text(raw.theme, 20, "day"), style: style,
      cols: whole(raw.cols, 7, 25, 15), rows: whole(raw.rows, 7, 21, 11), layers: dims === 4 ? whole(raw.layers, 2, 4, 3) : 1,
      moveSpeed: whole(raw.moveSpeed, 3, 10, 6), items: whole(raw.items, 0, 30, 6), foes: whole(raw.foes, 0, 16, 2), hard: whole(raw.hard, 0, 2, 1), seconds: whole(raw.seconds, 10, 180, 40), laps: whole(raw.laps, 1, 9, 2),
      maze: raw.maze === true, win: text(raw.win, 120, "You won!"), music: text(raw.music, 20, ""), seed: text(raw.seed, 300, "dream")
    };
    if (spec.kind === "quiz") {
      spec.questions = (Array.isArray(raw.questions) ? raw.questions : []).slice(0, 40).map(function (row) {
        const options = (row && Array.isArray(row.options) ? row.options : []).slice(0, 4).map(function (o) { return String(o).slice(0, 80); });
        return { q: String(row && row.q || "").slice(0, 240), options: options, answer: whole(row && row.answer, 0, Math.max(0, options.length - 1), 0) };
      }).filter(function (row) { return row.q.trim() && row.options.length > 1; });
      if (!spec.questions.length) throw new Error("A quiz world needs at least one question with two answers.");
    }
    if (spec.kind === "simulation") {
      spec.sim = root.DreamSims && root.DreamSims.LIST[raw.sim] ? raw.sim : "ecosystem";
      spec.params = {};
      if (raw.params && typeof raw.params === "object") Object.keys(raw.params).slice(0, 12).forEach(function (key) { const n = Number(raw.params[key]); if (Number.isFinite(n)) spec.params[key] = n; });
    }
    return spec;
  }

  // ---- Building the place ----------------------------------------------------
  const id = function (x, z, w) { return x + "," + z + "," + w; };
  const middle = function (cell) { return [(cell[0] + 0.5) * CELL, 0, (cell[1] + 0.5) * CELL, cell[2]]; };
  const cellOf = function (at) { return [Math.floor(at[0] / CELL), Math.floor(at[2] / CELL), Math.round(at[3])]; };

  /** Shortest ways from one cell. In 4D worlds the fourth direction is walked like any other. */
  function paths(map, start, avoid) {
    const seen = new Map([[id(start[0], start[1], start[2]), 0]]);
    const from = new Map();
    const queue = [start];
    for (let head = 0; head < queue.length; head += 1) {
      const at = queue[head];
      const key = id(at[0], at[1], at[2]);
      [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]].forEach(function (d) {
        const x = at[0] + d[0], z = at[1] + d[1], w = at[2] + d[2];
        const next = id(x, z, w);
        if (seen.has(next) || !open(map, x, z, w) || (avoid && avoid.has(next))) return;
        seen.set(next, seen.get(key) + 1);
        from.set(next, at);
        queue.push([x, z, w]);
      });
    }
    return { seen: seen, from: from, order: queue };
  }

  function open(map, x, z, w) { return Boolean(map.walls[w] && map.walls[w][z] && map.walls[w][z][x] === 0); }

  function arena(spec, random) {
    const cols = spec.maze ? spec.cols | 1 : spec.cols;
    const rows = spec.maze ? spec.rows | 1 : spec.rows;
    const walls = [];
    for (let w = 0; w < spec.layers; w += 1) {
      const layer = Array.from({ length: rows }, function (_, z) { return Array.from({ length: cols }, function (_2, x) { return !x || !z || x === cols - 1 || z === rows - 1 || spec.maze ? 1 : 0; }); });
      if (spec.maze) {
        const stack = [[1, 1]];
        layer[1][1] = 0;
        while (stack.length) {
          const at = stack[stack.length - 1];
          const next = [[2, 0], [-2, 0], [0, 2], [0, -2]].filter(function (d) { return layer[at[1] + d[1]] && layer[at[1] + d[1]][at[0] + d[0]] === 1 && at[0] + d[0] > 0 && at[1] + d[1] > 0 && at[0] + d[0] < cols - 1 && at[1] + d[1] < rows - 1; });
          if (!next.length) { stack.pop(); continue; }
          const d = next[Math.floor(random() * next.length)];
          layer[at[1] + d[1] / 2][at[0] + d[0] / 2] = 0;
          layer[at[1] + d[1]][at[0] + d[0]] = 0;
          stack.push([at[0] + d[0], at[1] + d[1]]);
        }
        for (let i = 0; i < cols * rows / 14; i += 1) { const x = 1 + Math.floor(random() * (cols - 2)); const z = 1 + Math.floor(random() * (rows - 2)); if ((x + z) % 2) layer[z][x] = 0; }
      } else if (spec.kind === "city") {
        // Orthogonal street grid; original building blocks, not a real or copied city.
        for (let z = 2; z < rows - 1; z += 1) for (let x = 2; x < cols - 1; x += 1) {
          if (x % 4 >= 2 && z % 4 >= 2) layer[z][x] = 1;
        }
      } else if (spec.kind !== "quiz") {
        for (let i = 0; i < cols * rows * 0.09; i += 1) { const x = 2 + Math.floor(random() * (cols - 4)); const z = 1 + Math.floor(random() * (rows - 2)); if (x > 2 || z > 2) layer[z][x] = 1; }
      }
      // A solid wall cuts each layer in two at a different place. The only way past is through the fourth direction.
      if (spec.layers > 1 && spec.kind !== "quiz") { const cut = 3 + Math.floor((w + 0.5) * (cols - 6) / spec.layers); for (let z = 0; z < rows; z += 1) layer[z][cut] = 1; }
      layer[1][1] = 0;
      walls.push(layer);
    }
    const map = { type: "arena", cols: cols, rows: rows, layers: spec.layers, walls: walls, start: [1, 1, 0] };
    if (spec.kind === "quiz") map.start = [Math.floor(cols / 2), rows - 3, 0];
    const reach = paths(map, map.start);
    const spots = reach.order.filter(function (c) { return reach.seen.get(id(c[0], c[1], c[2])) > 4; });
    const goal = spots[spots.length - 1] || map.start;
    const rest = shuffle(spots.slice(0, -1), random);
    map.goal = goal;
    map.items = ["collect", "city", "puzzle"].includes(spec.kind) ? rest.splice(0, spec.kind === "collect" ? spec.items : Math.max(1, Math.min(spec.kind === "puzzle" ? 12 : 30, spec.items))) : [];
    map.foes = rest.filter(function (c) { return reach.seen.get(id(c[0], c[1], c[2])) > 5; }).slice(0, ["quiz", "puzzle"].includes(spec.kind) ? 0 : spec.kind === "target" ? Math.max(1, spec.foes) : spec.foes);
    map.reach = reach.seen.size;
    return map;
  }

  function track(spec, random) {
    const count = 12;
    const wide = 26 + spec.cols * 1.6;
    const deep = 20 + spec.rows * 1.6;
    const corners = Array.from({ length: count }, function (_, i) { const a = i / count * TAU; const r = 0.72 + random() * 0.42; return [Math.cos(a) * wide * r, Math.sin(a) * deep * r]; });
    const line = [];
    for (let i = 0; i < count; i += 1) for (let k = 0; k < 14; k += 1) {
      const t = k / 14;
      const p = [-1, 0, 1, 2].map(function (n) { return corners[(i + n + count) % count]; });
      line.push([0, 1].map(function (axis) { return 0.5 * (2 * p[1][axis] + (p[2][axis] - p[0][axis]) * t + (2 * p[0][axis] - 5 * p[1][axis] + 4 * p[2][axis] - p[3][axis]) * t * t + (3 * p[1][axis] - p[0][axis] - 3 * p[2][axis] + p[3][axis]) * t * t * t); }));
    }
    const blocks = [];
    if (spec.layers > 1) for (let at = 20; at < line.length - 8; at += 24) { const free = Math.floor(random() * spec.layers); for (let w = 0; w < spec.layers; w += 1) if (w !== free) blocks.push({ at: at, w: w }); }
    return { type: "track", line: line, half: 4.2, blocks: blocks, layers: spec.layers };
  }

  function climb(spec, random) {
    const pads = [{ at: [0, 0, 0, 0], half: 2.4 }];
    const total = 8 + spec.hard * 4 + Math.floor(spec.items / 3);
    let layer = 0;
    for (let i = 1; i < total; i += 1) {
      const last = pads[pads.length - 1];
      const half = 2.1 - spec.hard * 0.35 + random() * 0.4;
      const gap = 1.5 + random() * (1 + spec.hard * 0.5);
      if (spec.layers > 1 && i % 2 === 0) { const next = shuffle([layer - 1, layer + 1].filter(function (w) { return w >= 0 && w < spec.layers; }), random)[0]; layer = next; }
      pads.push({ at: [clamp(last.at[0] + (random() * 2 - 1) * 1.8, -9, 9), Math.max(0, last.at[1] + Math.round((random() * 1.7 - 0.7) * 2) / 2), last.at[2] - last.half - half - gap, layer], half: half });
    }
    return { type: "climb", pads: pads, layers: spec.layers };
  }

  function design(spec) {
    const random = randomFrom(spec.kind + "#" + spec.seed);
    if (spec.kind === "race") return track(spec, random);
    if (spec.kind === "platform") return climb(spec, random);
    if (spec.kind === "detective") return { type: "panel" };
    if (spec.kind === "simulation") return { type: "panel" };
    if (spec.kind === "code") {
      const small = Object.assign({}, spec, { cols: clamp(spec.cols, 7, 11), rows: clamp(spec.rows, 7, 9), layers: spec.layers > 1 ? 2 : 1, foes: 0 });
      const map = arena(small, random);
      map.items = [];
      return map;
    }
    return arena(spec, random);
  }

  // ---- Playing ---------------------------------------------------------------
  function create(input) {
    const spec = clean(input);
    const map = design(spec);
    const s = { spec: spec, map: map, t: 0, status: "playing", say: "", score: 0, hp: spec.kind === "platform" ? 5 : 3, hurt: 0, cool: 0, events: [], items: [], foes: [], shots: [], past: [], rewinds: 0, random: randomFrom("play" + spec.seed) };
    s.p = { at: [0, 0, 0, 0], v: [0, 0, 0], face: 0, ground: true };
    if (map.type === "arena") {
      s.p.at = middle(map.start);
      s.items = map.items.map(function (c) { return { at: middle(c), got: false }; });
      s.foes = map.foes.map(function (c, i) { return foe(spec, middle(c), i); });
      s.need = ["shooter", "target"].includes(spec.kind) ? s.foes.length : ["collect", "city", "puzzle"].includes(spec.kind) ? s.items.length : spec.kind === "quiz" ? spec.questions.length : 0;
    }
    if (spec.kind === "city") { s.vehicle = false; s.actionHeld = false; }
    if (map.type === "track") {
      s.p.at = [map.line[0][0], 0, map.line[0][1], 0];
      s.p.face = Math.atan2(map.line[1][0] - map.line[0][0], map.line[1][1] - map.line[0][1]);
      s.speed = 0; s.along = 0; s.place = 1; s.wait = 1.5;
      s.rivals = Array.from({ length: clamp(spec.foes || 3, 1, 5) }, function (_, i) { return { along: -2 - i * 2.2, side: i % 2 ? 1.8 : -1.8, speed: [12, 14, 15.5][spec.hard] - i * 0.8, at: [0, 0, 0, 0], face: 0 }; });
      s.rivals.forEach(function (r) { ride(map, r); });
      s.need = spec.laps;
    }
    if (map.type === "climb") {
      s.p.at = [0, 0, 0, 0];
      s.pad = 0;
      s.items = map.pads.slice(1, -1).map(function (pad) { return { at: [pad.at[0], pad.at[1], pad.at[2], pad.at[3]], got: false }; });
      s.need = map.pads.length - 1;
    }
    if (spec.kind === "quiz") ask(s);
    if (spec.kind === "code") { s.walk = null; s.tries = 0; }
    if (spec.kind === "detective") { s.round = 0; s.need = 3; s.machine = machine(spec, 0); s.probes = []; s.tries = 0; }
    if (spec.kind === "simulation") {
      const sim = root.DreamSims.LIST[spec.sim];
      s.params = {};
      sim.params.forEach(function (p) { const given = spec.params[p.id]; s.params[p.id] = Number.isFinite(given) ? clamp(given, p.min, p.max) : p.value; });
      s.run = root.DreamSims.run(spec.sim, s.params, spec.seed);
      s.frame = 0;
      s.going = false;
    }
    return s;
  }

  function foe(spec, at, i) { return { at: at.slice(), home: at.slice(), hp: spec.kind === "shooter" || spec.kind === "survival" ? 1 + (spec.hard > 1 ? 1 : 0) : 1, way: i % 2 ? 1 : -1, axis: i % 3 === 0 ? 2 : 0, face: 0 }; }

  function ride(map, r) {
    const n = map.line.length;
    const spot = ((r.along % n) + n) % n;
    const a = map.line[Math.floor(spot)], b = map.line[(Math.floor(spot) + 1) % n];
    const t = spot - Math.floor(spot);
    r.face = Math.atan2(b[0] - a[0], b[1] - a[1]);
    r.at = [a[0] + (b[0] - a[0]) * t + Math.cos(r.face) * r.side, 0, a[1] + (b[1] - a[1]) * t - Math.sin(r.face) * r.side, r.at[3] || 0];
  }

  function ask(s) {
    const row = s.spec.questions[s.score];
    const cols = s.map.cols;
    const random = randomFrom(s.spec.seed + s.score);
    const order = shuffle(row.options.map(function (_, i) { return i; }), random);
    s.pads = order.map(function (option, i) { const x = (i + 1) * cols / (order.length + 1); return { at: [x * CELL, 0, CELL * 2.6, 0], option: option, text: row.options[option], tried: false }; });
    s.question = row.q;
    s.armed = false;
  }

  function solid(s, x, z, w) {
    const layer = s.map.walls[Math.round(w)];
    if (!layer) return true;
    for (const dx of [-SIZE, SIZE]) for (const dz of [-SIZE, SIZE]) { const row = layer[Math.floor((z + dz) / CELL)]; if (!row || row[Math.floor((x + dx) / CELL)] !== 0) return true; }
    return false;
  }

  function slide(s, at, vx, vz, dt) {
    if (!solid(s, at[0] + vx * dt, at[2], at[3])) at[0] += vx * dt;
    if (!solid(s, at[0], at[2] + vz * dt, at[3])) at[2] += vz * dt;
  }

  /** Move through the fourth direction, then settle on the nearest layer. */
  function shift(s, push, dt, blocked) {
    const p = s.p;
    if (s.map.layers < 2) return;
    const next = clamp(p.at[3] + (push ? push * 3 * dt : clamp(Math.round(p.at[3]) - p.at[3], -3 * dt, 3 * dt)), 0, s.map.layers - 1);
    if (!blocked || Math.round(next) === Math.round(p.at[3]) || !blocked(next)) p.at[3] = next;
  }

  function wound(s, text) {
    if (s.hurt > 0) return;
    s.hp -= 1;
    s.hurt = 1.3;
    s.events.push("hurt");
    if (s.hp <= 0) end(s, "lost", text);
  }

  function end(s, status, text) { if (s.status !== "playing") return; s.status = status; s.say = text; s.events.push(status); }

  const SAVED = ["t", "score", "hp", "hurt", "cool", "speed", "along", "place", "wait", "pad", "question", "armed", "vehicle", "actionHeld"];
  function remember(s) {
    const kept = { p: JSON.parse(JSON.stringify(s.p)) };
    SAVED.forEach(function (key) { kept[key] = s[key]; });
    ["items", "foes", "shots", "rivals", "pads"].forEach(function (key) { if (s[key]) kept[key] = s[key].map(function (row) { return Object.assign({}, row, { at: row.at.slice() }); }); });
    s.past.push(kept);
    if (s.past.length > 100) s.past.shift();
  }

  /** Time is a direction too: step back through the last ten seconds. */
  function rewind(s) {
    if (["code", "detective", "simulation"].indexOf(s.spec.kind) !== -1 || s.status === "won" || !s.past.length) return false;
    const kept = s.past.pop();
    Object.keys(kept).forEach(function (key) { s[key] = kept[key]; });
    s.status = "playing";
    s.say = "";
    s.rewinds += 1;
    s.lastKept = s.t;
    return true;
  }

  function step(s, input, dt) {
    s.events = [];
    if (s.spec.kind === "simulation") { if (s.going) { s.frame = Math.min(s.run.frames.length - 1, s.frame + dt * s.run.rate); if (s.frame >= s.run.frames.length - 1) { s.going = false; s.status = s.run.win ? "won" : "playing"; s.say = s.run.say; s.events.push(s.run.win ? "won" : "stop"); } } return s; }
    if (s.spec.kind === "code") { if (s.walk && s.walk.at < s.walk.steps.length - 1) { s.walk.at = Math.min(s.walk.steps.length - 1, s.walk.at + dt * 3.2); if (s.walk.at >= s.walk.steps.length - 1) { s.say = s.walk.say; if (s.walk.ok) end(s, "won", s.spec.win); else s.events.push("hurt"); } } return s; }
    if (s.spec.kind === "detective") return s;
    if (s.status !== "playing") return s;
    if (!(s.t - (s.lastKept || 0) < 0.1 && s.past.length)) { remember(s); s.lastKept = s.t; }
    s.t += dt;
    s.hurt = Math.max(0, s.hurt - dt);
    s.cool = Math.max(0, s.cool - dt);
    if (s.map.type === "track") return drive(s, input, dt);
    if (s.map.type === "climb") return jump(s, input, dt);
    return walk(s, input, dt);
  }

  function walk(s, input, dt) {
    const p = s.p;
    const size = Math.max(1, Math.hypot(input.x || 0, input.z || 0));
    if (s.spec.kind === "city") {
      if (input.fire && !s.actionHeld) { s.vehicle = !s.vehicle; s.say = s.vehicle ? "Driving mode" : "Walking mode"; }
      s.actionHeld = Boolean(input.fire);
    }
    const speed = s.spec.kind === "city" && s.vehicle ? Math.max(10, s.spec.moveSpeed) : s.spec.moveSpeed;
    const vx = (input.x || 0) / size * speed, vz = (input.z || 0) / size * speed;
    if (vx || vz) p.face = Math.atan2(vx, vz);
    p.v = [vx, 0, vz];
    slide(s, p.at, vx, vz, dt);
    shift(s, input.w || 0, dt, function (w) { return solid(s, p.at[0], p.at[2], w); });
    const layer = Math.round(p.at[3]);
    s.items.forEach(function (item, i) {
      if (item.got || Math.round(item.at[3]) !== layer || far(item.at, p.at) >= 1.05) return;
      if (s.spec.kind === "puzzle" && i !== s.score) return;
      item.got = true; s.score += 1; s.events.push("item");
      if (s.spec.kind === "puzzle") s.say = s.score === s.need ? "All switches activated. Find the exit." : "Next switch: " + (s.score + 1);
    });
    if (s.spec.kind === "quiz") {
      const pad = s.pads.find(function (row) { return far(row.at, p.at) < 1.5; });
      if (!pad) s.armed = true;
      else if (s.armed && !pad.tried) {
        if (pad.option === s.spec.questions[s.score].answer) { s.score += 1; s.events.push("item"); if (s.score >= s.need) end(s, "won", s.spec.win); else { ask(s); s.say = "Right!"; } }
        else { pad.tried = true; s.mistakes = (s.mistakes || 0) + 1; s.say = "Not that one. Try again."; s.events.push("hurt"); }
      }
      return s;
    }
    if (s.spec.kind !== "target") foes(s, dt);
    if (["shooter", "survival", "target"].includes(s.spec.kind) && input.fire && !s.cool) { s.cool = 0.28; s.shots.push({ at: [p.at[0], 0, p.at[2], layer], v: [Math.sin(p.face) * 20, Math.cos(p.face) * 20], life: 1.1 }); s.events.push("shot"); }
    s.shots = s.shots.filter(function (shot) {
      shot.at[0] += shot.v[0] * dt; shot.at[2] += shot.v[1] * dt; shot.life -= dt;
      const row = s.map.walls[shot.at[3]][Math.floor(shot.at[2] / CELL)];
      if (shot.life <= 0 || !row || row[Math.floor(shot.at[0] / CELL)] !== 0) return false;
      const hit = s.foes.find(function (f) { return f.hp > 0 && Math.round(f.at[3]) === shot.at[3] && far(f.at, shot.at) < 1; });
      if (!hit) return true;
      hit.hp -= 1;
      if (hit.hp <= 0) { s.score += 1; s.events.push("boom"); }
      return false;
    });
    if (s.spec.kind === "survival") {
      s.foes = s.foes.filter(function (f) { return f.hp > 0; });
      s.next = (s.next === undefined ? 2 : s.next) - dt;
      if (s.next <= 0 && s.foes.length < 4 + s.spec.hard * 2) { s.next = 4.5 - s.spec.hard; const spots = shuffle(Array.from(paths(s.map, cellOf(p.at)).seen.entries()).filter(function (row) { return row[1] > 7; }), s.random); if (spots.length) s.foes.push(foe(s.spec, middle(spots[0][0].split(",").map(Number)), 0)); }
      if (s.t >= s.spec.seconds) end(s, "won", s.spec.win);
    }
    if (["shooter", "target"].includes(s.spec.kind) && s.score >= s.need) end(s, "won", s.spec.win);
    if (["collect", "city", "puzzle"].includes(s.spec.kind) && s.score >= s.need) { const goal = middle(s.map.goal); if (layer === goal[3] && far(goal, p.at) < 1.2) end(s, "won", s.spec.win); }
    return s;
  }

  function foes(s, dt) {
    const p = s.p;
    const speed = [2, 2.7, 3.3][s.spec.hard];
    s.flowAge = (s.flowAge || 0) - dt;
    if (s.flowAge <= 0 || !s.flow) { s.flow = paths(s.map, cellOf(p.at)); s.flowAge = 0.35; }
    s.foes.forEach(function (f) {
      if (f.hp <= 0) return;
      const at = cellOf(f.at);
      const steps = s.flow.seen.get(id(at[0], at[1], at[2]));
      const next = s.flow.from.get(id(at[0], at[1], at[2]));
      // They follow in space, but they can't leave their own layer of the fourth direction.
      if (s.spec.kind !== "city" && steps !== undefined && steps < (s.spec.kind === "survival" ? 99 : 6 + s.spec.hard) && Math.round(p.at[3]) === at[2] && (!next || next[2] === at[2])) {
        const aim = next && steps > 1 ? middle(next) : p.at;
        const size = Math.max(0.01, far(aim, f.at));
        f.face = Math.atan2(aim[0] - f.at[0], aim[2] - f.at[2]);
        slide(s, f.at, (aim[0] - f.at[0]) / size * speed, (aim[2] - f.at[2]) / size * speed, dt);
      } else {
        const before = f.at[f.axis];
        slide(s, f.at, f.axis === 0 ? f.way * speed * 0.6 : 0, f.axis === 2 ? f.way * speed * 0.6 : 0, dt);
        f.face = f.axis === 0 ? f.way * Math.PI / 2 : f.way > 0 ? 0 : Math.PI;
        if (Math.abs(f.at[f.axis] - before) < 1e-6 || Math.abs(f.at[f.axis] - f.home[f.axis]) > CELL * 3) { f.way = -f.way; if (Math.abs(f.at[f.axis] - f.home[f.axis]) > CELL * 3) f.at[f.axis] = before; }
      }
      if (s.spec.kind !== "city" && Math.round(f.at[3]) === Math.round(p.at[3]) && far(f.at, p.at) < 1.05) wound(s, "They got you. Press Play again, or rewind time.");
    });
  }

  function nearest(map, at, about) {
    const n = map.line.length;
    let best = 0, gap = Infinity;
    for (let k = -8; k <= 10; k += 1) { const i = ((Math.round(about) + k) % n + n) % n; const d = Math.hypot(map.line[i][0] - at[0], map.line[i][1] - at[2]); if (d < gap) { gap = d; best = Math.round(about) + k; } }
    return { along: best, gap: gap };
  }

  function drive(s, input, dt) {
    const p = s.p;
    if (s.wait > 0) { s.wait -= dt; return s; }
    const near = nearest(s.map, p.at, s.along);
    const off = near.gap > s.map.half;
    const top = off ? 7 : 19;
    const push = input.z ? -input.z : 0;
    s.speed += (push > 0 ? 15 * push : push * 24) * dt - s.speed * 0.35 * dt;
    if (s.speed > top) s.speed -= Math.min(s.speed - top, 30 * dt);
    s.speed = Math.max(-5, s.speed);
    p.face -= (input.x || 0) * 2.3 * clamp(s.speed / 7, -1, 1) * dt;
    p.at[0] += Math.sin(p.face) * s.speed * dt;
    p.at[2] += Math.cos(p.face) * s.speed * dt;
    shift(s, input.w || 0, dt);
    s.map.blocks.forEach(function (b) { const at = s.map.line[b.at]; if (b.w === Math.round(p.at[3]) && Math.hypot(at[0] - p.at[0], at[1] - p.at[2]) < 3.6 && s.speed > 3 && !s.hurt) { s.speed = 2; s.hurt = 1.2; s.events.push("hurt"); s.say = "Blocked in this layer. Shift through the fourth dimension."; } });
    if (near.along > s.along - 3) s.along = near.along;
    const n = s.map.line.length;
    s.rivals.forEach(function (r) {
      r.along += r.speed * dt / gapAt(s.map, r.along);
      ride(s.map, r);
      if (far(r.at, p.at) < 1.9 && !s.hurt) { s.speed *= 0.72; s.hurt = 0.5; s.events.push("bump"); }
    });
    const lap = Math.floor(s.along / n);
    if (lap > s.score) { s.score = lap; s.events.push("item"); }
    s.place = 1 + s.rivals.filter(function (r) { return r.along > s.along; }).length;
    if (s.score >= s.need) end(s, "won", s.spec.win);
    else if (s.rivals.some(function (r) { return r.along >= n * s.need; })) end(s, "lost", "Another car finished first. Try again.");
    return s;
  }

  function gapAt(map, along) { const n = map.line.length; const i = ((Math.floor(along) % n) + n) % n; const a = map.line[i], b = map.line[(i + 1) % n]; return Math.max(0.3, Math.hypot(a[0] - b[0], a[1] - b[1])); }

  function under(s) {
    const p = s.p.at;
    let best = null;
    s.map.pads.forEach(function (pad, i) { if (Math.abs(pad.at[3] - p[3]) <= 0.6 && Math.abs(pad.at[0] - p[0]) < pad.half + 0.2 && Math.abs(pad.at[2] - p[2]) < pad.half + 0.2 && pad.at[1] <= p[1] + 0.05 && (!best || pad.at[1] > best.top)) best = { top: pad.at[1], i: i }; });
    return best;
  }

  function jump(s, input, dt) {
    const p = s.p;
    const size = Math.max(1, Math.hypot(input.x || 0, input.z || 0));
    p.v[0] = (input.x || 0) / size * 6.5;
    p.v[2] = (input.z || 0) / size * 6.5;
    if (p.v[0] || p.v[2]) p.face = Math.atan2(p.v[0], p.v[2]);
    if (input.jump && p.ground) { p.v[1] = 9.6; p.ground = false; s.events.push("jump"); }
    shift(s, input.w || 0, dt);
    const floor = under(s);
    p.at[0] += p.v[0] * dt;
    p.at[2] += p.v[2] * dt;
    p.v[1] -= 22 * dt;
    p.at[1] += p.v[1] * dt;
    p.ground = false;
    if (floor && p.v[1] <= 0 && p.at[1] <= floor.top) { p.at[1] = floor.top; p.v[1] = 0; p.ground = true; if (floor.i > s.pad) { s.pad = floor.i; s.score = floor.i; } }
    s.items.forEach(function (item) { if (!item.got && Math.abs(item.at[3] - p.at[3]) < 0.6 && far(item.at, p.at) < 1 && Math.abs(item.at[1] - p.at[1]) < 1.6) { item.got = true; s.events.push("item"); } });
    if (p.at[1] < -9 + Math.min(0, s.map.pads[s.pad].at[1])) { const pad = s.map.pads[s.pad]; s.hurt = 0; wound(s, "Out of hearts. Try again, or rewind time."); p.at = [pad.at[0], pad.at[1] + 0.5, pad.at[2], pad.at[3]]; p.v = [0, 0, 0]; }
    if (s.pad === s.map.pads.length - 1 && p.ground) end(s, "won", s.spec.win);
    return s;
  }

  // ---- A game about writing code ----------------------------------------------
  const HEAD = [[0, 1], [1, 0], [0, -1], [-1, 0]];
  function readProgram(text) {
    const words = String(text).toLowerCase().replace(/(\/\/|#).*$/gm, " ").replace(/[()]/g, " ").replace(/[;,]/g, " ").match(/[a-z]+|\d+|[{}]|\S/g) || [];
    let at = 0;
    const block = function (inner) {
      const list = [];
      while (at < words.length) {
        const word = words[at];
        at += 1;
        if (word === "}") { if (inner) return list; throw new Error("There is a } with no { before it."); }
        if (["forward", "back", "left", "right", "ana", "kata"].indexOf(word) !== -1) { let times = 1; if (/^\d+$/.test(words[at] || "")) { times = Math.min(99, Number(words[at])); at += 1; } for (let i = 0; i < times; i += 1) list.push({ go: word }); continue; }
        if (word === "repeat" || word === "while" || word === "if") {
          const row = { go: word };
          const value = words[at];
          at += 1;
          if (word === "repeat") { if (!/^\d+$/.test(value || "")) throw new Error("Say how many times, like: repeat 3 { forward }"); row.times = Math.min(99, Number(value)); }
          else { if (["wall", "clear"].indexOf(value) === -1) throw new Error("Use wall or clear, like: " + word + " clear { forward }"); row.test = value; }
          if (words[at] !== "{") throw new Error("Put { after " + word + ".");
          at += 1;
          row.inside = block(true);
          list.push(row);
          continue;
        }
        throw new Error("I don't know the word \"" + word + "\". Use forward, back, left, right, repeat, if or while.");
      }
      if (inner) throw new Error("A { is missing its }.");
      return list;
    };
    return block(false);
  }

  /** Run a player's program on the map. It can only move the robot; it is never run as real code. */
  function runProgram(s, text) {
    const program = readProgram(text);
    const map = s.map;
    const steps = [{ cell: map.start.slice(), head: 0 }];
    let used = 0;
    const now = function () { return steps[steps.length - 1]; };
    const ahead = function (sign) { const n = now(); return [n.cell[0] + HEAD[n.head][0] * sign, n.cell[1] + HEAD[n.head][1] * sign, n.cell[2]]; };
    const done = function () { return now().cell.join() === map.goal.join(); };
    let crash = null;
    const run = function (list) {
      for (const row of list) {
        if (crash || done()) return;
        used += 1;
        if (used > 2000) { crash = "Your program never stops. Check the loop."; return; }
        if (row.go === "left" || row.go === "right") steps.push({ cell: now().cell, head: (now().head + (row.go === "left" ? 1 : 3)) % 4 });
        else if (row.go === "repeat") for (let i = 0; i < row.times && !crash && !done(); i += 1) run(row.inside);
        else if (row.go === "if" || row.go === "while") { const yes = function () { return open(map, ...ahead(1)) === (row.test === "clear"); }; if (row.go === "if") { if (yes()) run(row.inside); } else while (!crash && !done() && yes()) { used += 1; if (used > 2000) crash = "Your program never stops. Check the loop."; else run(row.inside); } }
        else {
          const next = row.go === "ana" || row.go === "kata" ? [now().cell[0], now().cell[1], now().cell[2] + (row.go === "ana" ? 1 : -1)] : ahead(row.go === "back" ? -1 : 1);
          if (!open(map, ...next)) { crash = "The robot hit a wall."; return; }
          steps.push({ cell: next, head: now().head });
        }
      }
    };
    run(program);
    const ok = !crash && done();
    s.tries += 1;
    s.walk = { steps: steps, at: 0, ok: ok, say: ok ? s.spec.win : crash || "The program ended before the goal." };
    s.status = "playing";
    s.say = "";
    return s.walk;
  }

  /** The shortest plan, written the way a person would write it. */
  function solveProgram(s) {
    const map = s.map;
    const ways = paths(map, map.start);
    const cells = [];
    let at = map.goal;
    while (at && at.join() !== map.start.join()) { cells.unshift(at); at = ways.from.get(id(at[0], at[1], at[2])); }
    let head = 0;
    let here = map.start;
    const out = [];
    cells.forEach(function (cell) {
      if (cell[2] !== here[2]) out.push(cell[2] > here[2] ? "ana" : "kata");
      else {
        const want = HEAD.findIndex(function (d) { return d[0] === cell[0] - here[0] && d[1] === cell[1] - here[1]; });
        const turn = (want - head + 4) % 4;
        if (turn === 1) out.push("left"); if (turn === 3) out.push("right"); if (turn === 2) out.push("left", "left");
        head = want;
        out.push("forward");
      }
      here = cell;
    });
    const lines = [];
    out.forEach(function (word) { const last = lines[lines.length - 1]; if (last && last[0] === word) last[1] += 1; else lines.push([word, 1]); });
    return lines.map(function (row) { return row[0] + (row[1] > 1 ? " " + row[1] : ""); }).join("\n");
  }

  // ---- A game about reverse engineering ----------------------------------------
  const digits = function (n) { return String(Math.abs(n)); };
  const RULES = {
    add: { say: function (a) { return "It adds " + a + "."; }, run: function (n, a) { return n + a; }, a: [2, 19] },
    times: { say: function (a) { return "It multiplies by " + a + "."; }, run: function (n, a) { return n * a; }, a: [2, 9] },
    from: { say: function (a) { return "It takes your number away from " + a + "."; }, run: function (n, a) { return a - n; }, a: [10, 60] },
    line: { say: function (a, b) { return "It multiplies by " + a + ", then adds " + b + "."; }, run: function (n, a, b) { return n * a + b; }, a: [2, 6], b: [1, 9] },
    square: { say: function (a) { return "It multiplies the number by itself, then adds " + a + "."; }, run: function (n, a) { return n * n + a; }, a: [0, 9] },
    remain: { say: function (a) { return "It gives what is left after dividing by " + a + "."; }, run: function (n, a) { return ((n % a) + a) % a; }, a: [3, 9] },
    flip: { say: function () { return "It writes the number backwards."; }, run: function (n) { return Number(digits(n).split("").reverse().join("")); } },
    digits: { say: function () { return "It adds the digits together."; }, run: function (n) { return digits(n).split("").reduce(function (sum, d) { return sum + Number(d); }, 0); } }
  };
  const BY_LEVEL = [["add", "times", "from"], ["line", "square", "remain", "times"], ["line", "square", "remain", "flip", "digits"]];

  function machine(spec, round) {
    const random = randomFrom(spec.seed + "machine" + round);
    const names = BY_LEVEL[clamp(spec.hard + (round > 1 ? 1 : 0), 0, 2)];
    const name = names[Math.floor(random() * names.length)];
    const pick = function (range) { return range ? range[0] + Math.floor(random() * (range[1] - range[0] + 1)) : 0; };
    return { name: name, a: pick(RULES[name].a), b: pick(RULES[name].b), tests: [12 + Math.floor(random() * 30), 47 + Math.floor(random() * 40)] };
  }

  /** Feed the machine a number and see what comes out. */
  function probe(s, n) {
    if (!Number.isInteger(n) || Math.abs(n) > 9999) throw new Error("Use a whole number up to 9999.");
    if (s.probes.length >= 8) throw new Error("No tests left. Work out the rule from what you saw.");
    if (s.machine.tests.indexOf(n) !== -1) throw new Error("That number is in the final question. Try a different one.");
    const out = RULES[s.machine.name].run(n, s.machine.a, s.machine.b);
    s.probes.push([n, out]);
    s.events = ["shot"];
    return out;
  }

  function predict(s, answers) {
    const m = s.machine;
    const right = m.tests.every(function (n, i) { return Number(answers[i]) === RULES[m.name].run(n, m.a, m.b) && String(answers[i]).trim() !== ""; });
    s.tries += 1;
    s.events = [right ? "item" : "hurt"];
    if (!right) { s.say = "Not yet. Compare your tests again."; return false; }
    s.score += 1;
    s.say = "You worked it out. " + RULES[m.name].say(m.a, m.b);
    if (s.score >= s.need) end(s, "won", s.say + " " + s.spec.win);
    else { s.round += 1; s.machine = machine(s.spec, s.round); s.probes = []; }
    return true;
  }

  /** Which rules still fit what was seen? Used to prove every machine can be worked out. */
  function fits(probes) {
    const found = [];
    Object.keys(RULES).forEach(function (name) { const rule = RULES[name]; const as = rule.a || [0, 0], bs = rule.b || [0, 0]; for (let a = as[0]; a <= as[1]; a += 1) for (let b = bs[0]; b <= bs[1]; b += 1) if (probes.every(function (row) { return rule.run(row[0], a, b) === row[1]; })) found.push({ name: name, a: a, b: b }); });
    return found;
  }

  // ---- The robot player ---------------------------------------------------------
  function clearShot(s, f) {
    const p = s.p.at;
    const gap = far(f.at, p);
    for (let d = 0; d < gap; d += 0.4) { const x = p[0] + (f.at[0] - p[0]) * d / gap, z = p[2] + (f.at[2] - p[2]) * d / gap; if (s.map.walls[Math.round(p[3])][Math.floor(z / CELL)][Math.floor(x / CELL)] !== 0) return false; }
    return gap < 15;
  }

  function robot(s) {
    const p = s.p;
    if (s.map.type === "track") {
      const n = s.map.line.length;
      const aim = s.map.line[((s.along + 5) % n + n) % n];
      let turn = Math.atan2(aim[0] - p.at[0], aim[1] - p.at[2]) - p.face;
      turn = Math.atan2(Math.sin(turn), Math.cos(turn));
      const here = ((s.along % n) + n) % n;
      const coming = s.map.blocks.filter(function (b) { const ahead = (b.at - here + n) % n; return ahead < 14; }).map(function (b) { return b.w; });
      const layer = Math.round(p.at[3]);
      let w = 0;
      if (coming.indexOf(layer) !== -1) { const free = Array.from({ length: s.map.layers }, function (_, k) { return k; }).filter(function (k) { return coming.indexOf(k) === -1; })[0]; w = Math.sign(free - layer); }
      return { x: clamp(-turn * 3, -1, 1), z: Math.abs(turn) > 0.6 && s.speed > 11 ? 0.2 : -1, w: w };
    }
    if (s.map.type === "climb") {
      const now = s.map.pads[s.pad];
      const next = s.map.pads[Math.min(s.pad + 1, s.map.pads.length - 1)];
      const dx = next.at[0] - p.at[0], dz = next.at[2] - p.at[2];
      const edge = p.at[2] < now.at[2] - now.half + 0.45;
      const gap = Math.hypot(dx, dz);
      return { x: Math.abs(dx) > 0.15 ? clamp(dx, -1, 1) : 0, z: gap > 0.3 ? clamp(dz, -1, 1) : 0, jump: p.ground && edge, w: p.ground ? 0 : Math.abs(next.at[3] - p.at[3]) > 0.08 ? Math.sign(next.at[3] - p.at[3]) : 0 };
    }
    if (s.spec.kind === "quiz") {
      const pad = s.pads.find(function (row) { return row.option === s.spec.questions[s.score].answer; });
      if (!s.armed) return { x: 0, z: 1 };
      if (p.at[2] < CELL * 4 && Math.abs(pad.at[0] - p.at[0]) > 0.4) return { x: clamp(pad.at[0] - p.at[0], -1, 1), z: p.at[2] < CELL * 3.6 ? 1 : 0 };
      return { x: clamp(pad.at[0] - p.at[0], -1, 1), z: Math.abs(pad.at[0] - p.at[0]) < 0.5 ? -1 : 0 };
    }
    const alive = s.foes.filter(function (f) { return f.hp > 0; });
    const layer = Math.round(p.at[3]);
    const near = alive.filter(function (f) { return Math.round(f.at[3]) === layer; }).sort(function (a, b) { return far(a.at, p.at) - far(b.at, p.at); });
    if (!["collect", "city", "puzzle"].includes(s.spec.kind) && near.length && clearShot(s, near[0])) {
      const f = near[0];
      const x = f.at[0] - p.at[0], z = f.at[2] - p.at[2];
      const size = Math.max(0.001, Math.hypot(x, z));
      const back = size < 4 && !solid(s, p.at[0] - x / size * 0.8, p.at[2] - z / size * 0.8, p.at[3]) && Math.floor(s.t * 3) % 2;
      return back ? { x: -x / size, z: -z / size } : { x: x / size * 0.05, z: z / size * 0.05, fire: true };
    }
    const danger = new Set();
    alive.forEach(function (f) { const c = cellOf(f.at); for (let x = -1; x <= 1; x += 1) for (let z = -1; z <= 1; z += 1) danger.add(id(c[0] + x, c[1] + z, c[2])); });
    const goals = ["collect", "city", "puzzle"].includes(s.spec.kind) ? (s.items.some(function (i) { return !i.got; }) ? (s.spec.kind === "puzzle" ? [s.items[s.score].at] : s.items.filter(function (i) { return !i.got; }).map(function (i) { return i.at; })) : [middle(s.map.goal)]) : (s.spec.kind === "survival" ? near : alive).map(function (f) { return f.at; });
    if (!goals.length) return {};
    const at = cellOf(p.at);
    for (const avoid of s.spec.kind === "collect" ? [danger, null] : [null]) {
      const way = paths(s.map, at, avoid);
      const best = goals.map(cellOf).filter(function (c) { return way.seen.has(id(c[0], c[1], c[2])); }).sort(function (a, b) { return way.seen.get(id(a[0], a[1], a[2])) - way.seen.get(id(b[0], b[1], b[2])); })[0];
      if (!best) continue;
      let next = best;
      while (way.from.get(id(next[0], next[1], next[2])) && way.from.get(id(next[0], next[1], next[2])).join() !== at.join()) next = way.from.get(id(next[0], next[1], next[2]));
      const aim = next.join() === at.join() ? goals.slice().sort(function (a, b) { return far(a, p.at) - far(b, p.at); })[0] : middle(next);
      const off = [aim[0] - p.at[0], aim[2] - p.at[2]];
      if (next[2] !== at[2]) { const mid = middle(at); return { x: clamp((mid[0] - p.at[0]) * 3, -1, 1) * 0.3, z: clamp((mid[2] - p.at[2]) * 3, -1, 1) * 0.3, w: next[2] - at[2] }; }
      // Line up with the middle of the corridor first, so corners never catch.
      if (Math.abs(off[0]) > 0.12 && Math.abs(off[1]) > 0.12) { const mid = middle(at); const along = next[0] !== at[0] ? 2 : 0; const slip = mid[along] - p.at[along]; if (Math.abs(slip) > 0.3) return along ? { x: 0, z: Math.sign(slip) } : { x: Math.sign(slip), z: 0 }; }
      return { x: Math.abs(off[0]) > 0.08 ? clamp(off[0] * 2, -1, 1) : 0, z: Math.abs(off[1]) > 0.08 ? clamp(off[1] * 2, -1, 1) : 0 };
    }
    return {};
  }

  /** Can this world be won? A robot plays it from start to finish with the same rules as a person. */
  function playtest(spec) {
    const s = create(spec);
    if (spec.kind === "code") { const text = solveProgram(s); const made = runProgram(s, text); return { won: made.ok, seconds: 0, how: "a robot wrote a program that reached the goal", program: text }; }
    if (spec.kind === "detective") {
      for (let round = 0; round < s.need; round += 1) {
        [1, 2, 3, 10, 104, 105, 211, 340].forEach(function (n) { probe(s, n); });
        const left = fits(s.probes);
        const answers = s.machine.tests.map(function (n) { return new Set(left.map(function (r) { return RULES[r.name].run(n, r.a, r.b); })); });
        if (!left.length || answers.some(function (set) { return set.size !== 1; })) return { won: false, seconds: 0 };
        if (!predict(s, answers.map(function (set) { return Array.from(set)[0]; }))) return { won: false, seconds: 0 };
      }
      return { won: true, seconds: 0, how: "every machine can be worked out in 8 tests" };
    }
    if (spec.kind === "simulation") { const found = root.DreamSims.solve(s.spec.sim, s.spec.seed); return { won: Boolean(found), seconds: 0, how: "a robot found settings that reach the goal", params: found }; }
    const most = s.spec.kind === "survival" ? s.spec.seconds + 2 : s.spec.kind === "race" ? 60 * s.spec.laps + 30 : 240;
    while (s.status === "playing" && s.t < most) step(s, robot(s), STEP);
    return { won: s.status === "won", seconds: Math.round(s.t), hearts: s.hp, how: "a robot player won it in " + Math.round(s.t) + " seconds" };
  }

  /** Try different layouts until the robot wins one. Fewer enemies are used only when nothing else works. */
  function make(input) {
    let spec = clean(input);
    const asked = spec.foes;
    for (let attempt = 0; attempt < 60; attempt += 1) {
      if (attempt && attempt % 12 === 0 && spec.foes) spec = Object.assign({}, spec, { foes: Math.max(0, spec.foes - 2) });
      const tried = Object.assign({}, spec, { seed: attempt ? spec.seed.replace(/~\d+$/, "") + "~" + attempt : spec.seed });
      const test = playtest(tried);
      if (test.won) return { spec: tried, test: test, note: tried.foes < asked ? "I used " + tried.foes + " enemies so it can be won." : "" };
    }
    throw new Error("I couldn't make a version that can be won. Try fewer enemies or a bigger place.");
  }

  root.DreamWorld = { CELL: CELL, KINDS: KINDS, STEP: STEP, clean: clean, create: create, design: design, step: step, rewind: rewind, robot: robot, playtest: playtest, make: make, paths: paths, open: open, middle: middle, cellOf: cellOf, readProgram: readProgram, runProgram: runProgram, solveProgram: solveProgram, probe: probe, predict: predict, fits: fits, randomFrom: randomFrom, shuffle: shuffle };
})(typeof globalThis !== "undefined" ? globalThis : this);
