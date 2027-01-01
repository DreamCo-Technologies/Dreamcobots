// Turns what you made into files other people and other programs can open.
(function (root) {
  const SCRIPTS = ["world-sims.js", "world-engine.js", "world-view.js", "world-play.js"];
  const safe = function (value) { return JSON.stringify(value).replace(/</g, "\\u003c").replace(/\u2028|\u2029/g, " "); };
  const text = function (value) { return String(value).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;" }[c]; }); };
  const wrap = function (code) { return "<script>\n" + code.replace(/<\/script/gi, "<\\/script").replace(/<!--/g, "<\\!--") + "\n</script>"; };
  const get = async function (name) { const r = await fetch(name); if (!r.ok) throw new Error("A piece of the engine could not be loaded. Check your connection."); return r.text(); };

  function shell(title, body) { return "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>" + text(title) + "</title><style>:root{color-scheme:dark}body{margin:0;background:#0b1020;color:#eef3fb;font:16px/1.5 system-ui,sans-serif}main{max-width:1100px;margin:auto;padding:16px}h1{font-size:1.5rem;margin:0 0 12px}img{max-width:100%;border-radius:12px}</style></head><body><main>" + body + "</main></body></html>\n"; }

  // Makes the song inside the game file, away from the page so play never stops.
  const SOUND = "function song(){return new Promise(function(done,fail){var code=document.getElementById('beat-code').textContent+';self.onmessage=function(e){var b=self.DreamBeats.render(e.data);self.postMessage({rate:b.rate,left:b.left,right:b.right,song:{seconds:b.song.seconds}},[b.left.buffer,b.right.buffer])}';var w=new Worker(URL.createObjectURL(new Blob([code],{type:'text/javascript'})));w.onmessage=function(e){done(e.data);w.terminate()};w.onerror=function(){fail(new Error('no music'))};w.postMessage(JSON.parse(document.getElementById('dreamco-song').textContent))})}";

  /** One file that plays anywhere, with no internet and no account. */
  async function game(spec, recipe, face) {
    const code = await Promise.all(SCRIPTS.map(get));
    const beat = recipe ? await get("beat-engine.js") : "";
    return shell(spec.title, "<h1>" + text(spec.title) + "</h1><div id=\"game\"></div><p>Made with DreamCo" + (spec.by ? " by " + text(spec.by) : "") + ".</p>") .replace("</body>", function () {
      return "<script type=\"application/json\" id=\"dreamco-world\">" + safe(spec) + "</script>" + (recipe ? "<script type=\"application/json\" id=\"dreamco-song\">" + safe(recipe) + "</script><script type=\"text/plain\" id=\"beat-code\">" + beat.replace(/<\/script/gi, "<\\/script").replace(/<!--/g, "<\\!--") + "</script>" : "") + (face ? "<img id=\"face\" alt=\"\" hidden src=\"" + face + "\">" : "") + code.map(wrap).join("\n") + wrap((recipe ? SOUND + "\n" : "") + "DreamPlay.attach(document.getElementById('game'),JSON.parse(document.getElementById('dreamco-world').textContent),{" + (recipe ? "sound:song," : "") + (face ? "face:document.getElementById('face')" : "") + "});") + "</body>";
    });
  }

  /** The same game as a project the app builder can open and a coding model can change. */
  async function project(spec) {
    const code = await Promise.all(SCRIPTS.map(get));
    const files = { "index.html": shell(spec.title, "<h1>" + text(spec.title) + "</h1><div id=\"game\"></div>").replace("</body>", SCRIPTS.concat("world.js", "app.js").map(function (n) { return "<script src=\"" + n + "\"></script>"; }).join("\n") + "</body>"), "world.js": "// Change these settings to change the game.\nwindow.WORLD = " + JSON.stringify(spec, null, 2) + ";\n", "app.js": "DreamPlay.attach(document.getElementById('game'), window.WORLD);\n" };
    SCRIPTS.forEach(function (n, i) { files[n] = code[i]; });
    return files;
  }

  async function lesson(made) {
    const code = await Promise.all(SCRIPTS.concat("maker-lesson.js").map(get));
    return shell(made.title, "<div id=\"lesson\"></div>").replace("</body>", function () { return "<script type=\"application/json\" id=\"dreamco-lesson\">" + safe(made) + "</script>" + code.map(wrap).join("\n") + wrap("DreamLesson.attach(document.getElementById('lesson'),JSON.parse(document.getElementById('dreamco-lesson').textContent));") + "</body>"; });
  }

  /** Read a game back out of any DreamCo file: this is how our own games are reverse engineered. */
  function readBack(content) {
    const found = String(content).match(/<script type="application\/json" id="dreamco-(world|lesson)">([\s\S]*?)<\/script>/);
    const raw = JSON.parse(found ? found[2] : content);
    if (raw && raw.schema === "dreamco.world.v1") return { type: "world", value: root.DreamWorld.clean(raw) };
    if (raw && raw.schema === "dreamco.invention.v1") return { type: "invention", value: root.DreamInvent.clean(raw) };
    if (raw && raw.schema === "dreamco.lesson.v1") return { type: "lesson", value: raw };
    throw new Error("not a DreamCo file");
  }

  function turned(v, yaw, tilt) { let c = Math.cos(tilt), s = Math.sin(tilt); const a = [v[0], v[1] * c - v[2] * s, v[1] * s + v[2] * c]; c = Math.cos(yaw); s = Math.sin(yaw); return [a[0] * c + a[2] * s, a[1], -a[0] * s + a[2] * c]; }
  function triangles(item) { const m = root.DreamView.mesh(item.s); const out = new Float32Array(m.length); for (let i = 0; i < m.length; i += 6) { const p = turned([m[i] * item.size[0], m[i + 1] * item.size[1], m[i + 2] * item.size[2]], item.yaw || 0, item.tilt || 0); let n = turned([m[i + 3] / item.size[0], m[i + 4] / item.size[1], m[i + 5] / item.size[2]], item.yaw || 0, item.tilt || 0); const k = Math.hypot(n[0], n[1], n[2]) || 1; for (let a = 0; a < 3; a += 1) { out[i + a] = p[a] + item.at[a]; out[i + 3 + a] = n[a] / k; } } return out; }

  /** A 3D scene that opens in Blender, Unity, Unreal, Godot and most 3D viewers. */
  function glb(list, names) {
    const solid = list.filter(function (i) { return i.size.every(function (v) { return v > 0; }); });
    const colors = [], chunks = [], json = { asset: { version: "2.0", generator: "DreamCo" }, scene: 0, scenes: [{ nodes: [] }], nodes: [], meshes: [], materials: [], accessors: [], bufferViews: [], buffers: [] };
    let at = 0;
    solid.forEach(function (item, i) {
      const data = triangles(item);
      const key = item.c + (item.a || 1);
      let m = colors.indexOf(key);
      if (m === -1) { m = colors.push(key) - 1; json.materials.push({ pbrMetallicRoughness: { baseColorFactor: root.DreamView.rgb(item.c).concat(item.a === undefined ? 1 : item.a), metallicFactor: 0.05, roughnessFactor: 0.7 }, alphaMode: item.a !== undefined && item.a < 1 ? "BLEND" : "OPAQUE" }); }
      const low = [Infinity, Infinity, Infinity], high = [-Infinity, -Infinity, -Infinity];
      for (let k = 0; k < data.length; k += 6) for (let a = 0; a < 3; a += 1) { low[a] = Math.min(low[a], data[k + a]); high[a] = Math.max(high[a], data[k + a]); }
      json.bufferViews.push({ buffer: 0, byteOffset: at, byteLength: data.byteLength, byteStride: 24, target: 34962 });
      json.accessors.push({ bufferView: i, byteOffset: 0, componentType: 5126, count: data.length / 6, type: "VEC3", min: low, max: high }, { bufferView: i, byteOffset: 12, componentType: 5126, count: data.length / 6, type: "VEC3" });
      json.meshes.push({ primitives: [{ attributes: { POSITION: i * 2, NORMAL: i * 2 + 1 }, material: m }] });
      json.nodes.push({ mesh: i, name: names && names[i] || "part " + (i + 1) });
      json.scenes[0].nodes.push(i);
      chunks.push(new Uint8Array(data.buffer)); at += data.byteLength;
    });
    json.buffers.push({ byteLength: at });
    let head = new TextEncoder().encode(JSON.stringify(json));
    const pad = (4 - head.length % 4) % 4;
    const whole = new Uint8Array(12 + 8 + head.length + pad + 8 + at), view = new DataView(whole.buffer);
    [[0, 0x46546c67], [4, 2], [8, whole.length], [12, head.length + pad], [16, 0x4e4f534a]].forEach(function (r) { view.setUint32(r[0], r[1], true); });
    whole.set(head, 20); whole.fill(32, 20 + head.length, 20 + head.length + pad);
    let spot = 20 + head.length + pad;
    view.setUint32(spot, at, true); view.setUint32(spot + 4, 0x004e4942, true); spot += 8;
    chunks.forEach(function (c) { whole.set(c, spot); spot += c.length; });
    return whole;
  }

  /** One part as a file for a 3D printer, in millimetres and standing on the plate. */
  function stl(part) {
    const kind = { wheel: "tube", rotor: "box" }[part.shape] || part.shape;
    const size = part.shape === "wheel" ? [part.size[0], part.size[2], part.size[1]] : part.size;
    const data = triangles({ s: kind, at: [0, size[1] * 5, 0], size: size.map(function (v) { return Math.max(0.1, v) * 10; }) });
    const count = data.length / 18, out = new Uint8Array(84 + count * 50), view = new DataView(out.buffer);
    view.setUint32(80, count, true);
    for (let i = 0; i < count; i += 1) { const p = [0, 1, 2].map(function (k) { const j = i * 18 + k * 6; return [data[j], -data[j + 2], data[j + 1]]; }); const u = [0, 1, 2].map(function (a) { return p[1][a] - p[0][a]; }), v = [0, 1, 2].map(function (a) { return p[2][a] - p[0][a]; }); const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]; const k = Math.hypot(n[0], n[1], n[2]) || 1; const at = 84 + i * 50; n.forEach(function (c, a) { view.setFloat32(at + a * 4, c / k, true); }); p.forEach(function (q, b) { q.forEach(function (c, a) { view.setFloat32(at + 12 + b * 12 + a * 4, c, true); }); }); }
    return out;
  }

  root.DreamShare = { game: game, project: project, lesson: lesson, readBack: readBack, glb: glb, stl: stl, triangles: triangles, text: text };
})(typeof globalThis !== "undefined" ? globalThis : this);
