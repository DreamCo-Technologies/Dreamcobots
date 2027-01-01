// Reverse engineering for songs, videos, 3D files, sales records and lessons. It measures how something works.
// It never copies the tune, the pictures or the words, so what you build next is your own.
(function (root) {
  const NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
  const MAJOR = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88];
  const MINOR = [6.33, 2.68, 3.52, 5.38, 2.6, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17];
  const mean = function (list) { return list.reduce(function (a, b) { return a + b; }, 0) / Math.max(1, list.length); };

  function match(a, b) { const x = mean(a), y = mean(b); let top = 0, p = 0, q = 0; for (let i = 0; i < a.length; i += 1) { top += (a[i] - x) * (b[i] - y); p += (a[i] - x) * (a[i] - x); q += (b[i] - y) * (b[i] - y); } return p && q ? top / Math.sqrt(p * q) : 0; }

  /** Speed, key, loudness and energy of a recording. */
  function sound(samples, rate) {
    const step = Math.max(1, Math.round(rate / 11025));
    const speed = rate / step;
    const from = Math.max(0, Math.floor((samples.length - 60 * rate) / 2));
    const data = new Float32Array(Math.floor(Math.min(samples.length, 60 * rate) / step));
    for (let i = 0; i < data.length; i += 1) { let sum = 0; for (let k = 0; k < step; k += 1) sum += samples[from + i * step + k]; data[i] = sum / step; }
    if (data.length < speed * 5) throw new Error("Use a recording of at least 5 seconds.");
    const power = Math.sqrt(data.reduce(function (n, v) { return n + v * v; }, 0) / data.length);
    if (power < 1e-4) throw new Error("That recording is silent.");
    // How much louder each short moment is than the one before, in low and full range.
    const hop = 128, rise = [];
    let lowNow = 0, before = [0, 0];
    for (let at = 0; at + hop <= data.length; at += hop) { let full = 0, low = 0; for (let i = at; i < at + hop; i += 1) { lowNow += (data[i] - lowNow) * 0.09; full += data[i] * data[i]; low += lowNow * lowNow; } const now = [Math.log(1e-6 + full / hop), Math.log(1e-6 + low / hop)]; rise.push(at ? Math.max(0, now[0] - before[0]) + 1.5 * Math.max(0, now[1] - before[1]) : 0); before = now; }
    const flat = mean(rise), beat = rise.map(function (v) { return v - flat; });
    const tick = speed / hop;
    const alike = function (lag) { const i = Math.floor(lag), t = lag - i; let n = 0; const end = beat.length - i - 1; for (let k = 0; k < end; k += 1) n += beat[k] * (beat[k + i] * (1 - t) + beat[k + i + 1] * t); return n / end; };
    let best = 0, bpm = 100;
    for (let b = 60; b <= 180; b += 0.5) { const lag = 60 / b * tick; const score = (alike(lag) + 0.6 * alike(lag * 2) + 0.4 * alike(lag * 4)) * Math.exp(-Math.pow(Math.log2(b / 110), 2) / 1.6); if (score > best) { best = score; bpm = b; } }
    const chroma = new Array(12).fill(0);
    const size = 4096;
    for (let at = 0; at + size <= data.length; at += Math.max(size, Math.floor(data.length / 60))) for (let note = 40; note < 84; note += 1) { const w = 2 * Math.PI * 440 * Math.pow(2, (note - 69) / 12) / speed; const c = 2 * Math.cos(w); let a = 0, b = 0; for (let i = 0; i < size; i += 1) { const v = data[at + i] * (0.5 - 0.5 * Math.cos(2 * Math.PI * i / size)) + c * a - b; b = a; a = v; } chroma[note % 12] += Math.sqrt(Math.max(0, a * a + b * b - c * a * b)); }
    let key = 0, mode = "minor", top = -2;
    for (let r = 0; r < 12; r += 1) [["major", MAJOR], ["minor", MINOR]].forEach(function (row) { const s = match(chroma, chroma.map(function (_, i) { return row[1][(i - r + 12) % 12]; })); if (s > top) { top = s; key = r; mode = row[0]; } });
    const busy = rise.filter(function (v) { return v > flat * 3; }).length / (rise.length / tick);
    const energy = Math.max(0.1, Math.min(1, busy / 16));
    return { bpm: Math.round(bpm), root: key, mode: mode, key: NOTES[key] + " " + mode, sure: Math.round(Math.max(0, top) * 100), energy: Math.round(energy * 100) / 100, level: Math.round(20 * Math.log10(power)), seconds: Math.round(samples.length / rate) };
  }

  /** A new beat with the same speed, key and energy. The tune and drums are written fresh. */
  function recipeFrom(found, seed) {
    const G = root.DreamBeats.GENRES;
    const genre = Object.keys(G).map(function (name) { const g = G[name]; const speeds = [found.bpm, found.bpm * 2, found.bpm / 2]; const off = Math.min.apply(null, speeds.map(function (b, i) { return Math.max(0, g.bpm[0] - b, b - g.bpm[1]) + (i ? 6 : 0); })); return { name: name, score: off + Math.abs(g.energy - found.energy) * 20 + (g.modes.indexOf(found.mode) === -1 ? 8 : 0) }; }).sort(function (a, b) { return a.score - b.score; })[0].name;
    const range = G[genre].bpm;
    const bpm = [found.bpm, found.bpm * 2, found.bpm / 2].filter(function (b) { return b >= 55 && b <= 180; }).sort(function (a, b) { const off = function (v) { return Math.max(0, range[0] - v, v - range[1]); }; return off(a) - off(b); })[0];
    return root.DreamBeats.recipe({ seed: seed, genre: genre, bpm: bpm, root: found.root, mode: found.mode, energy: found.energy, seconds: Math.max(20, Math.min(90, found.seconds)) });
  }

  /** frames: small pictures as RGBA bytes with their times. Finds cuts, pace, light and main colours. */
  function pictures(frames) {
    if (frames.length < 3) throw new Error("That video is too short to study.");
    const shape = frames.map(function (f) { const h = new Float32Array(64); let light = 0; const sum = [0, 0, 0]; for (let i = 0; i < f.data.length; i += 4) { h[(f.data[i] >> 6) * 16 + (f.data[i + 1] >> 6) * 4 + (f.data[i + 2] >> 6)] += 1; light += (f.data[i] * 0.3 + f.data[i + 1] * 0.59 + f.data[i + 2] * 0.11) / 255; for (let k = 0; k < 3; k += 1) sum[k] += f.data[i + k]; } const n = f.data.length / 4; return { at: f.at, h: h.map(function (v) { return v / n; }), light: light / n, color: sum.map(function (v) { return v / n; }) }; });
    const change = shape.slice(1).map(function (s, i) { let d = 0; for (let k = 0; k < 64; k += 1) d += Math.abs(s.h[k] - shape[i].h[k]); return d / 2; });
    const usual = change.slice().sort(function (a, b) { return a - b; })[Math.floor(change.length / 2)];
    const cuts = [];
    change.forEach(function (d, i) { if (d > Math.max(0.3, usual * 4) && (!cuts.length || shape[i + 1].at - cuts[cuts.length - 1] > 0.4)) cuts.push(shape[i + 1].at); });
    const seconds = shape[shape.length - 1].at + (shape[1].at - shape[0].at);
    const color = [0, 1, 2].map(function (k) { return mean(shape.map(function (s) { return s.color[k]; })); });
    const light = mean(shape.map(function (s) { return s.light; }));
    const strong = Math.max.apply(null, color) - Math.min.apply(null, color);
    const look = strong < 9 ? (light < 0.4 ? "noir" : "ice") : color[0] > color[2] + 14 ? (light > 0.62 ? "pastel" : color[1] > color[2] + 25 ? "gold" : "sunset") : color[1] > color[0] + 8 && color[1] >= color[2] ? "forest" : light < 0.35 ? "neon" : "ice";
    return { seconds: Math.round(seconds * 10) / 10, scenes: cuts.length + 1, each: Math.round(seconds / (cuts.length + 1) * 10) / 10, light: Math.round(light * 100), look: look, cuts: cuts.map(function (c) { return Math.round(c * 10) / 10; }) };
  }

  /** Size, surface and solid volume of a 3D file (STL, OBJ or GLB). */
  function solid(bytes, name) {
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const low = [Infinity, Infinity, Infinity], high = [-Infinity, -Infinity, -Infinity];
    let triangles = 0, volume = 0, parts = [];
    const see = function (p) { for (let i = 0; i < 3; i += 1) { low[i] = Math.min(low[i], p[i]); high[i] = Math.max(high[i], p[i]); } };
    const face = function (a, b, c) { triangles += 1; [a, b, c].forEach(see); volume += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6; };
    if (bytes.length > 84 && view.getUint32(80, true) * 50 + 84 === bytes.length) {
      for (let i = 0, n = view.getUint32(80, true); i < n; i += 1) { const p = [0, 1, 2].map(function (k) { return [0, 1, 2].map(function (j) { return view.getFloat32(84 + i * 50 + 12 + k * 12 + j * 4, true); }); }); face(p[0], p[1], p[2]); }
    } else if (bytes.length > 20 && view.getUint32(0, true) === 0x46546c67) {
      const size = view.getUint32(12, true);
      const json = JSON.parse(new TextDecoder().decode(bytes.subarray(20, 20 + size)));
      parts = (json.nodes || []).filter(function (n) { return n.mesh !== undefined; }).map(function (n) { return n.name || (json.meshes[n.mesh] || {}).name || "part"; });
      (json.meshes || []).forEach(function (m) { (m.primitives || []).forEach(function (p) { const box = json.accessors[p.attributes.POSITION]; if (box && box.min && box.max) { see(box.min); see(box.max); } const count = p.indices !== undefined ? json.accessors[p.indices].count : box ? box.count : 0; triangles += Math.round(count / 3); }); });
      volume = NaN;
    } else {
      const text = new TextDecoder().decode(bytes);
      const points = [];
      if (/^\s*solid/.test(text) && /facet/.test(text)) { const all = Array.from(text.matchAll(/vertex\s+(\S+)\s+(\S+)\s+(\S+)/g)).map(function (m) { return [Number(m[1]), Number(m[2]), Number(m[3])]; }); for (let i = 0; i + 2 < all.length; i += 3) face(all[i], all[i + 1], all[i + 2]); }
      else text.split("\n").forEach(function (line) { const w = line.trim().split(/\s+/); if (w[0] === "v") points.push(w.slice(1, 4).map(Number)); if (w[0] === "o" || w[0] === "g") parts.push(w.slice(1).join(" ") || "part"); if (w[0] === "f") { const at = w.slice(1).map(function (v) { const n = parseInt(v, 10); return points[n < 0 ? points.length + n : n - 1]; }); for (let i = 1; i + 1 < at.length; i += 1) if (at[0] && at[i] && at[i + 1]) face(at[0], at[i], at[i + 1]); } });
    }
    if (!triangles || !low.every(Number.isFinite)) throw new Error("I couldn't find a 3D shape in " + (name || "that file") + ". Use an STL, OBJ or GLB file.");
    return { size: low.map(function (v, i) { return Math.round((high[i] - v) * 100) / 100; }), triangles: triangles, volume: Number.isFinite(volume) ? Math.round(Math.abs(volume) * 100) / 100 : null, parts: Array.from(new Set(parts)).slice(0, 60) };
  }

  function rows(text) { const out = [[]]; let word = "", quoted = false; const s = String(text).replace(/\r/g, ""); for (let i = 0; i < s.length; i += 1) { const c = s[i]; if (quoted) { if (c === "\"" && s[i + 1] === "\"") { word += "\""; i += 1; } else if (c === "\"") quoted = false; else word += c; } else if (c === "\"") quoted = true; else if (c === ",") { out[out.length - 1].push(word); word = ""; } else if (c === "\n") { out[out.length - 1].push(word); out.push([]); word = ""; } else word += c; } out[out.length - 1].push(word); return out.filter(function (r) { return r.some(function (v) { return v.trim(); }); }); }

  /** Sales records into the numbers behind a business: usual price, cost and customers a week. */
  function sales(text) {
    const all = rows(text);
    if (all.length < 2) throw new Error("Use a CSV file with a heading row and at least one sale.");
    const head = all[0].map(function (h) { return h.toLowerCase().trim(); });
    const find = function (test) { return head.findIndex(function (h) { return test.test(h); }); };
    const price = find(/price|amount|total|revenue|paid|sale/), cost = find(/cost|expense|spent/), date = find(/date|day|time/), qty = find(/qty|quantity|units|count/);
    if (price === -1) throw new Error("I need a column called price, amount or total.");
    const number = function (v) { return Number(String(v || "").replace(/[$,\s]/g, "")); };
    const body = all.slice(1).filter(function (r) { return Number.isFinite(number(r[price])) && String(r[price]).trim(); });
    if (!body.length) throw new Error("I couldn't read any prices in that file.");
    const days = date === -1 ? [] : body.map(function (r) { return Date.parse(r[date]); }).filter(Number.isFinite);
    const weeks = days.length > 1 ? Math.max(1, (Math.max.apply(null, days) - Math.min.apply(null, days) + 864e5) / 6048e5) : null;
    const sold = qty === -1 ? body.length : body.reduce(function (n, r) { return n + (number(r[qty]) || 1); }, 0);
    return { sales: body.length, price: Math.round(mean(body.map(function (r) { return number(r[price]); })) * 100) / 100, cost: cost === -1 ? null : Math.round(mean(body.map(function (r) { return number(r[cost]) || 0; })) * 100) / 100, week: weeks ? Math.max(1, Math.round(sold / weeks)) : null };
  }

  /** What kind of game do these files look like? Uses names only. */
  function gameWords(report) {
    const text = [report.name, report.title, report.label].concat(report.scenes || [], (report.files || []).map(function (f) { return f.name; }), report.functions || [], report.classes || []).join(" ").toLowerCase().replace(/[_\-./\\]/g, " ").slice(0, 200000);
    const score = [["racing", /\b(track|lap|car|race|kart|wheel|drift|checkpoint)s?\b/g], ["shooter", /\b(gun|bullet|weapon|ammo|shoot|enemy|enemies|turret)s?\b/g], ["platform jumping", /\b(jump|platform|ledge|tilemap|parallax|double jump)s?\b/g], ["survival", /\b(hunger|wave|spawn|spawner|horde|survive)s?\b/g], ["collecting", /\b(coin|gem|pickup|collect|key|chest|item)s?\b/g], ["quiz", /\b(question|answer|quiz|trivia)s?\b/g]].map(function (row) { return [row[0], (text.match(row[1]) || []).length]; }).sort(function (a, b) { return b[1] - a[1]; });
    return score[0][1] ? { words: "a " + score[0][0] + " game", seen: score.filter(function (s) { return s[1]; }) } : null;
  }

  root.DreamLearn = { sound: sound, recipeFrom: recipeFrom, pictures: pictures, solid: solid, sales: sales, gameWords: gameWords, rows: rows };
})(typeof globalThis !== "undefined" ? globalThis : this);
