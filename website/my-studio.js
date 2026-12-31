(function () {
  const B = window.DreamBeats;
  const T = window.DreamTaste;
  const M = window.DreamMovie;
  const by = function (id) { return document.getElementById(id); };
  const store = (function () { try { return window.localStorage; } catch (error) { return { getItem: function () { return null; }, setItem: function () {}, removeItem: function () {} }; } })();
  const taste = T.open(store);
  const SAVED = "dreamco-studio-v1";
  const PART_NAMES = { drums: "Drums", percussion: "Percussion", bass: "Bass", chords: "Chords", melody: "Melody" };
  const fresh = function () { return Math.random().toString(36).slice(2, 10); };
  const note = function (text) { by("note").textContent = text; };
  const make = function (tag, text, kind) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (kind) { el.className = "btn btn-" + kind; el.type = "button"; } return el; };
  const clean = function (name) { return String(name).replace(/[^\p{L}\p{N} _.-]+/gu, "").trim() || "dreamco"; };

  // ---- Making beats without freezing the page --------------------------------
  const jobs = new Map();
  let worker = null;
  try {
    worker = new Worker("beat-worker.js");
    worker.onmessage = function (event) { const job = jobs.get(event.data.id); if (!job) return; if (event.data.progress !== undefined) return busy(event.data.progress); jobs.delete(event.data.id); busy(null); if (event.data.error) job.fail(new Error(event.data.error)); else job.done(event.data.beat); };
    worker.onerror = function () { worker = null; jobs.forEach(function (job) { job.done(B.render(job.recipe, { mute: job.mute })); }); jobs.clear(); busy(null); };
  } catch (error) { worker = null; }
  function render(recipe, mute) {
    return new Promise(function (done, fail) {
      if (!worker) { busy(0.3); setTimeout(function () { try { done(B.render(recipe, { mute: mute })); } catch (error) { fail(error); } busy(null); }, 30); return; }
      const id = fresh();
      jobs.set(id, { done: done, fail: fail, recipe: recipe, mute: mute });
      busy(0);
      worker.postMessage({ id: id, recipe: recipe, mute: mute });
    });
  }
  function busy(part) { by("busy").hidden = part === null; if (part !== null) by("busy").value = part; }

  // ---- One player for the whole page -----------------------------------------
  const player = { audio: null, source: null, sound: null, tags: [], title: "", from: 0, began: 0, playing: false, loop: false, next: null, told: false };
  function context() { if (!player.audio) player.audio = new (window.AudioContext || window.webkitAudioContext)(); player.audio.resume(); return player.audio; }
  function where() { if (!player.sound) return 0; const t = player.playing ? player.audio.currentTime - player.began + player.from : player.from; return player.loop ? t % player.sound.duration : Math.min(t, player.sound.duration); }
  function halt() { if (player.source) { player.source.onended = null; try { player.source.stop(); } catch (error) { /* already ended */ } player.source = null; } player.from = where(); player.playing = false; showBar(); }
  function leave() { if (player.sound && player.told && where() < player.sound.duration * 0.35) taste.learn("skip", player.tags); player.told = false; }
  function load(beat, title, tags, next) {
    leave();
    halt();
    const audio = context();
    const data = audio.createBuffer(2, beat.left.length, beat.rate);
    data.copyToChannel(beat.left, 0);
    data.copyToChannel(beat.right, 1);
    Object.assign(player, { sound: data, title: title, tags: tags, from: 0, next: next || null });
  }
  function start(at) {
    if (!player.sound) return;
    halt();
    const audio = context();
    const source = audio.createBufferSource();
    source.buffer = player.sound;
    source.loop = player.loop;
    source.connect(audio.destination);
    player.from = at === undefined ? (player.from >= player.sound.duration - 0.05 ? 0 : player.from) : at;
    player.began = audio.currentTime;
    source.start(0, player.from);
    source.onended = function () { taste.learn("finish", player.tags); player.told = false; player.source = null; player.playing = false; player.from = 0; showBar(); showTaste(); if (player.next) player.next(); };
    player.source = source;
    player.playing = true;
    showBar();
  }
  function toggle() { if (player.playing) halt(); else start(); }
  function showBar() { by("bar").hidden = !player.sound; by("bar-title").textContent = player.title; by("bar-play").textContent = player.playing ? "Pause" : "Play"; by("beat-play").textContent = player.playing && beat && player.owner === beat ? "Pause" : "Play"; by("film-play").textContent = player.playing && film && player.owner === film ? "Pause" : "Play"; }

  // ---- The current beat ------------------------------------------------------
  let beat = null;      // { recipe, sound, plain, mute, voice }
  const before = [];
  async function useRecipe(recipe, options) {
    const set = options || {};
    note("Making " + recipe.title + "...");
    const sound = await render(recipe, set.mute);
    const old = beat;
    // Working on your own beat isn't skipping it.
    if (set.remember || set.keepVoice) player.told = false;
    beat = { recipe: sound.song.recipe, plain: sound, sound: sound, mute: set.mute || [], voice: old && set.keepVoice ? old.voice : null };
    if (old && set.remember) before.push(old.recipe);
    if (!set.remember && !set.quiet) before.length = 0;
    if (beat.voice) mixVoice();
    showBeat();
    note("");
    if (set.play !== false) playBeat(set.at || 0);
    if (!set.quiet) { taste.learn("made", B.tags(beat.recipe)); showTaste(); }
    return beat;
  }
  function playBeat(at) { load(beat.sound, beat.recipe.title, B.tags(beat.recipe)); player.owner = beat; start(at || 0); }
  function showBeat() {
    by("beat-card").hidden = !beat;
    by("video-need").hidden = Boolean(beat);
    by("video-form").hidden = !beat;
    if (!beat) return;
    by("beat-title").textContent = beat.recipe.title;
    by("beat-about").textContent = B.describe(beat.recipe);
    by("beat-undo").disabled = !before.length;
    by("video-title").value = beat.recipe.title;
    by("voice-off").hidden = !beat.voice;
    const m = beat.sound.measured;
    by("beat-facts").textContent = "Checked: " + m.seconds.toFixed(1) + " seconds, loudness " + m.loudness + " LUFS (streaming level is about -14), highest peak " + m.peak_db + " dB, " + (m.clipped ? m.clipped + " clipped points" : "no clipping") + ". WAV is 24-bit, 48 kHz.";
    by("beat-parts").replaceChildren.apply(by("beat-parts"), B.PARTS.map(function (part) {
      const on = beat.mute.indexOf(part) === -1;
      const button = make("button", PART_NAMES[part], "outline");
      button.setAttribute("aria-pressed", String(on));
      button.addEventListener("click", function () { const at = player.owner === beat ? where() : 0; const mute = on ? beat.mute.concat(part) : beat.mute.filter(function (p) { return p !== part; }); if (mute.length === B.PARTS.length) return note("Leave at least one part on."); useRecipe(beat.recipe, { mute: mute, quiet: true, keepVoice: true, at: at }).catch(oops); });
      return button;
    }));
    showBar();
  }
  const oops = function (error) { busy(null); note("That didn't work: " + error.message); };

  function artistIn(words) { return /\btype beat\b|\bin the style of\b|\b(?:sounds?|just) like\s+[A-Z]|\blike\s+[A-Z][a-z]+/.test(words); }
  function fromWords(words) {
    const style = by("beat-style").value || B.genreIn(words) || undefined;
    const seconds = Number(by("beat-length").value);
    const seed = fresh();
    let recipe = style || by("beat-mood").value ? B.recipe({ seed: seed, genre: style || taste.choose("style", Object.keys(B.GENRES), B.randomFrom(seed)).value, mood: by("beat-mood").value || undefined, seconds: seconds }) : T.beatFor(taste, seed, seconds).recipe;
    if (words) recipe = B.adjust(recipe, words).recipe;
    return recipe;
  }
  by("beat-make").addEventListener("click", function () {
    const words = by("beat-words").value.trim();
    taste.learn("asked", T.tagsIn(words).concat(by("beat-style").value ? ["style:" + by("beat-style").value] : [], by("beat-mood").value ? ["mood:" + by("beat-mood").value] : []));
    useRecipe(fromWords(words)).then(function () { if (artistIn(words)) note("I don't copy artists, so I used the style and mood words instead."); by("beat-title").scrollIntoView({ block: "start", behavior: "smooth" }); }).catch(oops);
  });
  by("beat-play").addEventListener("click", function () { if (player.owner !== beat) playBeat(0); else toggle(); });
  by("beat-like").addEventListener("click", function () { taste.learn("like", B.tags(beat.recipe)); thanks("More like this"); });
  by("beat-dislike").addEventListener("click", function () { taste.learn("dislike", B.tags(beat.recipe)); thanks("Less like this"); });
  function thanks(text) { note(!taste.on ? "Turn on My taste, and Buddy will remember that." : taste.paused ? "Learning is paused, so that wasn't counted." : text + ". Buddy will use that next time."); showTaste(); }
  by("beat-again").addEventListener("click", function () { useRecipe(B.recipe(Object.assign({}, beat.recipe, { seed: fresh(), title: undefined, root: undefined })), { remember: true }).catch(oops); });
  function change() {
    const words = by("beat-change").value.trim();
    const changed = B.adjust(beat.recipe, words);
    if (!changed.did.length) return note("I didn't understand that. Try harder drums, more bass, slower, darker, no melody, or a style like gospel.");
    taste.learn("asked", T.tagsIn(words));
    useRecipe(changed.recipe, { remember: true, keepVoice: true, mute: beat.mute }).then(function () { by("beat-change").value = ""; note("Changed: " + changed.did.join(", ") + "."); }).catch(oops);
  }
  by("beat-apply").addEventListener("click", change);
  by("beat-change").addEventListener("keydown", function (event) { if (event.key === "Enter") change(); });
  by("beat-undo").addEventListener("click", function () { if (before.length) useRecipe(before.pop(), { quiet: true, keepVoice: true }).catch(oops); });

  // ---- The person's own voice ------------------------------------------------
  function mixVoice() { player.told = false; beat.sound = B.addVoice(beat.plain, beat.voice.data, { start: Math.max(0, beat.voice.start + Number(by("voice-nudge").value) / 1000), level: Number(by("voice-level").value) }); }
  async function takeVoice(bytes, at) {
    const decoder = new OfflineAudioContext(1, 1, B.RATE);
    const data = await decoder.decodeAudioData(bytes);
    const mono = new Float32Array(data.length);
    for (let c = 0; c < data.numberOfChannels; c += 1) { const side = data.getChannelData(c); for (let i = 0; i < mono.length; i += 1) mono[i] += side[i] / data.numberOfChannels; }
    beat.voice = { data: mono, start: at };
    mixVoice();
    showBeat();
    playBeat(0);
    note("Your voice is on the beat. Use the sliders to line it up.");
  }
  by("voice-file").addEventListener("change", function (event) { const file = event.target.files[0]; event.target.value = ""; if (file) file.arrayBuffer().then(function (bytes) { return takeVoice(bytes, 0); }).catch(function () { note("That recording couldn't be opened. Try an MP3, M4A or WAV."); }); });
  ["voice-nudge", "voice-level"].forEach(function (id) { by(id).addEventListener("change", function () { by("voice-nudge-out").textContent = by("voice-nudge").value + " ms"; if (beat && beat.voice) { const at = player.owner === beat ? where() : 0; mixVoice(); showBeat(); playBeat(at); } }); });
  by("voice-off").addEventListener("click", function () { beat.voice = null; beat.sound = beat.plain; showBeat(); playBeat(0); });
  let recorder = null;
  by("voice-record").addEventListener("click", async function () {
    if (recorder) { recorder.stop(); return; }
    try {
      const microphone = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
      const pieces = [];
      recorder = new MediaRecorder(microphone);
      recorder.ondataavailable = function (event) { pieces.push(event.data); };
      recorder.onstop = function () { microphone.getTracks().forEach(function (track) { track.stop(); }); recorder = null; by("voice-record").textContent = "Record"; halt(); new Blob(pieces).arrayBuffer().then(function (bytes) { return takeVoice(bytes, 0); }).catch(oops); };
      load(beat.plain, beat.recipe.title, []);
      player.owner = beat;
      recorder.start();
      start(0);
      player.source.onended = function () { player.playing = false; if (recorder) recorder.stop(); };
      by("voice-record").textContent = "Stop recording";
      note("Recording. Go!");
    } catch (error) { recorder = null; note("The microphone isn't available. Allow it in your browser, or use a recording."); }
  });

  // ---- Saving files ----------------------------------------------------------
  function give(blob, name) { const link = document.createElement("a"); link.href = URL.createObjectURL(blob); link.download = name; link.click(); setTimeout(function () { URL.revokeObjectURL(link.href); }, 60000); }
  function zip(files) {
    const table = Array.from({ length: 256 }, function (_, n) { let c = n; for (let k = 0; k < 8; k += 1) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
    const parts = [], list = [];
    let at = 0;
    files.forEach(function (file) {
      let crc = 0xffffffff;
      for (let i = 0; i < file.bytes.length; i += 1) crc = table[(crc ^ file.bytes[i]) & 255] ^ (crc >>> 8);
      const name = new TextEncoder().encode(file.name);
      const fields = [20, 0x800, 0, 0, 0x21, (crc ^ 0xffffffff) >>> 0, file.bytes.length, file.bytes.length, name.length, 0];
      const put = function (sign, extra, tail) { const out = new DataView(new ArrayBuffer(4 + extra.length * 2 + 26 + tail)); let p = 4; out.setUint32(0, sign, true); extra.forEach(function (v) { out.setUint16(p, v, true); p += 2; }); fields.forEach(function (v, i) { if (i > 4 && i < 8) { out.setUint32(p, v, true); p += 4; } else { out.setUint16(p, v, true); p += 2; } }); return out; };
      parts.push(put(0x04034b50, [], 0), name, file.bytes);
      const row = put(0x02014b50, [20], 14);
      row.setUint32(42, at, true);
      list.push(row, name);
      at += 30 + name.length + file.bytes.length;
    });
    const size = list.reduce(function (n, p) { return n + (p.byteLength); }, 0);
    const end = new DataView(new ArrayBuffer(22));
    end.setUint32(0, 0x06054b50, true); end.setUint16(8, files.length, true); end.setUint16(10, files.length, true); end.setUint32(12, size, true); end.setUint32(16, at, true);
    return new Blob(parts.concat(list, end), { type: "application/zip" });
  }
  by("beat-wav").addEventListener("click", function () { give(new Blob([B.wav(beat.sound.left, beat.sound.right)], { type: "audio/wav" }), clean(beat.recipe.title) + ".wav"); });
  by("beat-stems").addEventListener("click", function () { note("Packing the parts..."); setTimeout(function () { give(zip(B.stemFiles(beat.plain)), clean(beat.recipe.title) + " parts.zip"); note("Each part is a WAV file. They line up when you drop them into any music app."); }, 30); });

  // ---- My library ------------------------------------------------------------
  let library = [];
  try { const saved = JSON.parse(store.getItem(SAVED)); if (Array.isArray(saved)) library = saved.filter(function (item) { return item && item.id && (item.kind === "beat" ? B.GENRES[item.recipe && item.recipe.genre] : item.kind === "film" ? item.film && Array.isArray(item.film.scenes) : item.kind === "link" && /^https:\/\//.test(item.url)); }); } catch (error) { library = []; }
  function keep() { try { store.setItem(SAVED, JSON.stringify(library.filter(function (item) { return item.kind !== "file"; }))); return true; } catch (error) { note("This browser won't let me save. Download it instead."); return false; } }
  function addToLibrary(item) { library.unshift(Object.assign({ id: fresh() }, item)); keep(); showLibrary(); }
  by("beat-save").addEventListener("click", function () { addToLibrary({ kind: "beat", title: beat.recipe.title, recipe: beat.recipe, tags: B.tags(beat.recipe) }); note(beat.voice ? "The beat is saved. Your voice isn't, so download the WAV to keep it." : "Saved to My library."); });
  function openItem(item, next) {
    if (item.kind === "beat") return useRecipe(item.recipe, { quiet: true, play: false }).then(function () { playBeat(0); player.next = next || null; });
    if (item.kind === "film") return openFilm(item, Boolean(next)).then(function () { playFilm(); player.next = next || null; });
    if (item.kind === "link") { window.open(item.url, "_blank", "noopener"); if (next) next(); return Promise.resolve(); }
    return item.file.arrayBuffer().then(function (bytes) { return context().decodeAudioData(bytes); }).then(function (data) { leave(); halt(); Object.assign(player, { sound: data, title: item.title, tags: item.tags, from: 0, next: next || null, owner: item }); start(0); });
  }
  const KIND = { beat: "Beat", film: "Film", link: "Link", file: "Your file" };
  function showLibrary() {
    by("library").replaceChildren.apply(by("library"), library.length ? library.map(function (item) {
      const card = make("div");
      card.className = "ms-card";
      card.append(make("h3", item.title), make("p", KIND[item.kind]));
      const row = make("div");
      row.className = "ms-row";
      const open = make("button", item.kind === "link" ? "Open" : "Play", "outline");
      open.addEventListener("click", function () { openItem(item).catch(oops); });
      const remove = make("button", "Remove", "outline");
      remove.addEventListener("click", function () { library = library.filter(function (x) { return x !== item; }); keep(); showLibrary(); });
      row.append(open, remove);
      card.append(row);
      return card;
    }) : [make("p", "Nothing here yet. Save a beat or a film, or add your own music.")]);
  }
  by("lib-files").addEventListener("change", function (event) { Array.from(event.target.files).forEach(function (file) { library.unshift({ id: fresh(), kind: "file", title: file.name.replace(/\.\w+$/, ""), file: file, tags: T.tagsIn(file.name.replace(/[_-]/g, " ")) }); }); event.target.value = ""; showLibrary(); });
  by("lib-add").addEventListener("click", function () {
    let url;
    try { url = new URL(by("lib-link").value.trim()); } catch (error) { url = null; }
    if (!url || url.protocol !== "https:") return note("Paste a full link that starts with https://");
    const title = by("lib-name").value.trim() || url.hostname;
    addToLibrary({ kind: "link", title: title.slice(0, 80), url: url.href, tags: T.tagsIn(title) });
    by("lib-link").value = by("lib-name").value = "";
    note("Added.");
  });
  let list = [];
  by("list-make").addEventListener("click", function () {
    const ideas = Array.from({ length: Math.max(3, 8 - library.length) }, function () { const made = T.beatFor(taste, fresh(), 60); return { kind: "beat", title: made.recipe.title, recipe: made.recipe, tags: B.tags(made.recipe), idea: true }; });
    list = T.playlist(library.concat(ideas), taste, fresh(), 12);
    by("list").replaceChildren.apply(by("list"), list.map(function (row, i) { const li = make("li"); const button = make("button", row.item.title, "outline"); button.addEventListener("click", function () { playList(i); }); li.append(button, make("p", (row.item.idea ? "New beat, made for this list" : row.why) + (row.item.recipe ? ". " + B.describe(row.item.recipe) : "") + (row.item.idea && row.why !== "You made this" ? ". " + row.why : ""))); return li; }));
    by("list-play").hidden = !list.length;
    note("Your playlist has " + list.length + " tracks." + (taste.on ? "" : " Turn on My taste to order it for you."));
  });
  function playList(at) { if (at >= list.length) return note("That's the end of your playlist."); if (list[at].item.kind === "link") return at === list.length - 1 ? note("The last one is a link. Tap it in your library.") : playList(at + 1); note("Playing " + (at + 1) + " of " + list.length + ". Links are skipped."); openItem(list[at].item, function () { playList(at + 1); }).catch(oops); }
  by("list-play").addEventListener("click", function () { playList(0); });

  // ---- Films -----------------------------------------------------------------
  let film = null;      // { film, sound, media, recipe }
  let media = [];
  const SHAPES = { tall: [9, 16], wide: [16, 9], square: [1, 1] };
  function frameSize(high) { const s = SHAPES[by("film-shape").value]; const short = Math.min(s[0], s[1]); return s.map(function (n) { return Math.round(n / short * high / 2) * 2; }); }
  function fitSound(sound, seconds) {
    const length = Math.round(seconds * sound.rate);
    const end = Math.round(1.5 * sound.rate);
    const sides = [sound.left, sound.right].map(function (side) { const out = new Float32Array(length); out.set(side.subarray(0, length)); for (let i = 0; i < Math.min(end, length); i += 1) out[length - 1 - i] *= i / end; return out; });
    return Object.assign({}, sound, { left: sides[0], right: sides[1] });
  }
  function showFilm() {
    by("film").hidden = !film;
    if (!film) return;
    by("film-title").textContent = film.film.title;
    by("film-result").hidden = by("film-link").hidden = true;
    const size = frameSize(540);
    by("screen").width = size[0];
    by("screen").height = size[1];
    drawFilm(Math.min(4, film.film.seconds / 3));
    by("scenes").replaceChildren.apply(by("scenes"), film.film.scenes.map(sceneEditor));
    showBar();
  }
  function drawFilm(t) { M.draw(by("screen").getContext("2d"), by("screen").width, by("screen").height, film.film, t, film.media); }
  function sceneEditor(scene, i) {
    const box = make("div");
    box.className = "ms-card";
    box.append(make("h3", "Scene " + (i + 1) + ", " + scene.start.toFixed(1) + " to " + scene.end.toFixed(1) + " seconds"));
    const pick = function (name, values, now, set) { const label = make("label", name); const select = make("select"); values.forEach(function (v) { const option = make("option", v[1]); option.value = v[0]; select.append(option); }); select.value = now; select.addEventListener("change", function () { set(select.value); drawFilm(scene.start + 0.6); }); label.append(select); box.append(label); };
    pick("Place", M.PLACES.map(function (p) { return [p, p]; }), scene.place, function (v) { scene.place = v; });
    pick("Look", Object.keys(M.LOOKS).map(function (p) { return [p, p]; }), scene.look, function (v) { scene.look = v; });
    pick("Camera", [["wide", "far"], ["side", "medium"], ["close", "close"]], scene.shot, function (v) { scene.shot = v; });
    pick("Shows", [["", "drawn characters"]].concat(film.media.map(function (_, n) { return [String(n), "my picture or clip " + (n + 1)]; })), scene.media === null ? "" : String(scene.media), function (v) { scene.media = v === "" ? null : Number(v); });
    if (scene.lines) { const label = make("label", "Words"); const words = make("textarea"); words.rows = 3; words.maxLength = 600; words.value = scene.lines.join("\n"); words.addEventListener("change", function () { scene.lines = words.value.split("\n").slice(0, 6); setMovie(M.timeMovie(film.film), film.recipe).catch(oops); }); label.append(words); box.append(label); }
    return box;
  }
  function playFilm() { load(film.sound, film.film.title, M.tags(film.film).concat(B.tags(film.recipe))); player.owner = film; start(0); }
  by("film-play").addEventListener("click", function () { if (player.owner !== film) playFilm(); else toggle(); });
  by("film-like").addEventListener("click", function () { taste.learn("like", M.tags(film.film).concat(B.tags(film.recipe))); thanks("More like this"); });
  ["film-shape", "film-size"].forEach(function (id) { by(id).addEventListener("change", showFilm); });
  function setVideo(version) {
    const plan = M.musicVideo(beat.sound.song, { title: by("video-title").value.trim() || beat.recipe.title, artist: by("video-artist").value.trim(), lyrics: by("video-lyrics").value, place: by("video-place").value, look: by("video-look").value, media: media.length, taste: taste, version: version });
    film = { film: plan, sound: fitSound(beat.sound, plan.seconds), media: media.slice(), recipe: beat.recipe, again: function () { setVideo(fresh()); } };
    showFilm();
    taste.learn("made", M.tags(plan));
    playFilm();
    by("film-title").scrollIntoView({ block: "start", behavior: "smooth" });
  }
  by("video-make").addEventListener("click", function () { if (media.length && !by("video-mine").checked) return note("Tick the box to say the pictures are yours or the people in them said yes."); setVideo(fresh()); });
  by("video-media").addEventListener("change", async function (event) {
    const files = Array.from(event.target.files).slice(0, 12);
    event.target.value = "";
    media = [];
    for (const file of files) {
      const clip = file.type.indexOf("video/") === 0;
      const el = document.createElement(clip ? "video" : "img");
      const ready = new Promise(function (done, fail) { el.addEventListener(clip ? "loadeddata" : "load", done, { once: true }); el.addEventListener("error", fail, { once: true }); });
      if (clip) { el.muted = true; el.playsInline = true; el.preload = "auto"; }
      el.src = URL.createObjectURL(file);
      if (clip) el.load();
      try { await ready; media.push(el); } catch (error) { note(file.name + " couldn't be opened."); }
    }
    by("video-media-out").textContent = media.length ? media.length + " added. Sound in your clips isn't used." : "";
  });
  async function setMovie(plan, recipe) {
    note("Scoring your movie...");
    const sound = await render(Object.assign({}, recipe, { seconds: Math.ceil(plan.seconds + 5) }));
    const old = film;
    film = { film: M.score(plan, sound.song), sound: fitSound(sound, plan.seconds), media: old ? old.media : [], recipe: sound.song.recipe, again: newMovie };
    showFilm();
    note("");
  }
  const SCORE = { space: "cinematic", spooky: "cinematic", love: "rnb", comedy: "house", rise: "boombap", quest: "cinematic" };
  function newMovie() {
    const plan = M.shortMovie({ seed: fresh(), story: by("movie-story").value, look: by("movie-look").value, hero: by("movie-hero").value.trim(), taste: taste });
    film = null;
    return setMovie(plan, B.recipe({ seed: fresh(), genre: SCORE[plan.story], mood: plan.mood, energy: 0.35, drums: 0.5 })).then(function () { taste.learn("made", M.tags(film.film)); playFilm(); by("film-title").scrollIntoView({ block: "start", behavior: "smooth" }); });
  }
  by("movie-make").addEventListener("click", function () { taste.learn("asked", by("movie-story").value ? ["story:" + by("movie-story").value] : []); newMovie().catch(oops); });
  by("film-again").addEventListener("click", function () { Promise.resolve(film.again()).catch(oops); });
  by("film-save").addEventListener("click", function () { const plan = JSON.parse(JSON.stringify(film.film)); plan.scenes.forEach(function (s) { s.media = null; }); addToLibrary({ kind: "film", title: plan.title, film: plan, recipe: film.recipe, tags: M.tags(plan) }); note(film.media.length ? "Saved without your pictures. Save the video file to keep those." : "Saved to My library."); });
  function openFilm(item, stay) { return render(item.recipe).then(function (sound) { film = { film: item.film, sound: fitSound(sound, item.film.seconds), media: [], recipe: item.recipe, again: function () { return item.film.kind === "music video" ? useRecipe(item.recipe, { quiet: true, play: false }).then(function () { setVideo(fresh()); }) : newMovie(); } }; if (!stay) tab(item.film.kind === "music video" ? "video" : "movie"); showFilm(); if (stay) by("film").hidden = true; }); }
  let stop = false;
  by("film-stop").addEventListener("click", function () { stop = true; });
  by("film-export").addEventListener("click", async function () {
    halt();
    stop = false;
    by("film-stop").hidden = false;
    by("film-export").disabled = true;
    const size = frameSize(Number(by("film-size").value));
    const began = Date.now();
    try {
      const made = await window.DreamFilmExport.make(film.film, film.sound, { width: size[0], height: size[1], media: film.media, stopped: function () { return stop; }, progress: function (part) { busy(part); if (part > 0.03) note("Making the video: " + Math.round(part * 100) + "%, about " + Math.max(1, Math.round((Date.now() - began) / part * (1 - part) / 1000)) + " seconds left. Keep this page open."); } });
      if (!made) note("Stopped.");
      else {
        const url = URL.createObjectURL(made.blob);
        by("film-result").src = by("film-link").href = url;
        by("film-link").download = clean(film.film.title) + "." + made.type;
        by("film-result").hidden = by("film-link").hidden = false;
        note("Your video is ready: " + size.join(" by ") + ", " + Math.round(made.seconds) + " seconds, " + (made.blob.size / 1e6).toFixed(1) + " MB.");
        window.lastFilm = { frames: made.frames, way: made.way, type: made.type };
      }
    } catch (error) { oops(error); }
    busy(null);
    by("film-stop").hidden = true;
    by("film-export").disabled = false;
  });

  // ---- For you ---------------------------------------------------------------
  const seen = "IntersectionObserver" in window ? new IntersectionObserver(function (rows) {
    rows.forEach(function (row) {
      const card = row.target;
      if (row.isIntersecting) card.shown = Date.now();
      else if (card.shown && !card.used && Date.now() - card.shown > 900 && row.boundingClientRect.top < 0) { card.used = true; taste.learn("passed", card.tags); showTaste(); }
    });
  }, { threshold: 0.6 }) : null;
  function idea() {
    const made = T.beatFor(taste, fresh(), 60);
    const card = make("article");
    card.className = "ms-card";
    card.tags = B.tags(made.recipe);
    card.append(make("h3", made.recipe.title), make("p", B.describe(made.recipe)), make("p", made.why));
    const row = make("div");
    row.className = "ms-row";
    const play = make("button", "Play", "primary");
    play.addEventListener("click", function () { card.used = true; useRecipe(made.recipe, { quiet: true }).catch(oops); });
    const like = make("button", "Like", "outline");
    like.addEventListener("click", function () { card.used = true; taste.learn("like", card.tags); like.disabled = true; thanks("More like this"); });
    const no = make("button", "Not for me", "outline");
    no.addEventListener("click", function () { taste.learn("dislike", card.tags); card.replaceWith(idea()); thanks("Less like this"); });
    const edit = make("button", "Open", "outline");
    edit.addEventListener("click", function () { card.used = true; (beat && beat.recipe.seed === made.recipe.seed ? Promise.resolve() : useRecipe(made.recipe, { quiet: true })).then(function () { tab("beat"); }).catch(oops); });
    row.append(play, like, no, edit);
    card.append(row);
    if (seen) seen.observe(card);
    return card;
  }
  function moreIdeas() { for (let i = 0; i < 5; i += 1) by("feed").append(idea()); }
  by("more").addEventListener("click", moreIdeas);

  // ---- My taste --------------------------------------------------------------
  function turnOn() { taste.turnOn(); showTaste(); note("On. Play, like and skip things, and Buddy will learn."); by("feed").replaceChildren(); moreIdeas(); }
  by("taste-on").addEventListener("click", turnOn);
  const nameOf = T.nameOf;
  function showTaste() {
    by("taste-offer").hidden = taste.on;
    const card = by("taste-card");
    card.replaceChildren();
    card.append(make("h2", taste.on ? taste.paused ? "Learning is paused" : "What Buddy has learned" : "Taste is off"));
    card.append(make("p", "Buddy only counts what you do on this page. It can't see Spotify, TikTok, YouTube or your other apps. Nothing leaves this device."));
    const row = make("div");
    row.className = "ms-row";
    const main = make("button", taste.on ? taste.paused ? "Start learning again" : "Pause learning" : "Learn my taste", "primary");
    main.addEventListener("click", function () { if (!taste.on) turnOn(); else { taste.pause(!taste.paused); showTaste(); } });
    row.append(main);
    if (taste.on || taste.count) { const forget = make("button", "Erase my taste", "outline"); forget.addEventListener("click", function () { taste.forget(); showTaste(); note("Erased."); }); row.append(forget); }
    card.append(row);
    const all = taste.list().slice(0, 24);
    if (taste.on && !all.length) card.append(make("p", "Nothing yet. Play a few ideas, or use the quick picks below."));
    all.forEach(function (item) {
      const line = make("div");
      line.className = "ms-card";
      line.append(make("h3", item.feeling + " " + nameOf(item.name)), make("p", "A " + item.kind + (item.why ? ". " + item.why[0].toUpperCase() + item.why.slice(1) : "") + "."));
      const edit = make("div");
      edit.className = "ms-row";
      [["More", 8], ["Less", -8], ["Remove", null]].forEach(function (b) { const button = make("button", b[0], "outline"); button.setAttribute("aria-label", b[0] + ": " + nameOf(item.name)); button.addEventListener("click", function () { taste.set(item.name, b[1]); showTaste(); }); edit.append(button); });
      line.append(edit);
      card.append(line);
    });
    by("picks").replaceChildren.apply(by("picks"), Object.keys(B.GENRES).map(function (g) { return ["style:" + g, B.GENRES[g].label]; }).concat(B.MOODS.map(function (m) { return ["mood:" + m, m]; }), Object.keys(M.STORIES).map(function (s) { return ["story:" + s, M.STORIES[s].label + " movies"]; })).map(function (p) { const button = make("button", p[1], "outline"); const on = taste.score([p[0]]) >= 4; button.setAttribute("aria-pressed", String(on)); button.addEventListener("click", function () { if (!taste.on) taste.turnOn(); if (on) taste.set(p[0], null); else taste.set(p[0], 6); showTaste(); }); return button; }));
  }

  // ---- Page ------------------------------------------------------------------
  function tab(name) {
    ["foryou", "beat", "video", "movie", "lists", "taste"].forEach(function (id) { by("tab-" + id).hidden = id !== name; document.querySelector('[data-tab="' + id + '"]').setAttribute("aria-selected", String(id === name)); });
    by("film").hidden = !film || (name !== "video" && name !== "movie") || (film.film.kind === "music video") !== (name === "video");
    if (name === "taste") showTaste();
    if (name === "lists") showLibrary();
  }
  document.querySelectorAll("[data-tab]").forEach(function (button) { button.addEventListener("click", function () { tab(button.dataset.tab); }); });
  by("beat-video").addEventListener("click", function () { tab("video"); by("video-title").scrollIntoView({ block: "center" }); });
  by("bar-play").addEventListener("click", toggle);
  by("bar-loop").addEventListener("click", function () { const at = where(); player.loop = !player.loop; by("bar-loop").setAttribute("aria-pressed", String(player.loop)); if (player.playing) { player.from = at; start(at); } });
  let sliding = false;
  by("bar-seek").addEventListener("input", function () { sliding = true; });
  by("bar-seek").addEventListener("change", function () { sliding = false; if (player.sound) start(by("bar-seek").value / 1000 * player.sound.duration); });
  function fill(id, values) { values.forEach(function (v) { const option = make("option", v[1]); option.value = v[0]; by(id).append(option); }); }
  fill("beat-style", Object.keys(B.GENRES).map(function (g) { return [g, B.GENRES[g].label]; }));
  fill("beat-mood", B.MOODS.map(function (m) { return [m, m]; }));
  fill("video-place", M.PLACES.map(function (p) { return [p, p]; }));
  ["video-look", "movie-look"].forEach(function (id) { fill(id, Object.keys(M.LOOKS).map(function (p) { return [p, p]; })); });
  fill("movie-story", Object.keys(M.STORIES).map(function (s) { return [s, M.STORIES[s].label]; }));
  (function tick() {
    if (player.sound) {
      const at = where();
      if (!sliding) by("bar-seek").value = String(at / player.sound.duration * 1000);
      if (player.playing && !player.told && at > 2) { player.told = true; taste.learn("play", player.tags); }
      if (film && player.owner === film && player.playing) { film.media.forEach(function (m) { if (m.tagName === "VIDEO" && m.paused) { m.loop = true; m.play().catch(function () {}); } }); drawFilm(at); }
    }
    requestAnimationFrame(tick);
  })();
  showBeat();
  showLibrary();
  showTaste();
  moreIdeas();
  tab("foryou");

  /** Buddy can send a request here. It fills the page in; sound starts when the person taps Play. */
  function fromBuddy(words) {
    const text = words.toLowerCase();
    taste.learn("asked", T.tagsIn(words));
    if (/\bplay ?list\b/.test(text)) { tab("lists"); by("list-make").click(); return; }
    if (/\b(movie|film|cartoon)\b/.test(text) && !/\bscore|soundtrack\b/.test(text)) { const story = T.tagsIn(words).find(function (t) { return t.indexOf("story:") === 0; }); if (story) by("movie-story").value = story.slice(6); tab("movie"); note("Tap Make my movie."); return; }
    by("beat-words").value = words.slice(0, 300);
    tab("beat");
    useRecipe(fromWords(words), { play: false }).then(function () { load(beat.sound, beat.recipe.title, B.tags(beat.recipe)); player.owner = beat; showBar(); if (/\bvideo\b/.test(text)) { tab("video"); note("The beat is ready. Add lyrics or pictures, then tap Make my music video."); } else note(artistIn(words) ? "Ready. I don't copy artists, so I used the style and mood words instead." : "Your beat is ready. Tap Play."); }).catch(oops);
  }
  try { const idea = location.hash.indexOf("#idea=") === 0 && decodeURIComponent(location.hash.slice(6)).slice(0, 1000); if (idea) fromBuddy(idea); } catch (error) { note("That link is broken. Describe your beat instead."); tab("beat"); }
})();
