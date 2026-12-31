// A deeper look inside programs and games: desktop web apps, packed JavaScript, source maps, .NET, WebAssembly,
// and the files game engines ship. DreamCo's own code. It only reads bytes. It never runs the file or breaks a lock.
(function (root) {
  const utf8 = new TextDecoder(), latin = new TextDecoder("latin1");
  const unique = function (list) { return Array.from(new Set(list)); };
  const starts = function (b, text) { return latin.decode(b.subarray(0, text.length)) === text; };
  const all = function (text, pattern, most) { const out = []; for (const m of text.matchAll(pattern)) { out.push(m[1] || m[2] || m[0]); if (out.length >= (most || 3000)) break; } return unique(out); };
  const show = function (list, most) { const n = most || 8; return list.slice(0, n).join(", ") + (list.length > n ? " and " + (list.length - n) + " more" : ""); };
  const viewOf = function (b) { return new DataView(b.buffer, b.byteOffset, b.byteLength); };

  // ---- Desktop apps made with web code (Electron) ----------------------------------
  function asar(b) {
    const v = viewOf(b);
    if (b.length < 20 || v.getUint32(0, true) !== 4) return null;
    const head = v.getUint32(4, true), size = v.getUint32(12, true);
    if (size > head || 16 + size > b.length || b[16] !== 0x7b) return null;
    const tree = JSON.parse(utf8.decode(b.subarray(16, 16 + size)));
    const base = 8 + head, files = [];
    const walk = function (node, path, deep) { if (deep > 40 || files.length > 20000) return; Object.keys(node.files || {}).forEach(function (name) { const n = node.files[name]; const p = path + name; if (n.files) walk(n, p + "/", deep + 1); else files.push({ name: p, bytes: Number(n.size) || 0, at: n.offset === undefined ? null : base + Number(n.offset) }); }); };
    walk(tree, "", 0);
    const read = function (f) { return f.at === null || f.at + f.bytes > b.length ? "" : utf8.decode(b.subarray(f.at, f.at + f.bytes)); };
    let pack = {};
    const about = files.find(function (f) { return f.name === "package.json"; });
    try { if (about) pack = JSON.parse(read(about)); } catch (error) { pack = {}; }
    const own = files.filter(function (f) { return /\.(c|m)?js$/.test(f.name) && !/(^|\/)node_modules\//.test(f.name) && f.bytes < 4e6; }).slice(0, 400);
    const code = own.map(read).join("\n");
    const bridge = messages(code);
    return Object.assign({ format: "asar", label: "Desktop app made with web code (Electron)", files: files, title: pack.productName || pack.name || null }, bridge, { facts: [
      "It is an Electron desktop app" + (pack.version ? ", version " + pack.version : "") + ". It starts at " + (pack.main || "index.js") + ".", own.length + " of its " + files.length + " files are its own code.",
      Object.keys(pack.dependencies || {}).length ? "It uses " + show(Object.keys(pack.dependencies)) + "." : "", bridge.facts].flat().filter(Boolean) });
  }

  /** How the parts of a desktop app talk to each other. */
  function messages(code) {
    const answers = all(code, /ipcMain\.(?:handle|on)(?:Once)?\(\s*["'`]([^"'`]+)/g), asks = all(code, /ipcRenderer\.(?:invoke|send(?:Sync)?)\(\s*["'`]([^"'`]+)/g), shown = all(code, /contextBridge\.exposeInMainWorld\(\s*["'`]([^"'`]+)/g);
    const facts = [];
    if (answers.length) facts.push("The app's back end answers these messages: " + show(answers) + ".");
    if (asks.length) facts.push("Its windows send these messages: " + show(asks) + ".");
    const lost = asks.filter(function (a) { return answers.indexOf(a) === -1; });
    if (answers.length && lost.length) facts.push("No answer was found for: " + show(lost) + ".");
    if (shown.length) facts.push("It gives its pages these tools: " + show(shown) + ".");
    if (/nodeIntegration\s*:\s*(?:true|!0)/.test(code)) facts.push("Safety: a page can reach the computer directly (nodeIntegration is on).");
    if (/contextIsolation\s*:\s*(?:false|!1)/.test(code)) facts.push("Safety: page code is not kept apart (contextIsolation is off).");
    return { messages: { answers: answers, asks: asks, tools: shown }, facts: facts };
  }

  // ---- Packed JavaScript --------------------------------------------------------------
  function script(text) {
    const facts = [], out = { facts: facts };
    const packer = /__webpack_require__|webpackChunk|webpackJsonp/.test(text) ? "webpack" : /__esm\(|__commonJS\(|__toESM/.test(text) ? "esbuild" : /parcelRequire/.test(text) ? "Parcel" : /System\.register\(/.test(text) ? "SystemJS" : /\(function\s*\w*\(\w,\w,\w\)\{function \w\(\w,\w\)/.test(text) ? "Browserify" : /import\.meta\.env|__vite/.test(text) ? "Vite" : null;
    const modules = unique(all(text, /["'](\.{0,2}\/[\w@./-]+\.(?:jsx?|tsx?|vue|svelte|mjs|cjs))["']\s*[:(]/g).concat(all(text, /^\/\/ ((?:[\w@.-]+\/)+[\w@.-]+\.(?:jsx?|tsx?|mjs|cjs|vue|svelte))\s*$/gm)));
    if (packer) facts.push("The code was packed with " + packer + ".");
    if (modules.length) { facts.push("It was built from " + modules.length + " modules: " + show(modules) + "."); out.modules = modules; }
    const inline = text.match(/sourceMappingURL=data:application\/json[^,]*;base64,([A-Za-z0-9+/=]+)/);
    if (inline) { try { const map = sourceMap(JSON.parse(utf8.decode(Uint8Array.from(atob(inline[1]), function (c) { return c.charCodeAt(0); })))); facts.push.apply(facts, map.facts); out.sources = map.sources; } catch (error) { facts.push("It has a source map that is damaged."); } }
    else { const link = text.match(/sourceMappingURL=([^\s*]+)/); if (link) facts.push("Its original file names are listed in " + link[1].slice(0, 80) + ". Open that file to see them."); }
    const talk = messages(text);
    if (talk.facts.length) { facts.push.apply(facts, talk.facts); out.messages = talk.messages; }
    const game = webGame(text);
    facts.push.apply(facts, game);
    const frames = [["React", /react(?:-dom)?(?:\.production|\.development|@)|__REACT_DEVTOOLS|createElement\("|jsxRuntime/], ["Vue", /__VUE__|vue@|createVNode/], ["Angular", /ng-version|\u0275\u0275define/], ["Svelte", /svelte-\w{5,}|SvelteComponent/], ["jQuery", /jQuery v\d/]].filter(function (r) { return r[1].test(text); }).map(function (r) { return r[0]; });
    if (frames.length) facts.push("It uses " + frames.join(", ") + ".");
    return facts.length ? out : null;
  }

  function sourceMap(map) {
    if (!map || map.version !== 3 || !(Array.isArray(map.sources) || Array.isArray(map.sections))) return null;
    const sources = map.sources || map.sections.flatMap(function (s) { return s.map && s.map.sources || []; });
    const names = sources.map(function (s) { return String(s).replace(/^webpack:\/\/[^/]*\//, "").replace(/^(\.\.?\/)+/, ""); });
    const own = names.filter(function (n) { return !/node_modules|webpack\/|^\(webpack\)/.test(n); });
    const kept = (map.sourcesContent || []).filter(Boolean).length;
    return { format: "source-map", label: "Source map", sources: names, facts: ["The source map lists " + names.length + " original files. " + own.length + " are the app's own: " + show(own) + ".", kept ? "It also holds the original text of " + kept + " files." : "It does not hold the original text."] };
  }

  // ---- .NET programs ----------------------------------------------------------------------
  // The shape of each metadata table. s = text, g = id, b = data, 2 and 4 = bytes, tNN = a table, cNAME = one of several tables.
  const NET = { 0: "2sggg", 1: "cScope,ss", 2: "4sscType,t4,t6", 3: "t4", 4: "2sb", 5: "t6", 6: "422sbt8", 7: "t8", 8: "22s", 9: "t2,cType,", 10: "cParent,sb", 11: "2cConst,b", 12: "cAttr,cMake,b", 13: "cMarshal,b", 14: "2cSec,b", 15: "24t2", 16: "4t4", 17: "b", 18: "t2,t20", 19: "t20", 20: "2scType,", 21: "t2,t23", 22: "t23", 23: "2sb", 24: "2t6,cSem,", 25: "t2,cMethod,cMethod,", 26: "s", 27: "b", 28: "2cForward,st26", 29: "4t4", 30: "44", 31: "4", 32: "422224bss", 33: "4", 34: "444", 35: "22224bssb" };
  const PICK = { Type: [2, [2, 1, 27]], Const: [2, [4, 8, 23]], Attr: [5, [6, 4, 1, 2, 8, 9, 10, 0, 14, 23, 20, 17, 26, 27, 32, 35, 38, 39, 40, 42, 44, 43]], Marshal: [1, [4, 8]], Sec: [2, [2, 6, 32]], Parent: [3, [2, 1, 26, 6, 27]], Sem: [1, [20, 23]], Method: [1, [6, 10]], Forward: [1, [4, 6]], Make: [3, [6, 10]], Scope: [2, [0, 26, 35, 1]] };
  function dotnet(b) {
    if (!starts(b, "MZ")) return null;
    const v = viewOf(b), pe = v.getUint32(0x3c, true);
    if (pe + 264 > b.length || v.getUint32(pe, true) !== 0x4550) return null;
    const count = v.getUint16(pe + 6, true), extra = v.getUint16(pe + 20, true), opt = pe + 24, dirs = opt + (v.getUint16(opt, true) === 0x20b ? 112 : 96);
    const place = function (rva) { for (let i = 0; i < count; i += 1) { const s = opt + extra + i * 40; const at = v.getUint32(s + 12, true), size = Math.max(v.getUint32(s + 8, true), v.getUint32(s + 16, true)); if (rva >= at && rva < at + size) return rva - at + v.getUint32(s + 20, true); } throw new RangeError("outside the file"); };
    if (v.getUint32(dirs - 4, true) < 15 || !v.getUint32(dirs + 14 * 8, true)) return null;
    const cli = place(v.getUint32(dirs + 14 * 8, true)), meta = place(v.getUint32(cli + 8, true));
    if (v.getUint32(meta, true) !== 0x424a5342) return null;
    const long = v.getUint32(meta + 12, true);
    const text = function (at) { let e = at; while (e < b.length && b[e]) e += 1; return utf8.decode(b.subarray(at, e)); };
    const version = text(meta + 16);
    let at = meta + 16 + long + 2;
    const streams = {};
    for (let i = v.getUint16(at, true), p = at + 2; i > 0; i -= 1) { const name = text(p + 8); streams[name] = meta + v.getUint32(p, true); p += 8 + Math.ceil((name.length + 1) / 4) * 4; }
    const t = streams["#~"] || streams["#-"], strings = streams["#Strings"];
    if (!t || !strings) return null;
    const heap = b[t + 6], low = v.getUint32(t + 8, true), high = v.getUint32(t + 12, true), rows = new Array(64).fill(0);
    at = t + 24;
    for (let i = 0; i < 64; i += 1) if ((i < 32 ? low >>> i : high >>> (i - 32)) & 1) { rows[i] = v.getUint32(at, true); at += 4; }
    const wide = { s: heap & 1 ? 4 : 2, g: heap & 2 ? 4 : 2, b: heap & 4 ? 4 : 2 };
    const columns = function (shape) { return Array.from(shape.matchAll(/c([A-Z]\w*),|t(\d+),?|([sgb24])/g)).map(function (m) { if (m[1]) { const p = PICK[m[1]]; return { kind: "c", size: p[1].some(function (n) { return rows[n] >= 1 << (16 - p[0]); }) ? 4 : 2 }; } if (m[2]) return { kind: "t", size: rows[Number(m[2])] >= 65536 ? 4 : 2 }; return { kind: m[3], size: wide[m[3]] || Number(m[3]) }; }); };
    const read = function (p, size) { return size === 4 ? v.getUint32(p, true) : v.getUint16(p, true); };
    const names = { types: [], methods: [], uses: [] };
    for (let table = 0; table <= 35; table += 1) {
      if (!rows[table]) continue;
      const cols = columns(NET[table]);
      const size = cols.reduce(function (n, c) { return n + c.size; }, 0);
      if ([2, 6, 35].indexOf(table) !== -1) for (let i = 0; i < Math.min(rows[table], 50000); i += 1) {
        let p = at + i * size; const found = [];
        cols.forEach(function (c) { if (c.kind === "s") found.push(text(strings + read(p, c.size))); p += c.size; });
        if (table === 2) names.types.push((found[1] ? found[1] + "." : "") + found[0]); if (table === 6) names.methods.push(found[0]); if (table === 35) names.uses.push(found[0]);
      }
      at += rows[table] * size;
    }
    const types = names.types.filter(function (n) { return !/[<>]|^Microsoft\.CodeAnalysis|^System\.Runtime\.CompilerServices/.test(n); });
    const unity = names.uses.some(function (n) { return /^UnityEngine/.test(n); });
    return { label: unity ? "Unity game code (.NET)" : ".NET program", classes: types, methods: unique(names.methods), imports: names.uses, facts: ["It is a .NET program" + (unity ? " made for the Unity game engine" : "") + ", built for " + version + ".", "It has " + types.length + " types and " + names.methods.length + " methods. Types: " + show(types, 12) + ".", "It uses " + show(names.uses, 12) + "."] };
  }

  // ---- WebAssembly ----------------------------------------------------------------------------
  function wasm(b) {
    if (!starts(b, "\0asm")) return null;
    let at = 8;
    const number = function () { let n = 0, s = 0, x; do { x = b[at]; at += 1; if (x === undefined || s > 35) throw new RangeError("broken number"); n += (x & 127) * Math.pow(2, s); s += 7; } while (x & 128); return n; };
    const word = function () { const n = number(); at += n; return utf8.decode(b.subarray(at - n, at)); };
    const sizes = [], names = {}; let brought = 0;
    while (at < b.length) {
      const id = b[at]; at += 1; const size = number(), end = at + size;
      if (id === 2) { for (let n = number(); n > 0; n -= 1) { word(); word(); const kind = b[at]; at += 1; if (kind === 0) { number(); brought += 1; } else if (kind === 1) { at += 1; const f = number(); number(); if (f & 1) number(); } else if (kind === 2) { const f = number(); number(); if (f & 1) number(); } else at += 2; } }
      if (id === 10) for (let n = number(); n > 0; n -= 1) { const s = number(); sizes.push(s); at += s; }
      if (id === 0) { const kind = word(); if (kind === "name") while (at < end) { const sub = b[at]; at += 1; const stop = number() + at; if (sub === 1) for (let n = number(); n > 0; n -= 1) { const i = number(); names[i] = word(); } at = stop; } }
      at = end;
    }
    if (!sizes.length) return null;
    const big = sizes.map(function (s, i) { return { size: s, name: names[i + brought] || "function " + (i + brought) }; }).sort(function (x, y) { return y.size - x.size; });
    const known = Object.keys(names).map(function (k) { return names[k]; });
    return { functions: known, facts: ["It has " + sizes.length + " functions of its own" + (known.length ? ", and " + known.length + " still have names" : ", and their names were removed") + ".", "The largest are " + big.slice(0, 5).map(function (f) { return f.name + " (" + f.size + " bytes)"; }).join(", ") + "."] };
  }

  // ---- Games --------------------------------------------------------------------------------------
  function webGame(text) {
    const engines = [["Phaser", /Phaser\.(?:Game|Scene|AUTO)|phaser(?:\.min)?\.js/], ["three.js", /THREE\.(?:Scene|WebGLRenderer)|WebGLRenderer\(|three(?:\.min|\.module)?\.js/], ["PixiJS", /PIXI\.|pixi(?:\.min)?\.js/], ["Babylon.js", /BABYLON\./], ["Unity (web)", /createUnityInstance|UnityLoader/], ["Godot (web)", /GODOT_CONFIG|godot\.wasm/], ["Construct", /c3runtime|C3\.Plugins/], ["GameMaker (web)", /GameMaker_Init|yyg/i], ["PlayCanvas", /pc\.Application|playcanvas/], ["Matter.js physics", /Matter\.(?:Engine|Bodies)/], ["Cannon or Rapier physics", /CANNON\.|RAPIER\./], ["DreamCo", /dreamco-world|DreamWorld/]].filter(function (r) { return r[1].test(text); }).map(function (r) { return r[0]; });
    const loop = /requestAnimationFrame/.test(text) && /getContext\(|<canvas/i.test(text);
    if (!engines.length && !loop) return [];
    const facts = [engines.length ? "It is made with " + engines.join(" and ") + "." : "It draws its own picture many times a second, the way a game does."];
    const keys = all(text, /["'](Arrow(?:Up|Down|Left|Right)|Key[A-Z]|Space|Enter|Escape|Shift(?:Left|Right)?)["']/g);
    if (keys.length) facts.push("Controls it listens for: " + show(keys, 14) + ".");
    if (/pointerdown|touchstart|mousedown/.test(text)) facts.push("It works with touch or a mouse.");
    const words = all(text.toLowerCase(), /\b(score|lives|health|level|enemy|enemies|player|coins?|jump|speed|gravity|timer|boss|weapon|ammo|inventory|quest|checkpoint|lap|combo|powerup|highscore)\b/g);
    if (words.length) facts.push("Ideas named in its code: " + show(words, 14) + ".");
    const scenes = all(text, /class\s+(\w+)\s+extends\s+(?:Phaser\.)?Scene|scene\.start\(\s*["'`]([^"'`]+)/g);
    if (scenes.length) facts.push("Screens: " + show(scenes) + ".");
    const settings = all(text, /\b((?:gravity|speed|jump\w*|lives|max\w*Health|spawn\w*|fire\w*Rate|damage)\s*[:=]\s*-?\d+(?:\.\d+)?)/gi, 40);
    if (settings.length) facts.push("Numbers that shape how it feels: " + show(settings, 10) + ".");
    return facts;
  }

  function godot(b) {
    let at = starts(b, "GDPC") ? 0 : -1;
    const v = viewOf(b);
    if (at < 0 && b.length > 24 && latin.decode(b.subarray(b.length - 4)) === "GDPC") at = b.length - 12 - Number(v.getBigUint64(b.length - 12, true));
    if (at < 0 || v.getUint32(at, true) !== 0x43504447) return null;
    const kind = v.getUint32(at + 4, true), version = [8, 12, 16].map(function (k) { return v.getUint32(at + k, true); }).join(".");
    const locked = kind >= 2 && (v.getUint32(at + 20, true) & 1);
    const files = [];
    if (!locked) {
      let p = at + (kind >= 2 ? 32 : 20) + 64;
      if (kind >= 3) p = at + Number(v.getBigUint64(at + 32, true));
      const n = v.getUint32(p, true); p += 4;
      for (let i = 0; i < Math.min(n, 50000); i += 1) { const size = v.getUint32(p, true); if (size > 4096) throw new RangeError("broken name"); const name = utf8.decode(b.subarray(p + 4, p + 4 + size)).replace(/\0+$/, ""); p += 4 + size; files.push({ name: name.replace(/^res:\/\//, ""), bytes: Number(v.getBigUint64(p + 8, true)) }); p += 32 + (kind >= 2 ? 4 : 0); }
    }
    const scenes = files.filter(function (f) { return /\.(tscn|scn)(\.remap)?$/.test(f.name); }).map(function (f) { return f.name; }), code = files.filter(function (f) { return /\.(gd|gdc|cs)(\.remap)?$/.test(f.name); }).map(function (f) { return f.name; });
    return { format: "godot", label: "Godot game", files: files, scenes: scenes, facts: ["It is a Godot " + version + " game.", locked ? "Its file list is locked, so I left it closed." : "It holds " + files.length + " files, with " + scenes.length + " scenes and " + code.length + " scripts.", scenes.length ? "Scenes: " + show(scenes) + "." : "", code.length ? "Scripts: " + show(code) + "." : ""].filter(Boolean) };
  }

  function gameMaker(b) {
    if (!starts(b, "FORM") || b.length < 32 || !/^[A-Z0-9]{4}$/.test(latin.decode(b.subarray(8, 12)))) return null;
    const v = viewOf(b), parts = {};
    for (let at = 8; at + 8 <= b.length;) { const name = latin.decode(b.subarray(at, at + 4)), size = v.getUint32(at + 4, true); if (!/^[A-Z0-9]{4}$/.test(name)) break; parts[name] = at + 8; at += 8 + size; }
    if (!parts.GEN8) return null;
    const names = function (part) { if (!parts[part]) return []; const out = []; for (let i = 0, n = Math.min(5000, v.getUint32(parts[part], true)); i < n; i += 1) { const p = v.getUint32(parts[part] + 4 + i * 4, true), s = v.getUint32(p, true); if (s < 4 || s > b.length) continue; const long = v.getUint32(s - 4, true); if (long < 200) out.push(utf8.decode(b.subarray(s, s + long))); } return out; };
    const things = names("OBJT"), rooms = names("ROOM"), sprites = names("SPRT"), sounds = names("SOND");
    return { format: "gamemaker", label: "GameMaker game", scenes: rooms, classes: things, facts: ["It is a GameMaker game with " + rooms.length + " rooms, " + things.length + " objects, " + sprites.length + " pictures and " + sounds.length + " sounds.", rooms.length ? "Rooms: " + show(rooms) + "." : "", things.length ? "Objects: " + show(things, 14) + "." : ""].filter(Boolean) };
  }

  function others(b, name) {
    const v = viewOf(b);
    const zero = function (at) { let e = at; while (e < b.length && e < at + 64 && b[e]) e += 1; return [latin.decode(b.subarray(at, e)), e + 1]; };
    if (starts(b, "UnityFS")) { const a = zero(12), c = zero(a[1]); return { format: "unity", label: "Unity asset bundle", facts: ["It is a Unity asset bundle, made with Unity " + c[0] + "."] }; }
    for (const back of [44, 45, 172, 204, 221, 226]) if (b.length > back && v.getUint32(b.length - back, true) === 0x5a6f12e1) return { format: "unreal", label: "Unreal Engine game data", facts: ["It is an Unreal Engine pak file, format " + v.getUint32(b.length - back + 4, true) + ".", b[b.length - back - 1] === 1 && back > 45 ? "Its file list is locked, so I left it closed." : "This reader names the engine but does not list the files inside yet."] };
    if (starts(b, "NES\x1a")) return { format: "nes", label: "NES cartridge file", facts: ["It is a NES cartridge: " + b[4] * 16 + " KB of code and " + b[5] * 8 + " KB of pictures, board type " + ((b[6] >> 4) | (b[7] & 0xf0)) + "."] };
    if (b.length > 0x150 && b[0x104] === 0xce && b[0x105] === 0xed && b[0x106] === 0x66) return { format: "gameboy", label: "Game Boy cartridge file", facts: ["It is a Game Boy cartridge called " + (latin.decode(b.subarray(0x134, 0x143)).replace(/[^\x20-\x7e]/g, "").trim() || "(no name)") + ", with " + (32 << b[0x148]) + " KB of code."] };
    if (/\.map$/i.test(name) || (b[0] === 0x7b && b.length < 60e6)) { try { return sourceMap(JSON.parse(utf8.decode(b))); } catch (error) { return null; } }
    return null;
  }

  /** What engine or toolkit a folder came from, told by the names of its files. */
  function kindOf(files) {
    const names = files.map(function (f) { return f.name; }), has = function (p) { return names.some(function (n) { return p.test(n); }); };
    return [["Unity", /(?:globalgamemanagers|UnityPlayer|Assembly-CSharp\.dll|libunity\.so)|(?:\.unity$)/], ["Unity with IL2CPP (its C# was turned into native code)", /libil2cpp\.so|GameAssembly\.dll|global-metadata\.dat/], ["Unreal Engine", /\.(pak|uasset|umap|uproject)$|libUE4\.so|libUnreal\.so/], ["Godot", /\.pck$|project\.godot$|libgodot_android\.so/], ["GameMaker", /data\.win$|game\.(unx|droid|ios)$|\.yyp$/], ["RPG Maker", /(www\/)?data\/Map\d+\.json$|\.rgss3a$/], ["Ren'Py", /\.rp(a|yc?)$/], ["L\u00d6VE", /(^|\/)main\.lua$/], ["Roblox", /\.rbxlx?$/], ["Minecraft mod", /(?:fabric\.mod\.json|META-INF\/mods\.toml)|(?:plugin\.yml$)/], ["Electron", /app\.asar$/], ["Flutter", /libflutter\.so|flutter_assets\//], ["React Native", /index\.android\.bundle|main\.jsbundle|libreactnative/], ["Cordova or Capacitor", /assets\/(www|public)\/index\.html/]].filter(function (r) { return has(r[1]); }).map(function (r) { return r[0]; });
  }

  /** The deeper report for one file, or null when there is nothing more to say. */
  async function look(input, name) {
    const b = input instanceof Uint8Array ? input : new Uint8Array(input);
    const tries = [asar, godot, gameMaker, dotnet, wasm, function (x) { return others(x, String(name || "")); }];
    for (const read of tries) { try { const found = read(b); if (found) return found; } catch (error) { if (!(error instanceof RangeError || error instanceof SyntaxError || error instanceof TypeError)) throw error; } }
    if (starts(b, "PK\x03\x04") && root.DreamReader) { const report = await root.DreamReader.read(b, name || "file.zip"); const kinds = kindOf(report.files || []); return kinds.length ? { facts: ["It was made with " + kinds.join(", ") + "."], kinds: kinds } : null; }
    if (/\.(m?js|cjs|html?|jsbundle|bundle)$/i.test(String(name || "")) && b.length < 40e6) return script(utf8.decode(b));
    return null;
  }

  /** What changed between two versions of a program. */
  function compare(before, after) {
    const facts = [];
    [["files", "files", function (f) { return f.name; }], ["exports", "exported functions"], ["imports", "things it uses"], ["functions", "functions"], ["classes", "types"], ["methods", "methods"], ["routes", "requests"], ["modules", "modules"], ["scenes", "scenes"]].forEach(function (row) {
      if (!Array.isArray(before[row[0]]) || !Array.isArray(after[row[0]])) return;
      const pick = row[2] || function (x) { return x; }, a = new Set(before[row[0]].map(pick)), b = new Set(after[row[0]].map(pick));
      const added = Array.from(b).filter(function (x) { return !a.has(x); }), gone = Array.from(a).filter(function (x) { return !b.has(x); });
      if (added.length) facts.push("New " + row[1] + ": " + show(added, 12) + "."); if (gone.length) facts.push("Removed " + row[1] + ": " + show(gone, 12) + ".");
    });
    if (before.sha256 && before.sha256 === after.sha256) facts.push("They are exactly the same file.");
    return facts.length ? facts : ["No difference was found in the names this reader can see."];
  }

  root.DreamDeep = { look: look, compare: compare, kindOf: kindOf, sourceMap: sourceMap, script: script };
})(typeof globalThis !== "undefined" ? globalThis : this);
