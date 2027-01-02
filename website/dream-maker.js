// The "Make anything" page. It joins DreamCo's game, music, movie, invention, hustle, lesson and study engines.
(function () {
  const by = function (id) { return document.getElementById(id); };
  const W = window.DreamWorld, V = window.DreamView, B = window.DreamBeats, M = window.DreamMovie, D = window.DreamWords, I = window.DreamInvent, P = window.DreamPeople, L = window.DreamLearn, X = window.DreamShare;
  const TYPES = {
    game: ["Game", ["A 4D space shooter with 6 aliens called Void Run", "A desert racing game with 3 laps", "A reverse engineering game", "A vibe coding game"], "A DreamCo game file, or any game file or folder zip"],
    song: ["Song", ["A dark trap beat with big bass, 1 minute", "Uplifting gospel, 45 seconds", "Chill lofi for studying"], "A song or recording"],
    simulation: ["Simulation", ["Simulate foxes and rabbits in a forest", "Launch a satellite into orbit", "Simulate a flu outbreak", "Time the traffic lights"], "A DreamCo simulation file"],
    ad: ["Ad", ["Fresh Cuts barber shop, $20 fades, open Saturdays, call 555-0142", "Sunny Lemonade, made fresh daily, two locations, come see us downtown"], "A video ad"],
    movie: ["Movie", ["A dog who becomes mayor", "Two friends find a door under the ocean", "A scary night on the last train"], "A video"],
    hustle: ["Hustle", ["Mowing lawns for $40", "Selling beats to rappers", "Building websites for small shops"], "Sales records (CSV with a price column)"],
    invention: ["Invention", ["A solar powered backpack with a light and a screen", "A robot with wheels that picks up trash with a camera", "A flying drone that finds lost dogs with a camera"], "A 3D file (STL, OBJ or GLB) or a DreamCo invention"],
    lesson: ["Lesson", ["Fractions for beginners", "How orbits work", "Times tables practice"], "Your notes (a text file) or a DreamCo lesson"]
  };
  const HELP = { vibe: "Say it in plain words and get something that works.", reverse: "Open something you may study. DreamCo works out how it is built, then makes an original version.", both: "Study something first, then say in words how yours should be different." };
  let type = "game", mode = "vibe", found = null, made = null, shown = null, clip = null, turn = 0;

  const el = function (kind, text, more) { const n = document.createElement(kind); if (text !== undefined && text !== "") n.textContent = text; return Object.assign(n, more); };
  const button = function (text, act, main) { const b = el("button", text, { type: "button", className: "btn btn-" + (main ? "primary" : "outline") }); b.addEventListener("click", async function () { try { await act(b); } catch (error) { say(error.message); busy(null); } }); return b; };
  const row = function () { const r = el("div", "", { className: "mk-row" }); r.append.apply(r, Array.from(arguments).filter(Boolean)); return r; };
  const say = function (text) { by("status").textContent = text; };
  const busy = function (part) { by("busy").hidden = part === null; if (part !== null) by("busy").value = part; };
  const file = function (name) { return String(name).replace(/[^\p{L}\p{N} _.-]+/gu, "").trim() || "dreamco"; };
  function save(name, content, kind) { const a = el("a", "", { href: URL.createObjectURL(content instanceof Blob ? content : new Blob([content], { type: kind || "text/plain" })), download: name }); a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 30000); }
  const dataUrl = function (blob) { return new Promise(function (done, fail) { const r = new FileReader(); r.onload = function () { done(r.result); }; r.onerror = function () { fail(r.error); }; r.readAsDataURL(blob); }); };
  const picture = function (blob) { return new Promise(function (done, fail) { const i = new Image(); i.onload = function () { done(i); }; i.onerror = function () { fail(new Error("That picture can't be opened.")); }; i.src = URL.createObjectURL(blob); }); };

  // ---- Music, made away from the page so nothing freezes -------------------------
  function render(recipe) {
    return new Promise(function (done, fail) {
      const worker = new Worker("beat-worker.js");
      worker.onmessage = function (e) { if (e.data.progress !== undefined) return; worker.terminate(); if (e.data.error) fail(new Error(e.data.error)); else done(e.data.beat); };
      worker.onerror = function () { worker.terminate(); fail(new Error("The music could not be made. Reload the page and try again.")); };
      worker.postMessage({ id: 1, recipe: recipe });
    });
  }
  const songFor = function (spec) { const genre = { puzzle: "lofi", target: "pop", city: "house", race: "house", shooter: "drill", survival: "trap", platform: "pop", collect: "afrobeats", quiz: "lofi", code: "lofi", detective: "lofi", simulation: "cinematic" }[spec.kind]; return spec.recipe || B.recipe({ seed: "game" + spec.seed, genre: genre, mood: spec.theme === "spooky" ? "tense" : undefined, seconds: 32 }); };
  async function voiceOf(use) { const id = by("use-voice").value; if (!id) return null; const entry = await P.use(id, use); const sound = new AudioContext({ sampleRate: B.RATE }); try { const data = await sound.decodeAudioData(await entry.blob.arrayBuffer()); const one = new Float32Array(data.length); for (let c = 0; c < data.numberOfChannels; c += 1) { const side = data.getChannelData(c); for (let i = 0; i < one.length; i += 1) one[i] += side[i] / data.numberOfChannels; } return { entry: entry, samples: one }; } finally { sound.close(); } }
  async function pictureOf(use) { const id = by("use-picture").value; if (!id) return null; const entry = await P.use(id, use); return { entry: entry, image: await picture(entry.blob) }; }
  const wavOf = function (beat) { return new Blob([B.wav(beat.left, beat.right)], { type: "audio/wav" }); };

  // ---- Showing results ------------------------------------------------------------
  function clear() { if (shown && shown.stop) shown.stop(); shown = null; by("result").hidden = false; by("result").replaceChildren(); }
  function heading(text, notes) { const h = el("h2", text); by("result").append(h); if (notes && notes.length) { const u = el("ul"); notes.filter(Boolean).forEach(function (n) { u.append(el("li", n)); }); by("result").append(u); } return h; }
  function changeBox(label, act) { const input = el("input", "", { maxLength: 400 }); input.placeholder = label; input.setAttribute("aria-label", "Change it"); const go = button("Change it", function () { if (input.value.trim()) return act(input.value); }, true); input.addEventListener("keydown", function (e) { if (e.key === "Enter") go.click(); }); by("result").append(el("p", "Change it", { className: "mk-label" }), input, row(go)); }
  const scroll = function () { by("result").scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }); };

  function showWorld(built, face) {
    const spec = built.spec;
    made = { type: spec.kind === "simulation" ? "simulation" : "game", value: spec };
    clear();
    heading(spec.title, (built.did || []).concat(built.test && built.test.how ? "Tested: " + built.test.how : "", built.note));
    const place = el("div");
    by("result").append(place);
    shown = window.DreamPlay.attach(place, spec, { face: face && face.image, sound: spec.kind === "tabletop" ? null : function () { return render(songFor(spec)); } });
    changeBox("make it harder, add 3 enemies, red sky, 4D", function (words) { const next = D.world(words, spec); if (next.customRequired) return say(next.note); if (!next.did.length) return say(next.note); const kept = W.make(Object.assign({}, next.spec, { recipe: undefined })); showWorld({ spec: Object.assign(kept.spec, spec.recipe ? { recipe: spec.recipe } : {}), did: next.did, test: kept.test, note: next.note || kept.note }, face); say("Changed."); });
    by("result").append(row(
      button("Download the game", async function () { say("Packing your game\u2026"); save(file(spec.title) + ".html", await X.game(W.clean(spec), spec.kind === "tabletop" ? null : songFor(spec), face ? await dataUrl(face.entry.blob) : ""), "text/html"); say("Your game is one file. It plays anywhere, with no internet."); }, true),
      button("Save the design", function () { save(file(spec.title) + ".json", JSON.stringify(W.clean(spec), null, 2), "application/json"); }),
      spec.kind !== "tabletop" && button("Download the 3D model", function () { const s = V.scene(shown.state(), 16 / 9); save(file(spec.title) + ".glb", X.glb(s.list), "model/gltf-binary"); say("That model opens in Blender, Unity, Unreal and Godot."); }),
      button("Edit its code", async function () { await toBuilder(spec.title, await X.project(W.clean(spec))); })), el("p", "Use it in another maker", { className: "mk-label" }), row(
      spec.kind !== "tabletop" && button("Make a trailer", function () { return trailer(spec.title, spec); }),
      button("Make an ad for it", function () { hand("ad", "Play " + spec.title + ", " + D.LABELS[spec.kind].toLowerCase() + (" in " + spec.dims + "D") + ", play it today"); }),
      button("Put it in a lesson", function () { return toLesson({ title: spec.title, text: "Play this, then talk about what you noticed.", game: W.clean(spec) }); })));
    scroll();
  }

  /** Put a finished project on the app builder's own shelf, so a coding model can change it there. */
  function toBuilder(name, files) {
    return new Promise(function (done, fail) {
      const open = indexedDB.open("dreamco-app-builder", 1);
      open.onupgradeneeded = function () { open.result.createObjectStore("projects", { keyPath: "id" }); };
      open.onerror = function () { fail(new Error("This browser won't save projects.")); };
      open.onsuccess = function () { const job = open.result.transaction("projects", "readwrite"); job.objectStore("projects").put({ id: crypto.randomUUID(), name: name.slice(0, 60), saved: {}, internet: false, versions: [{ files: files, request: "Made in the maker", by: "DreamCo", time: Date.now() }], at: 0, updated: Date.now() }); job.oncomplete = function () { open.result.close(); by("status").replaceChildren("\u201c" + name + "\u201d is in your saved projects. ", el("a", "Open the app builder", { href: "app-builder.html" })); done(); }; job.onerror = function () { fail(new Error("This browser won't save projects.")); }; };
    });
  }

  function hand(next, words) { choose(next); setMode("vibe"); by("idea").value = words; by("idea").scrollIntoView({ block: "center" }); say("Ready. Change the words if you like, then press Make it."); }

  async function showSong(recipe, notes, voice) {
    made = { type: "song", value: recipe };
    say("Making your song\u2026"); busy(0.4);
    let beat = await render(recipe);
    busy(null);
    if (voice) beat = B.addVoice(beat, voice.samples, { start: beat.song.bar || 2 });
    clear();
    heading(recipe.title, notes.concat(B.describe(recipe), voice ? "With " + voice.entry.name + "'s voice" : "", voice ? P.notice([voice.entry]) : ""));
    const sound = el("audio", "", { controls: true, src: URL.createObjectURL(wavOf(beat)) });
    sound.style.width = "100%";
    by("result").append(sound);
    shown = { stop: function () { sound.pause(); URL.revokeObjectURL(sound.src); } };
    changeBox("harder drums, slower, more bass, make it gospel", function (words) { const next = D.song(words, recipe); if (!next.did.length) return say("I didn't understand that change. Try harder drums, slower, more bass, or a style."); return showSong(next.recipe, next.did, voice); });
    by("result").append(row(
      button("Download the song", function () { save(file(recipe.title) + ".wav", wavOf(beat)); }, true),
      button("Download the parts", function () { B.stemFiles(beat).forEach(function (f, i) { setTimeout(function () { save(file(recipe.title) + " " + f.name, new Blob([f.bytes], { type: "audio/wav" })); }, i * 400); }); }),
      button("Make a music video", async function () { const pic = await pictureOf("movie"); const film = M.musicVideo(beat.song, { title: recipe.title, artist: voice ? voice.entry.name : "", media: pic ? 1 : 0 }); showFilm(film, beat, pic ? [pic.image] : [], []); }),
      button("Make a game with this music", function () { const words = { trap: "a shooter game in the city", drill: "a survival game at night", house: "a racing game in the city", gospel: "a platform jumping game on a sunny day", lofi: "a maze game in the forest", cinematic: "a space adventure game" }[recipe.genre] || "a collecting game on the beach"; const next = D.world(words + " called " + recipe.title.replace(/[^\w ]/g, "")); const kept = W.make(next.spec); showWorld({ spec: Object.assign(kept.spec, { recipe: Object.assign({}, recipe, { seconds: 32 }) }), did: next.did, test: kept.test }, null); choose("game", true); })));
    say("Your song is ready."); scroll();
  }

  const SHAPES = { wide: [16, 9], tall: [9, 16], square: [1, 1] };
  /** One player for movies, ads, music videos, game trailers and invention films. */
  function showFilm(film, beat, media, notes, more) {
    const set = Object.assign({ paint: null, shape: "wide", extra: [] }, more);
    clear();
    heading(film.title, notes);
    const screen = el("canvas", "", { className: "mk-film" });
    screen.setAttribute("role", "img"); screen.setAttribute("aria-label", "Your film: " + film.title);
    const pen = screen.getContext("2d");
    const sound = el("audio", "", { src: URL.createObjectURL(wavOf(beat)) });
    const time = el("input", "", { type: "range", min: 0, max: film.seconds, step: 0.05, value: 0 });
    time.setAttribute("aria-label", "Move through the film"); time.style.width = "100%";
    const shape = el("select"), size = el("select");
    [["wide", "Wide (TV)"], ["tall", "Tall (phone)"], ["square", "Square"]].forEach(function (o) { shape.append(el("option", o[1], { value: o[0] })); });
    [["2160", "4K"], ["1080", "Full HD"], ["720", "Smaller and faster"]].forEach(function (o) { size.append(el("option", o[1], { value: o[0] })); });
    shape.value = set.shape; size.value = "1080"; shape.setAttribute("aria-label", "Shape"); size.setAttribute("aria-label", "Quality");
    let going = false, stop = false, exporting = false, last = -1;
    const frame = function (high) { const s = SHAPES[shape.value]; const k = high / Math.min(s[0], s[1]); return s.map(function (n) { return Math.round(n * k / 2) * 2; }); };
    const paint = function (p, w, h, t) { if (set.paint) set.paint(p, w, h, t); else M.draw(p, w, h, film, t, media); };
    // Films open on black, so a stopped film shows a picture from a little later.
    const draw = function () { const t = Math.min(film.seconds - 0.01, !going && sound.currentTime === 0 ? 1.6 : sound.currentTime); if (t !== last && !exporting) { paint(pen, screen.width, screen.height, t); last = t; } };
    const fit = function () { const s = frame(540); screen.width = s[0]; screen.height = s[1]; last = -1; draw(); };
    const loop = function () { if (stop) return; if (going) { time.value = sound.currentTime; if (sound.currentTime >= film.seconds) { sound.pause(); sound.currentTime = 0; } } draw(); requestAnimationFrame(loop); };
    const play = button("Play", function () { if (sound.paused) return sound.play(); sound.pause(); }, true);
    sound.addEventListener("play", function () { going = true; play.textContent = "Pause"; }); sound.addEventListener("pause", function () { going = false; play.textContent = "Play"; });
    time.addEventListener("input", function () { sound.currentTime = Number(time.value); });
    shape.addEventListener("change", fit);
    const place = el("div");
    const out = button("Save the video", async function (b) {
      if (exporting) { exporting = false; return; }
      sound.pause(); exporting = true; b.textContent = "Stop";
      const began = Date.now(), s = frame(Number(size.value));
      try {
        const file_ = await window.DreamFilmExport.make(film, beat, { width: s[0], height: s[1], fps: size.value === "2160" ? 24 : 30, media: media, paint: set.paint, stopped: function () { return !exporting; }, progress: function (part) { busy(part); if (part > 0.03) say("Making the video: " + Math.round(part * 100) + "%, about " + Math.max(1, Math.round((Date.now() - began) / part * (1 - part) / 1000)) + " seconds left. Keep this page open."); } });
        if (!file_) return say("Stopped.");
        const link = URL.createObjectURL(file_.blob), name = file(film.title) + "." + file_.type;
        place.replaceChildren(el("video", "", { controls: true, src: link, playsInline: true }), row(el("a", "Download the video", { href: link, download: name, className: "btn btn-primary" })));
        say("Your video is ready: " + s[0] + " by " + s[1] + ", " + Math.round(film.seconds) + " seconds, " + (file_.blob.size / 1e6).toFixed(1) + " MB.");
      } finally { exporting = false; b.textContent = "Save the video"; busy(null); last = -1; }
    }, true);
    by("result").append(screen, time, row(play), el("div", "", { className: "mk-two" }), row(out), place);
    by("result").querySelector(".mk-two").append(shape, size);
    set.extra.forEach(function (n) { by("result").append(n); });
    shown = { stop: function () { stop = true; exporting = false; sound.pause(); URL.revokeObjectURL(sound.src); if (set.stop) set.stop(); } };
    fit(); requestAnimationFrame(loop);
    say("Ready to watch."); scroll();
  }

  /** Give a film its music and, if chosen, an approved voice that talks over it. */
  async function dress(film, use, seed, style) {
    const voice = await voiceOf(use);
    if (voice) { const need = voice.samples.length / B.RATE + 2.5; if (need > film.seconds) { film.scenes[film.scenes.length - 1].end += need - film.seconds; film.seconds = need; } }
    const base = { seed: seed, seconds: Math.max(10, Math.ceil(film.seconds)), genre: use === "ad" ? "pop" : "cinematic", mood: film.mood };
    let beat = await render(style ? Object.assign({}, style, { seconds: base.seconds }) : B.recipe(base));
    if (voice) beat = B.addVoice(beat, voice.samples, { start: 1, level: 1.3 });
    if (voice && P.notice([voice.entry])) film.note = P.notice([voice.entry]);
    return { film: M.score(film, beat.song), beat: beat };
  }

  async function showMovie(script, title, notes, options) {
    say("Making your movie\u2026"); busy(0.4);
    const pic = await pictureOf("movie");
    const plan = D.movie(Object.assign({ script: script, title: title, media: pic ? [pic.image] : [] }, options));
    const ready = await dress(plan, "movie", title);
    busy(null);
    made = { type: "movie", value: script };
    const text = el("textarea", "", { rows: 7, value: script });
    text.setAttribute("aria-label", "The script");
    showFilm(ready.film, ready.beat, pic ? [pic.image] : [], notes, { extra: [el("p", "The script. Each line is a scene. Write \u201cName: words\u201d to make someone talk.", { className: "mk-label" }), text, row(button("Make it again with this script", function () { return showMovie(text.value, title, [], options); }), button("Turn it into a game", function () { hand("game", "an adventure game about " + title + " in " + (script.match(/\b(space|ocean|forest|desert|city)\b/i) || ["a sunny place"])[0]); }))] });
  }

  async function showAd(brief, notes, options) {
    say("Making your ad\u2026"); busy(0.4);
    const pic = await pictureOf("ad");
    const plan = D.ad(Object.assign({}, brief, { media: pic ? [pic.image] : [] }, options));
    const ready = await dress(plan, "ad", brief.name);
    busy(null);
    made = { type: "ad", value: brief };
    const field = function (label, value, long) { const n = el(long ? "textarea" : "input", "", { value: value }); if (long) n.rows = 4; const l = el("label", label, { className: "mk-label" }); l.append(n); return { l: l, n: n }; };
    const name = field("Who or what is it for?", brief.name), hook = field("First line", brief.hook || "Meet " + brief.name + "."), points = field("What to say, one on each line. Only say what is true.", brief.points.join("\n"), true), action = field("What should people do?", brief.action);
    showFilm(ready.film, ready.beat, pic ? [pic.image] : [], notes.concat("It only says what you typed."), { shape: "tall", extra: [name.l, hook.l, points.l, action.l, row(button("Make it again", function () { return showAd({ name: name.n.value, hook: hook.n.value, points: points.n.value.split("\n"), action: action.n.value }, [], options); }))] });
  }

  async function trailer(title, spec) {
    say("The robot player is filming your game\u2026"); busy(0.3);
    const recipe = Object.assign({}, songFor(spec), { seconds: 16 });
    const beat = await render(recipe);
    busy(null);
    const canvas = el("canvas"), view = V.create(canvas), over = el("canvas"), top = over.getContext("2d");
    const clean = W.clean(spec), seconds = 15, live = ["code", "detective", "simulation"].indexOf(clean.kind) === -1;
    let s = null, at = 0;
    const reset = function () { s = W.create(clean); at = 0; if (clean.kind === "code") { W.runProgram(s, W.solveProgram(s)); } };
    reset();
    const paint = function (pen, w, h, t) {
      if (canvas.width !== w || canvas.height !== h) { view.size(w, h); over.width = w; over.height = h; }
      if (t < at - 0.001) reset();
      while (at + W.STEP <= t) { if (live) { if (s.status !== "playing") { const kept = at; reset(); at = kept; } W.step(s, W.robot(s), W.STEP); } else if (clean.kind === "simulation") s.frame = Math.min(s.run.frames.length - 1, t / seconds * (s.run.frames.length - 1)); else if (clean.kind === "code") W.step(s, {}, W.STEP); else s.look = 0.4 + t * 0.25; at += W.STEP; }
      const scene = V.scene(s, w / h);
      view.draw(scene);
      pen.drawImage(canvas, 0, 0, w, h);
      top.clearRect(0, 0, w, h); V.labels(top, view, scene); pen.drawImage(over, 0, 0);
      const small = Math.min(w, h), edge = Math.min(1, t / 0.4) * (t < 2.6 ? Math.min(1, (2.6 - t) / 0.4) : 0), end = Math.max(0, Math.min(1, (t - seconds + 3) / 0.5));
      if (edge > 0 || end > 0) { pen.save(); pen.globalAlpha = Math.max(edge, end); pen.fillStyle = "rgba(4,8,20,.5)"; pen.fillRect(0, h * 0.36, w, h * 0.28); pen.fillStyle = "#fff"; pen.textAlign = "center"; pen.textBaseline = "middle"; let size = small * 0.13; do { pen.font = "800 " + Math.round(size) + "px system-ui, sans-serif"; size *= 0.92; } while (pen.measureText(title).width > w * 0.9 && size > 8); pen.fillText(title, w / 2, h * 0.48); pen.font = "600 " + Math.round(small * 0.045) + "px system-ui, sans-serif"; pen.fillText(end > 0 ? "Play it now" : D.LABELS[clean.kind] + (clean.dims === 4 ? " in 4D" : ""), w / 2, h * 0.58); pen.restore(); }
    };
    showFilm({ title: title + " trailer", seconds: seconds, scenes: [{ end: seconds, start: 0, media: null }] }, beat, [], ["Real play from your game, filmed by the robot player."], { paint: paint, stop: view.free });
    choose("movie", true);
  }

  function showHustle(plan) {
    made = { type: "hustle", value: plan };
    clear();
    heading(plan.name, [plan.known ? "Example numbers for this kind of work. Replace them with yours." : "I don't have example numbers for this one, so these are placeholders. Replace them with yours."]);
    const text = el("pre"), grid = el("div", "", { className: "mk-two" });
    const show = function () { text.textContent = D.hustlePlan(plan).replace(/^#+ /gm, ""); };
    [["price", "One customer pays ($)"], ["cost", "One job costs me ($)"], ["hours", "Hours for one job"], ["jobs", "Customers a week"], ["start", "I spend to start ($)"], ["ads", "Ads each week ($)"]].forEach(function (f) { const n = el("input", "", { type: "number", min: 0, step: "any", value: plan[f[0]] }); n.addEventListener("input", function () { const v = Number(n.value); if (Number.isFinite(v) && v >= 0) { plan[f[0]] = v; show(); } }); const l = el("label", f[1], { className: "mk-label" }); l.append(n); grid.append(l); });
    by("result").append(grid, text, row(
      button("Try it as a simulation", function () { const next = D.world("a hustle simulation called " + plan.name.replace(/[^\w ]/g, "")); showWorld({ spec: W.clean(Object.assign(next.spec, { params: { price: plan.price, cost: plan.cost, jobs: plan.jobs, start: plan.start, ads: plan.ads } })), did: ["Your numbers are loaded. Press Run."] }, null); choose("simulation", true); }, true),
      button("Make the ad", function () { hand("ad", plan.name + ", $" + plan.price + ", for " + plan.who); }),
      button("Make a booking page", function () { location.href = "app-builder.html#idea=" + encodeURIComponent("A booking page for " + plan.name + ". Price: $" + plan.price + ". Customers: " + plan.who + ". Let people pick a day and leave their name and phone number, saved on this device, and show the list to me."); }),
      button("Download the plan", function () { save(file(plan.name) + " plan.md", D.hustlePlan(plan), "text/markdown"); })));
    show(); say("Your plan is ready."); scroll();
  }

  function showInvention(design, notes) {
    made = { type: "invention", value: design };
    clear();
    heading(design.name, (notes || []).concat("Slide time to watch it go from loose parts, to built, to working."));
    const canvas = el("canvas"), over = el("canvas"), box = el("div");
    box.style.cssText = "position:relative;aspect-ratio:" + (innerWidth < 600 ? "4/5" : "16/9") + ";touch-action:pan-y";
    [canvas, over].forEach(function (c) { c.style.cssText = "position:absolute;inset:0;width:100%;height:100%"; });
    canvas.setAttribute("role", "img"); canvas.setAttribute("aria-label", "4D model of " + design.name); over.style.background = "none";
    box.append(canvas, over);
    const long = I.length(design);
    const slider = function (label, max, value) { const n = el("input", "", { type: "range", min: 0, max: max, step: 0.01, value: value }); n.style.width = "100%"; const l = el("label", label, { className: "mk-label" }); l.append(n); return { l: l, n: n }; };
    const time = slider("Time (the fourth dimension)", long, 0), apart = slider("Pull the parts apart", 1, 0), size = el("select");
    size.setAttribute("aria-label", "Picture quality");
    [["auto", "Auto quality"], ["4k", "4K (3840 \u00d7 2160)"], ["1080p", "1080p"]].forEach(function (o) { size.append(el("option", o[1], { value: o[0] })); });
    const step = el("p", "", { className: "mk-label" }); step.setAttribute("role", "status");
    const facts = el("div");
    let going = true, stop = false, last = performance.now(), angle = 0.6, grip = null, view;
    const play = button("Pause", function () { if (!going && Number(time.n.value) >= long - 0.05) time.n.value = 0; going = !going; play.textContent = going ? "Pause" : "Play"; }, true);
    time.n.addEventListener("input", function () { going = false; play.textContent = "Play"; });
    by("result").append(box, step, time.l, apart.l, row(play, size), facts);
    view = V.create(canvas);
    const fit = function () { const want = size.value === "auto" ? [Math.round(box.clientWidth * Math.min(2, devicePixelRatio)), Math.round(box.clientHeight * Math.min(2, devicePixelRatio))] : V.SIZES[size.value]; view.size(want[0], want[1]); over.width = canvas.width; over.height = canvas.height; canvas.style.objectFit = over.style.objectFit = size.value === "auto" ? "fill" : "contain"; };
    size.addEventListener("change", fit); window.addEventListener("resize", fit); fit();
    box.addEventListener("pointerdown", function (e) { grip = e.clientX; }); box.addEventListener("pointermove", function (e) { if (grip !== null) { angle -= (e.clientX - grip) * 0.01; grip = e.clientX; } }); ["pointerup", "pointerleave", "pointercancel"].forEach(function (n) { box.addEventListener(n, function () { grip = null; }); });
    let steps = I.steps(design);
    const top = over.getContext("2d");
    const loop = function (now) {
      if (stop) return;
      const passed = Math.min(0.1, (now - last) / 1000); last = now;
      if (going) { const t = Number(time.n.value) + passed; if (t >= long) { going = false; play.textContent = "Play again"; } time.n.value = Math.min(long, t); }
      const pic = I.scene(design, Number(time.n.value), { apart: Number(apart.n.value), wide: canvas.width / canvas.height, turn: angle });
      view.draw(pic); top.clearRect(0, 0, over.width, over.height); V.labels(top, view, pic);
      const words = pic.working ? "It's built. This is it working." : "Step " + (pic.step + 1) + " of " + steps.length + ": " + steps[pic.step].text;
      if (step.textContent !== words) step.textContent = words;
      requestAnimationFrame(loop);
    };
    shown = { stop: function () { stop = true; window.removeEventListener("resize", fit); view.free(); } };

    function parts() {
      const c = I.check(design);
      const table = el("table"), head = el("tr");
      ["Part", "How many", "Price each ($)", "Made of", "What it does", ""].forEach(function (h) { head.append(el("th", h)); });
      table.append(head);
      design.parts.forEach(function (p) {
        const r = el("tr");
        const number = function (key, low) { const n = el("input", "", { type: "number", min: low, step: key === "qty" ? 1 : "any", value: p[key] }); n.setAttribute("aria-label", p.name + " " + (key === "qty" ? "how many" : "price")); n.addEventListener("change", function () { const v = Number(n.value); if (Number.isFinite(v) && v >= low) { p[key] = v; parts(); } }); const t = el("td"); t.append(n); return t; };
        const gone = el("td");
        if (!p.body) gone.append(button("Remove", function () { design.parts = design.parts.filter(function (q) { return q !== p; }); steps = I.steps(design); parts(); }));
        r.append(el("td", p.name), number("qty", 1), number("price", 0), el("td", p.material), el("td", p.job), gone);
        table.append(r);
      });
      const wrap = el("div", "", { className: "mk-scroll" }); wrap.append(table);
      const tips = el("ul"); c.tips.concat("This is a first model to think with. It has not been tested for strength or safety.").forEach(function (t) { tips.append(el("li", t)); });
      const list = el("ol"); steps.forEach(function (s) { list.append(el("li", s.text)); });
      const tools = el("ul"); I.tools(design).forEach(function (t) { tools.append(el("li", t)); });
      facts.replaceChildren(el("h3", "Parts and resources"), el("p", "About $" + c.cost + " in parts, " + c.kg + " kg" + (c.hours !== null ? ", about " + c.hours + " hours on a full battery" : "") + ". Prices are guesses, so check them before you buy."), wrap, el("h3", "Tools"), tools, el("h3", "How to build it"), list, el("h3", "Check before you build"), tips);
    }
    parts();
    changeBox("add a screen and a speaker, make it green, make it bigger", function (words) { const next = I.design(design.idea + ". " + words); next.name = design.name; showInvention(next, ["Changed: " + words]); });
    const built = function () { const s = I.scene(design, long - 6, { xray: false }); return s.list.slice(0, -1); };
    by("result").append(row(
      button("Download the plan", function () { save(file(design.name) + " plan.md", I.report(design), "text/markdown"); }, true),
      button("Parts list (spreadsheet)", function () { save(file(design.name) + " parts.csv", I.csv(design), "text/csv"); }),
      button("3D model", function () { save(file(design.name) + ".glb", X.glb(built()), "model/gltf-binary"); }),
      button("Body for a 3D printer", function () { save(file(design.name) + " body.stl", X.stl(design.parts.find(function (p) { return p.body; }) || design.parts[0]), "model/stl"); say("That is a solid block the size of the body. Hollow it out in a free 3D program before you print."); }),
      button("Save the design", function () { save(file(design.name) + ".json", JSON.stringify(design, null, 2), "application/json"); })), el("p", "Use it in another maker", { className: "mk-label" }), row(
      button("Film it being built", async function () { const beat = await render(B.recipe({ seed: design.name, genre: "cinematic", seconds: Math.ceil(long) })); const c = el("canvas"), v = V.create(c), o = el("canvas"), q = o.getContext("2d"); showFilm({ title: design.name, seconds: long, scenes: [{ start: 0, end: long, media: null }] }, beat, [], ["Your invention, from loose parts to working."], { stop: v.free, paint: function (pen, w, h, t) { if (c.width !== w || c.height !== h) { v.size(w, h); o.width = w; o.height = h; } const pic = I.scene(design, t, { wide: w / h, turn: 0.6 + t * 0.12 }); v.draw(pic); pen.drawImage(c, 0, 0, w, h); q.clearRect(0, 0, w, h); V.labels(q, v, pic); pen.drawImage(o, 0, 0); } }); choose("movie", true); }),
      button("Make the ad", function () { hand("ad", design.name + ", " + design.parts.filter(function (p) { return !p.body && p.shape !== "none"; }).map(function (p) { return p.job; }).filter(function (j, i, a) { return a.indexOf(j) === i; }).slice(0, 3).join(", ")); }),
      button("Turn it into a hustle", function () { hand("hustle", "Selling " + design.name + " for $" + Math.ceil(I.check(design).cost * 2.5)); })));
    requestAnimationFrame(loop); say("Your prototype is ready."); scroll();
  }

  // ---- Lessons ----------------------------------------------------------------------
  let lesson = null;
  function toLesson(step) { if (!lesson) lesson = { schema: "dreamco.lesson.v1", title: "My lesson", teacher: "", note: "", steps: [] }; lesson.steps.push(Object.assign({ title: "", text: "", voice: "", picture: "", game: null }, step)); choose("lesson", true); showLesson(); say("Added to your lesson."); }

  function showLesson() {
    made = { type: "lesson", value: lesson };
    clear();
    heading("Your lesson", ["Each part can have your words, your voice, a picture, and a game or simulation."]);
    const field = function (label, value, change, rows) { const n = el(rows ? "textarea" : "input", "", { value: value }); if (rows) n.rows = rows; n.addEventListener("input", function () { change(n.value); }); const l = el("label", label, { className: "mk-label" }); l.append(n); return l; };
    by("result").append(field("Lesson name", lesson.title, function (v) { lesson.title = v; }), field("Teacher's name", lesson.teacher, function (v) { lesson.teacher = v; }));
    lesson.steps.forEach(function (s, i) {
      const card = el("div", "", { className: "mk-card" });
      card.append(el("h3", "Part " + (i + 1)), field("Title", s.title, function (v) { s.title = v; }), field("What you teach", s.text, function (v) { s.text = v; }, 5));
      if (s.picture) card.append(el("img", "", { src: s.picture, alt: "Picture for part " + (i + 1), width: 200 }));
      if (s.voice) card.append(el("audio", "", { controls: true, src: s.voice }));
      const words = el("input"); words.placeholder = "times tables quiz, orbit simulation, or your own questions"; words.setAttribute("aria-label", "Game or simulation for part " + (i + 1));
      const own = el("textarea", "", { rows: 3 }); own.placeholder = "Capital of Texas? Austin | Dallas | Houston"; own.setAttribute("aria-label", "Your own questions, one on each line, right answer first");
      card.append(row(
        button(s.voice ? "Change the voice" : "Add the chosen voice", async function () { const id = by("use-voice").value; if (!id) return say("Choose a voice above first, or add yours under \u201cVoices and pictures I may use\u201d."); const e = await P.use(id, "lesson"); s.voice = await dataUrl(e.blob); if (P.notice([e])) lesson.note = P.notice([e]); if (!lesson.teacher) lesson.teacher = e.name; showLesson(); }),
        button(s.picture ? "Change the picture" : "Add the chosen picture", async function () { const id = by("use-picture").value; if (!id) return say("Choose a picture above first."); const e = await P.use(id, "lesson"); s.picture = await dataUrl(e.blob); showLesson(); }),
        button("Remove this part", function () { lesson.steps.splice(i, 1); if (!lesson.steps.length) lesson.steps.push({ title: "", text: "", voice: "", picture: "", game: null }); showLesson(); })),
        el("p", s.game ? "Activity: " + s.game.title : "Add a game or simulation", { className: "mk-label" }), words, own,
        row(button(s.game ? "Change the activity" : "Add the activity", function () { const text = own.value.trim() || words.value.trim() || s.title; const next = D.world(text); s.game = W.make(next.spec).spec; showLesson(); say(next.note || "Added " + s.game.title + "."); }), s.game && button("Remove the activity", function () { s.game = null; showLesson(); })));
      by("result").append(card);
    });
    const see = el("div");
    let watch = null;
    by("result").append(row(
      button("Add a part", function () { lesson.steps.push({ title: "", text: "", voice: "", picture: "", game: null }); showLesson(); }),
      button("See it as a student", function () { if (watch) watch.stop(); watch = window.DreamLesson.attach(see, lesson); see.scrollIntoView({ block: "start" }); }),
      button("Download for students", async function () { say("Packing the lesson\u2026"); save(file(lesson.title) + ".html", await X.lesson(window.DreamLesson.clean(lesson)), "text/html"); say("That one file is the whole lesson. Students open it in any browser, with no account."); }, true),
      button("Save my work", function () { save(file(lesson.title) + ".json", JSON.stringify(lesson), "application/json"); })), see);
    shown = { stop: function () { if (watch) watch.stop(); } };
  }

  // ---- Reverse engineering -----------------------------------------------------------
  async function videoFrames(blob) {
    const v = el("video", "", { muted: true, src: URL.createObjectURL(blob), preload: "auto" });
    try {
      await new Promise(function (done, fail) { v.onloadeddata = done; v.onerror = function () { fail(new Error("This browser can't open that video.")); }; });
      if (!Number.isFinite(v.duration)) throw new Error("That video has no length saved in it, so it can't be studied.");
      const c = el("canvas", "", { width: 48, height: 27 }), p = c.getContext("2d", { willReadFrequently: true }), frames = [], step = Math.max(0.25, Math.min(v.duration, 120) / 240);
      for (let t = 0; t < Math.min(v.duration, 120); t += step) { await new Promise(function (done) { const end = setTimeout(done, 1500); v.onseeked = function () { clearTimeout(end); done(); }; v.currentTime = t; }); p.drawImage(v, 0, 0, 48, 27); frames.push({ at: t, data: p.getImageData(0, 0, 48, 27).data }); busy(t / Math.min(v.duration, 120)); }
      return frames;
    } finally { busy(null); URL.revokeObjectURL(v.src); }
  }

  /** Study one file. Returns plain facts, and a starting point the makers can build from. */
  async function study(blob) {
    const right = by("right").value;
    window.DreamStudy.start(blob.name || "file", type, right, by("right-note").value);
    const name = blob.name || "file";
    if (type === "song" && /^(audio|video)\//.test(blob.type)) { const sound = new AudioContext(); try { const data = await sound.decodeAudioData(await blob.arrayBuffer()); const one = Float32Array.from(data.getChannelData(0)); const s = L.sound(one, data.sampleRate); return { facts: ["Speed: about " + s.bpm + " beats a minute", "Key: probably " + s.key + (s.sure < 70 ? " (not very sure)" : ""), "Energy: " + Math.round(s.energy * 100) + " out of 100", "Length: " + s.seconds + " seconds", "The tune, words and sounds are not copied."], recipe: L.recipeFrom(s, name + s.seconds) }; } catch (error) { throw new Error(error.message || "This browser can't open that sound."); } finally { sound.close(); } }
    if ((type === "movie" || type === "ad") && /^video\//.test(blob.type)) { const s = L.pictures(await videoFrames(blob)); return { facts: [s.scenes + " scenes in " + s.seconds + " seconds, about " + s.each + " seconds each", "Brightness: " + s.light + " out of 100", "Closest DreamCo look: " + s.look, "Its pictures, people and words are not copied."], film: s }; }
    if (type === "hustle") { const s = L.sales(await blob.text()); return { facts: [s.sales + " sales read", "Usual price: $" + s.price, s.cost === null ? "No cost column found" : "Usual cost: $" + s.cost, s.week === null ? "No dates found, so customers a week is unknown" : "About " + s.week + " sold a week"], sales: s }; }
    if ((type === "game" || type === "simulation") && /\.json$/i.test(name)) {
      if (blob.size > 2000000) throw new Error("Telemetry or game design exceeds the local size limit.");
      let raw; try { raw = JSON.parse(await blob.text()); } catch (_) { raw = null; }
      if (raw && raw.schema === "dreamco.gametitan.telemetry.v1") {
        if (right === "public") throw new Error("Telemetry files require ownership, explicit permission, or a license that allows analysis.");
        const motion = D.telemetry(raw.frames);
        return { facts: ["Authorized input attested by the user; rights have not been independently verified.", motion.frameCount + " frames and " + motion.motionSamples + " repeated motion samples", "Maximum observed horizontal speed: " + motion.maxObservedHorizontalSpeed, "Mean observed vertical acceleration: " + motion.meanObservedVerticalAcceleration, motion.limitation], words: D.telemetryPrompt(motion), telemetry: motion };
      }
    }
    if (/\.(json|html?)$/i.test(name)) try { const back = X.readBack(await blob.text()); const v = back.value; return { facts: back.type === "world" ? ["A DreamCo " + D.LABELS[v.kind].toLowerCase() + " called " + v.title, (v.dims === 4 ? "4D with " + v.layers + " layers" : "3D") + ", " + v.theme + " look", "All its settings were recovered."] : back.type === "invention" ? ["A DreamCo invention with " + v.parts.length + " parts", "All its settings were recovered."] : ["A DreamCo lesson with " + v.steps.length + " parts"], back: back }; } catch (error) { if (error.message !== "not a DreamCo file" && !(error instanceof SyntaxError)) throw error; }
    if (type === "invention") { const s = L.solid(new Uint8Array(await blob.arrayBuffer()), name); const facts = ["Size: " + s.size.join(" \u00d7 ") + " (in the file's own units)", s.triangles.toLocaleString() + " triangles"]; if (s.volume) facts.push("Solid volume: " + s.volume + " cubic units"); if (s.parts.length) facts.push("Named parts: " + s.parts.slice(0, 12).join(", ")); return { facts: facts, solid: s }; }
    if (type === "lesson") { const text = (await blob.text()).slice(0, 100000); const steps = text.split(/\n(?=#{1,4}\s)|\n{3,}/).map(function (p) { const m = p.trim().match(/^#{1,4}\s+(.+)\n?([\s\S]*)$/); return m ? { title: m[1].trim(), text: m[2].trim() } : { title: "", text: p.trim() }; }).filter(function (p) { return p.text || p.title; }).slice(0, 40); if (!steps.length) throw new Error("There are no words in that file."); return { facts: [steps.length + " parts found", "Check that you may teach from these notes."], steps: steps }; }
    const bytes = new Uint8Array(await blob.arrayBuffer());
    const report = await window.DreamReader.read(bytes, name);
    window.DreamStudy.addFile(window.DreamStudy.start(name, type, right, by("right-note").value), report, []);
    const deep = await window.DreamDeep.look(bytes, name);
    if (deep) Object.assign(report, deep);
    const facts = window.DreamReader.facts(report).map(function (f) { return f.text; }).concat(deep ? deep.facts : []);
    const guess = L.gameWords(report);
    if (guess) facts.push("It looks most like " + guess.words + ", judging by the names inside.");
    return { facts: facts.slice(0, 14), words: guess ? guess.words : "" };
  }

  async function open(blob) {
    found = null;
    by("learned").replaceChildren(el("p", "Studying " + blob.name + "\u2026"));
    try {
      found = await study(blob);
      const u = el("ul"); found.facts.forEach(function (f) { u.append(el("li", f)); });
      by("learned").replaceChildren(el("p", "What I learned from " + blob.name, { className: "mk-label" }), u);
    } catch (error) { by("learned").replaceChildren(el("p", error.message)); by("file").value = ""; }
  }

  // ---- Making ---------------------------------------------------------------------------
  async function build() {
    const vibe = mode !== "reverse", words = vibe ? by("idea").value.trim() : "", f = mode === "vibe" ? null : found;
    if (mode !== "vibe" && !f) throw new Error("Open something to study first.");
    if (vibe && !words) throw new Error("Say what you want first.");
    const learned = f ? [f.telemetry ? "Original prototype from your prompt or a generic motion-informed starter; this is not a proven reconstruction of source physics." : "Built from what I learned, not copied"] : [];
    if (f && f.back && mode !== "vibe") {
      if (f.back.type === "world") { const next = words ? D.world(words, f.back.value) : { spec: f.back.value, did: ["Recovered from the file"], note: "" }; if (next.customRequired) throw new Error(next.note); const kept = W.make(next.spec); const face = await pictureOf("game"); return showWorld({ spec: kept.spec, did: next.did, test: kept.test, note: next.note || kept.note }, face); }
      if (f.back.type === "invention") { if (!words) return showInvention(f.back.value, ["Recovered from the file"]); const next = I.design(f.back.value.idea + ". " + words); next.name = f.back.value.name; return showInvention(next, ["Recovered, then changed: " + words]); }
      lesson = window.DreamLesson.clean(f.back.value); return showLesson();
    }
    if (type === "game" || type === "simulation") {
      let text = words;
      if (f) { if (!f.words && !words) throw new Error("I couldn't tell what kind of game this is. Choose \u201cDo both\u201d and say what yours should be."); text = [words, f.words && !D.world(words || "x").did.some(function (d) { return /^Kind: (?!Collecting)/.test(d); }) ? f.words : ""].filter(Boolean).join(". "); }
      if (type === "simulation" && !/simulat/i.test(text)) text += " simulation";
      const face = type === "game" ? await pictureOf("game") : null;
      const next = D.world(text);
      if (next.customRequired) throw new Error(next.note + " Choose Have a coding model build it to implement the missing systems.");
      const kept = W.make(next.spec);
      showWorld({ spec: kept.spec, did: next.did.concat(learned), test: kept.test, note: [next.note, kept.note].filter(Boolean).join(" ") }, face);
      return say("Your local " + type + " prototype is ready to play.");
    }
    if (type === "song") { const voice = await voiceOf("song"); const next = f && f.recipe ? (words ? D.song(words, f.recipe) : { recipe: f.recipe, did: [] }) : D.song(words); return showSong(next.recipe, next.did.concat(learned), voice); }
    if (type === "movie") { if (f && !words) throw new Error("I know the pace and look now. Choose \u201cDo both\u201d and say what your movie is about."); const text = D.script(words); return showMovie(text, words.length < 50 ? words.replace(/[.!?]+$/, "") : "My movie", learned.concat(f && f.film ? "Look: " + f.film.look : ""), f && f.film ? { look: f.film.look } : {}); }
    if (type === "ad") { if (f && !words) throw new Error("I know the pace and look now. Choose \u201cDo both\u201d and say what your ad is for."); return showAd(D.adBrief(words), learned, f && f.film ? { look: f.film.look } : {}); }
    if (type === "hustle") { const plan = D.hustle(words || "My hustle"); if (f && f.sales) { plan.price = f.sales.price; if (f.sales.cost !== null) plan.cost = f.sales.cost; if (f.sales.week) plan.jobs = f.sales.week; plan.known = true; } return showHustle(plan); }
    if (type === "invention") { const design = I.design(words || "a device with the same outside size"); if (f && f.solid) { const most = Math.max.apply(null, f.solid.size), body = design.parts.find(function (p) { return p.body; }), k = Math.max.apply(null, body.size) / most; const size = [f.solid.size[0], f.solid.size[1], f.solid.size[2]].map(function (v) { return Math.max(1, Math.round(v * k * 10) / 10); }); const ratio = size.map(function (v, i) { return v / body.size[i]; }), base = body.at[1] - body.size[1] / 2; design.parts.forEach(function (p) { if (!p.body && p.shape !== "none") p.at = [p.at[0] * ratio[0], base + (p.at[1] - base) * ratio[1], p.at[2] * ratio[2]]; }); body.size = size; body.at[1] = base + size[1] / 2; learned.push("The body has the same proportions as the file you studied"); } return showInvention(design, learned); }
    lesson = { schema: "dreamco.lesson.v1", title: f && !words ? "My lesson" : words.split("\n")[0].slice(0, 120), teacher: "", note: "", steps: f && f.steps ? f.steps.map(function (s) { return { title: s.title, text: s.text, voice: "", picture: "", game: null }; }) : [{ title: words.split("\n")[0].slice(0, 120), text: "", voice: "", picture: "", game: null }] };
    if (words && !f) { const next = D.world(words); if (next.spec.kind === "simulation" || (next.spec.kind === "quiz" && !next.note)) lesson.steps[0].game = W.make(next.spec).spec; }
    showLesson(); say("Write what you teach, then add your voice, a picture and an activity."); scroll();
  }

  // ---- Voices and pictures -------------------------------------------------------------------
  async function people() {
    const all = await P.list();
    by("people-count").textContent = all.length;
    by("people").replaceChildren.apply(by("people"), all.map(function (p) { const card = el("div", "", { className: "mk-card" }); const link = URL.createObjectURL(p.blob); card.append(el("strong", p.name + (p.kind === "voice" ? "'s voice" : "'s picture") + (p.made === "clone" ? " (AI-made)" : "")), el("p", "May be used for: " + p.uses.map(function (u) { return P.USES[u].toLowerCase(); }).join(", ") + (p.who === "other" ? ". Said yes: " + p.said : "")), p.kind === "voice" ? el("audio", "", { controls: true, src: link }) : el("img", "", { src: link, alt: p.name, width: 120 }), row(button("Remove", async function () { await P.remove(p.id); people(); say("Removed. It won't be used in anything new."); }))); return card; }));
    [["voice", "use-voice", "No voice"], ["picture", "use-picture", "No picture"]].forEach(function (r) { const box = by(r[1]), kept = box.value; const use = type === "simulation" ? "game" : type; box.replaceChildren(el("option", r[2], { value: "" })); all.filter(function (p) { return p.kind === r[0] && p.uses.indexOf(use) !== -1; }).forEach(function (p) { box.append(el("option", p.name, { value: p.id })); }); if (Array.from(box.options).some(function (o) { return o.value === kept; })) box.value = kept; });
  }
  function ready(blob, kind) { clip = { blob: blob, kind: kind }; by("person-form").hidden = false; by("person-clone-box").hidden = kind !== "voice"; by("person-says").textContent = "Got the " + kind + ". Now say whose it is and what it may be used for."; }
  let recorder = null;
  by("record").addEventListener("click", async function () {
    if (recorder) { recorder.stop(); return; }
    try {
      const mic = await navigator.mediaDevices.getUserMedia({ audio: true });
      const bits = []; recorder = new MediaRecorder(mic);
      recorder.ondataavailable = function (e) { bits.push(e.data); };
      recorder.onstop = function () { mic.getTracks().forEach(function (t) { t.stop(); }); const kind = recorder.mimeType; recorder = null; by("record").textContent = "Record my voice"; ready(new Blob(bits, { type: kind }), "voice"); };
      recorder.start(); by("record").textContent = "Stop recording"; by("person-says").textContent = "Recording\u2026";
    } catch (error) { recorder = null; by("person-says").textContent = "The microphone isn't available. Allow it in your browser, or choose a voice file."; }
  });
  by("person-file").addEventListener("change", function () { const f = by("person-file").files[0]; by("person-file").value = ""; if (!f) return; if (f.size > 40e6) { by("person-says").textContent = "Use a file under 40 MB."; return; } ready(f, f.type.indexOf("image/") === 0 ? "picture" : "voice"); });
  by("person-who").addEventListener("change", function () { by("person-said-box").hidden = by("person-who").value === "me"; });
  Object.keys(P.USES).forEach(function (u) { const l = el("label", "", { className: "mk-check" }); l.append(el("input", "", { type: "checkbox", value: u }), el("span", P.USES[u])); by("person-uses").append(l); });
  by("person-save").addEventListener("click", async function () {
    try { await P.add({ name: by("person-name").value, who: by("person-who").value, said: by("person-said").value, kind: clip.kind, blob: clip.blob, made: by("person-clone").checked && clip.kind === "voice" ? "clone" : "real", adult: by("person-adult").checked, uses: Array.from(by("person-uses").querySelectorAll("input:checked")).map(function (i) { return i.value; }) }); clip = null; by("person-form").hidden = true; by("person-adult").checked = by("person-clone").checked = false; by("person-says").textContent = "Kept on this device. Choose it below when you make something."; await people(); } catch (error) { by("person-says").textContent = error.message; }
  });

  // ---- Choices ---------------------------------------------------------------------------------
  function gamePartsPanel() {
    const panel = el("details", "", { id:"game-parts-picker", className:"mk-card" });
    panel.append(el("summary", "Build with the game parts you like"));
    panel.append(el("p", "Name games or describe the mechanics you love or dislike. Buddy suggests general gameplay options; you confirm your preferences. Nothing is recorded in a tracking profile.", {className:"mk-small"}));
    const label = el("label", "Favorite games and gameplay", {className:"mk-label", htmlFor:"game-part-ideas"});
    const input = el("textarea", "", {id:"game-part-ideas", rows:3, maxLength:6000, placeholder:"I like racing, city missions and character progression, but dislike online multiplayer."});
    const list = el("div"), result = el("div", "", {className:"mk-card"});
    const status = el("p", "", {className:"mk-small"}); status.setAttribute("role","status");
    const ratings = new Map();
    let current = [];
    const dimensions = el("select"); dimensions.setAttribute("aria-label","Preview dimensions");
    dimensions.append(el("option","2D",{value:"2"}),el("option","3D",{value:"3"}),el("option","4D",{value:"4"}));
    const clearPlan = function () { result.replaceChildren(); status.textContent = "Review the ratings, then create your design."; };
    const suggest = function () {
      const words = input.value.trim() || by("idea").value.trim();
      input.value = words;
      current = D.gamePartSuggestions(words); ratings.clear();
      dimensions.value = /\b(?:4d|fourth dimension)\b/i.test(words) ? "4" : /\b2d\b/i.test(words) ? "2" : "3";
      list.replaceChildren(); result.replaceChildren();
      for (const p of current) {
        const group = el("div", "", {className:"mk-row"});
        const field = el("label", p.label + " — " + (p.local ? "Local mechanic" : "Custom implementation"), {className:"mk-label"});
        const choose = el("select"); choose.setAttribute("aria-label", "Rate " + p.label);
        for (const [value,text] of [[-1,"Avoid"],[0,"Not selected"],[1,"Nice to have"],[2,"Like"],[3,"Favorite"]]) choose.append(el("option",text,{value:String(value)}));
        choose.value = String(p.rating);
        ratings.set(p.id,p.rating);
        choose.addEventListener("change",function () { ratings.set(p.id,Number(choose.value)); clearPlan(); });
        field.append(choose); group.append(field,el("span",p.reason,{className:"mk-small"})); list.append(group);
      }
      status.textContent = "Suggestions are not confirmed likes. Set preferred parts to Like or Favorite, then review.";
    };
    const analyze = button("Suggest gameplay parts",suggest);
    analyze.id = "game-parts-analyze";
    input.addEventListener("input",function () { current=[]; ratings.clear(); list.replaceChildren(); result.replaceChildren(); status.textContent="Update suggestions to use your new description."; });
    dimensions.addEventListener("change",clearPlan);
    const confirm = button("Confirm ratings and make a design",function () {
      if (!current.length) throw new Error("Suggest gameplay parts first.");
      const plan = D.planGameParts(Array.from(ratings,([id,rating])=>({id,rating})),Number(dimensions.value));
      result.replaceChildren();
      const line = el("p","Selected: " + plan.selected.map(p=>p.label).join("; "));
      result.append(line);
      if (plan.excluded.length) result.append(el("p","Avoid: " + plan.excluded.map(p=>p.label).join("; ")));
      const brief = el("textarea","",{rows:6,readOnly:true,value:plan.brief}); brief.setAttribute("aria-label","Original game design brief");
      result.append(brief);
      if (plan.preview) {
        result.append(el("p","Playable "+plan.preview.dims+"D local preview includes: " + plan.local.map(p=>p.label).join("; ") + "."));
        result.append(button("Use local preview only",function () {
          setMode("vibe"); by("idea").value = plan.preview.prompt;
          say("Local preview selected. Press Make it to play. The full design is still available above; unimplemented mechanics are excluded from this preview.");
        }));
      } else result.append(el("p","No compatible local preview. The full design needs a custom build."));
      if (plan.remaining.length) result.append(el("p","Still needs custom implementation: " + plan.remaining.map(p=>p.label).join("; ")));
      if (plan.preview && plan.preview.dims !== plan.dims) result.append(el("p","The available preview uses "+plan.preview.dims+"D; the requested "+plan.dims+"D design still needs custom development."));
      if (plan.customRequired) result.append(el("p","The full design is not a verified playable hybrid. Test the selected mechanics after a custom build."));
      const handoff = el("a","Open full design in coding builder",{className:"btn btn-outline",href:"app-builder.html#idea="+encodeURIComponent(plan.brief)});
      result.append(handoff);
      status.textContent = "Preference design ready. Nothing has been sent to a coding model.";
    },true);
    panel.append(label,input,row(analyze,dimensions),list,confirm,status,result);
    return panel;
  }

  function choose(next, keep) {
    type = next;
    Array.from(by("types").children).forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.type === type)); });
    by("use-people").hidden = ["simulation", "hustle", "invention"].indexOf(type) !== -1;
    by("file-says").textContent = "Open something to study: " + TYPES[type][2];
    const oldGenre = by("genre-picker");
    if (oldGenre) oldGenre.remove();
    const oldParts = by("game-parts-picker");
    if (oldParts) oldParts.remove();
    if (type === "game") {
      const picker = el("div", "", { id: "genre-picker", className: "mk-card" });
      const label = el("label", "Browse game categories", { className: "mk-label" });
      const select = el("select");
      select.setAttribute("aria-label", "Game category");
      select.append(el("option", "Choose a category", { value: "" }));
      const groups = new Map();
      D.genreCatalog().forEach(function (g) {
        if (!groups.has(g.family)) { const group = el("optgroup"); group.label = g.family; groups.set(g.family,group); select.append(group); }
        groups.get(g.family).append(el("option", g.label + " — " + (g.status === "local_playable" ? "Playable" : g.status === "local_prototype" ? "Prototype" : "Custom build"), { value: g.id }));
      });
      const summary = el("p", "", { className: "mk-small" });
      summary.setAttribute("role","status");
      select.addEventListener("change", function () {
        const g = D.genreById(select.value);
        if (!g) { summary.textContent = ""; return; }
        by("idea").value = g.example;
        summary.textContent = g.status === "local_playable" ? "Built-in playable rules." : (g.status === "local_prototype" ? "Local prototype; remaining systems: " : "Use the coding model to implement: ") + g.missing.join(", ") + ".";
      });
      label.append(select); picker.append(label,summary); by("examples").before(picker,gamePartsPanel());
    }
    by("examples").replaceChildren.apply(by("examples"), TYPES[type][1].map(function (t) { return button(t, function () { by("idea").value = t; }); }));
    if (!keep) { found = null; by("learned").replaceChildren(); by("file").value = ""; }
    people();
  }
  function setMode(next) { mode = next; Array.from(by("modes").children).forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.mode === mode)); }); by("mode-says").textContent = HELP[mode]; by("study").hidden = mode === "vibe"; by("say").hidden = mode === "reverse"; by("idea-says").textContent = mode === "both" ? "Say how yours should be different" : "Say what you want"; }
  Object.keys(TYPES).forEach(function (t) { const b = button(TYPES[t][0], function () { choose(t); }); b.dataset.type = t; by("types").append(b); });
  Array.from(by("modes").children).forEach(function (b) { b.addEventListener("click", function () { setMode(b.dataset.mode); }); });
  Object.keys(window.DreamStudy.RIGHTS).filter(function (r) { return r !== "public"; }).forEach(function (r) { by("right").append(el("option", window.DreamStudy.RIGHTS[r], { value: r })); });
  by("file").addEventListener("change", function () { if (by("file").files[0]) open(by("file").files[0]); });
  by("right").addEventListener("change", function () { if (by("file").files[0] && !found) open(by("file").files[0]); });
  by("make").addEventListener("click", async function () { const mine = turn += 1; by("make").disabled = true; say("Working on it\u2026"); await new Promise(function (r) { setTimeout(r, 30); }); try { await build(); } catch (error) { if (mine === turn) say(error.message); busy(null); } finally { by("make").disabled = false; } });
  by("model").addEventListener("click", function () { const words = by("idea").value.trim(), learned = found && mode !== "vibe" ? " It should work like this, but be an original version with its own name, look and code: " + found.facts.join("; ") : ""; if (words || learned) by("model").href = "app-builder.html#idea=" + encodeURIComponent(("Make this " + type + " as a web app: " + words + learned).slice(0, 6000)); });

  choose("game"); setMode("vibe");
  by("idea").value = TYPES.game[1][0];
  // Buddy and other pages can open this page with an idea already typed: #make=ad&idea=...
  try { const asked = new URLSearchParams(location.hash.slice(1)); if (TYPES[asked.get("make")]) choose(asked.get("make")); if (["reverse", "both"].indexOf(asked.get("how")) !== -1) setMode(asked.get("how")); if (asked.get("idea")) by("idea").value = asked.get("idea").slice(0, 6000); if (type === "game" && mode !== "reverse" && asked.get("parts") === "1") { by("game-parts-picker").open = true; by("game-part-ideas").value = by("idea").value; by("game-parts-analyze").click(); } } catch (error) { say("That link is broken. Say what you want below."); }
})();
