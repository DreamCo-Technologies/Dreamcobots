import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
for (const file of ["beat-engine", "taste", "movie-engine", "mp4-writer"]) await import(`../website/${file}.js`);
const { DreamBeats: B, DreamTaste: T, DreamMovie: M, DreamMp4: P } = globalThis;
const box = () => { const kept = {}; return { kept, getItem: (k) => kept[k] ?? null, setItem: (k, v) => { kept[k] = v; }, removeItem: (k) => { delete kept[k]; } }; };
const read = (name) => readFileSync(new URL(`../website/${name}`, import.meta.url), "utf8");
const power = (bus) => Math.sqrt(bus[0].reduce((n, v) => n + v * v, 0) / bus[0].length);

test("every style renders cleanly at streaming loudness", () => {
  for (const genre of Object.keys(B.GENRES)) {
    const beat = B.render(B.recipe({ genre, seed: "clean", seconds: 14 }));
    const m = beat.measured;
    assert.equal(m.clipped, 0, genre);
    assert.ok(m.peak_db <= -0.9, `${genre} peak ${m.peak_db}`);
    assert.ok(Math.abs(m.loudness + 14) <= 0.6, `${genre} loudness ${m.loudness}`);
    assert.ok(Math.abs(m.offset) < 0.003, genre);
    assert.ok(beat.left.every(Number.isFinite), genre);
    const [low, high] = B.GENRES[genre].bpm;
    assert.ok(beat.song.recipe.bpm >= low && beat.song.recipe.bpm <= high, genre);
  }
});

test("the drums land on the tempo and the notes are in the key", () => {
  for (const genre of ["trap", "house", "gospel", "lofi"]) {
    const { song, stems } = B.render(B.recipe({ genre, seed: "grid", seconds: 16 }));
    const sixteenth = 240 / song.recipe.bpm / 16;
    for (const hit of song.events.filter((e) => e.voice === "kick")) {
      const step = hit.time / sixteenth;
      assert.ok(step - Math.floor(step + 1e-6) < 0.36, "kick off the grid");
      const at = Math.round(hit.time * B.RATE);
      let top = 0;
      for (let i = at; i < at + 2400 && i < stems.drums[0].length; i += 1) top = Math.max(top, Math.abs(stems.drums[0][i]));
      assert.ok(top > 0.05, `${genre} has no sound where a kick was written`);
    }
    const scale = { minor: [0, 2, 3, 5, 7, 8, 10], major: [0, 2, 4, 5, 7, 9, 11], dorian: [0, 2, 3, 5, 7, 9, 10] }[song.recipe.mode];
    const tuned = song.events.filter((e) => e.part === "chords" || e.part === "melody");
    assert.ok(tuned.length > 10);
    for (const e of tuned) assert.ok(scale.includes((((e.note - song.recipe.root) % 12) + 12) % 12), `${genre} note ${e.note}`);
  }
});

test("the same recipe repeats exactly and a new seed is a different beat", () => {
  const make = (seed) => B.render(B.recipe({ genre: "drill", seed, seconds: 10 })).left;
  const one = make("a");
  assert.deepEqual(one, make("a"));
  const notes = (seed) => JSON.stringify(B.compose({ genre: "drill", seed, root: 0, bpm: 140, seconds: 20 }).events.filter((e) => e.part === "melody").map((e) => [Math.round(e.time * 10), e.note]));
  assert.equal(new Set(["a", "b", "c", "d", "e", "f", "g", "h"].map(notes)).size, 8);
});

test("asking for a change changes the sound that way", () => {
  const start = B.recipe({ genre: "boombap", seed: "change", seconds: 12 });
  const plain = B.render(start);
  const share = (beat, part) => power(beat.stems[part]) / power(beat.stems.chords);
  const hard = B.adjust(start, "harder drums and more bass");
  assert.deepEqual(hard.did, ["Harder drums", "More bass"]);
  const changed = B.render(hard.recipe);
  assert.ok(share(changed, "drums") > share(plain, "drums") * 1.3);
  assert.ok(share(changed, "bass") > share(plain, "bass") * 1.3);
  assert.equal(power(B.render(B.adjust(start, "no melody").recipe).stems.melody), 0);
  assert.ok(B.adjust(start, "slower").recipe.bpm < start.bpm);
  assert.equal(B.adjust(start, "make it gospel, 90 bpm, 2 minutes, call it Sunday").recipe.title, "Sunday");
  assert.deepEqual(B.adjust(start, "purple elephants").did, []);
});

test("muting a part and adding a voice keep a clean master", () => {
  const recipe = B.recipe({ genre: "trap", seed: "voice", seconds: 10 });
  const beat = B.render(recipe, { mute: ["melody"] });
  assert.equal(beat.measured.clipped, 0);
  const voice = Float32Array.from({ length: B.RATE * 4 }, (_, i) => Math.sin(i * 0.03) * 0.4 * (Math.floor(i / 12000) % 2));
  const mixed = B.addVoice(beat, voice, { start: 2 });
  assert.equal(mixed.measured.clipped, 0);
  assert.ok(mixed.measured.peak_db <= -0.9);
  const strength = (side, from) => { let n = 0; for (let i = from; i < from + 24000; i += 1) n += side[i] * Math.sin((i - 2 * B.RATE) * 0.03); return Math.abs(n); };
  assert.ok(strength(mixed.left, 2.25 * B.RATE) > strength(beat.left, 2.25 * B.RATE) * 3);
});

test("WAV files are real 24-bit 48 kHz stereo, and the parts line up", () => {
  const beat = B.render(B.recipe({ genre: "pop", seed: "wav", seconds: 10 }));
  const files = B.stemFiles(beat);
  assert.equal(files.length, 5);
  for (const bytes of [B.wav(beat.left, beat.right), ...files.map((f) => f.bytes)]) {
    const view = new DataView(bytes.buffer);
    assert.deepEqual([view.getUint16(22, true), view.getUint32(24, true), view.getUint16(34, true), view.getUint32(40, true)], [2, 48000, 24, beat.left.length * 6]);
  }
});

test("taste is off until asked, counts only this page, and can be erased", () => {
  const storage = box();
  const taste = T.open(storage);
  assert.equal(taste.learn("like", ["style:trap"]), false);
  assert.deepEqual(storage.kept, {});
  taste.turnOn();
  taste.learn("like", ["style:trap", "https://spy.example", "style:<img>"]);
  assert.deepEqual(taste.list().map((t) => t.name), ["style:trap"]);
  assert.match(taste.list()[0].why, /you liked it once/);
  assert.equal(T.open(storage).score(["style:trap"]), 3);
  taste.pause(true);
  assert.equal(taste.learn("like", ["style:drill"]), false);
  taste.set("style:trap", -8);
  taste.pause(false);
  taste.learn("like", ["style:trap"]);
  assert.equal(taste.score(["style:trap"]), -8);
  taste.forget();
  assert.deepEqual(storage.kept, {});
  assert.equal(taste.on, false);
  for (const bad of ["{", "null", '{"v":1}', '{"v":9,"tags":{}}']) assert.equal(T.open({ getItem: () => bad, setItem() {}, removeItem() {} }).on, false);
});

test("listeners with different tastes end up with different music", () => {
  const listener = (loves, seed) => {
    const taste = T.open(box());
    taste.turnOn();
    const heard = [];
    for (let i = 0; i < 160; i += 1) {
      const { recipe } = T.beatFor(taste, `${seed}${i}`, 60);
      const tags = B.tags(recipe);
      heard.push(recipe);
      if (loves(recipe)) { taste.learn("finish", tags); taste.learn("like", tags); } else taste.learn("skip", tags);
    }
    return { taste, untaught: Array.from({ length: 200 }, (_, i) => T.beatFor(T.open(box()), `${seed}u${i}`, 60).recipe).filter(loves).length / 200, late: heard.slice(-60).filter(loves).length / 60, styles: new Set(heard.slice(-60).map((r) => r.genre)).size };
  };
  const church = listener((r) => r.genre === "gospel" || r.genre === "rnb", "a");
  const street = listener((r) => r.genre === "trap" || r.genre === "drill", "b");
  for (const who of [church, street]) {
    assert.ok(who.late > 0.55, `late ${who.late}`);
    assert.ok(who.late > who.untaught * 2.5, `untaught ${who.untaught} late ${who.late}`);
    assert.ok(who.styles >= 4, "it stopped trying new things");
  }
  const speed = (taste, seed) => Array.from({ length: 60 }, (_, i) => T.beatFor(taste, seed + i, 30).recipe.bpm).reduce((a, b) => a + b) / 60;
  assert.ok(speed(street.taste, "z") > speed(church.taste, "z") + 20);
});

test("playlists follow taste, explain themselves and include something new", () => {
  const taste = T.open(box());
  taste.turnOn();
  taste.set("style:gospel", 8);
  taste.set("style:trap", -8);
  const items = ["gospel", "trap", "gospel", "house", "gospel", "lofi", "gospel", "trap", "rnb", "gospel"].map((g, i) => ({ id: i, title: g + i, kind: "beat", tags: [`style:${g}`] }));
  const list = T.playlist(items, taste, "s", 8);
  const styles = list.map((r) => r.tags[0]);
  assert.equal(styles[0], "style:gospel");
  assert.ok(list.some((r) => r.why === "New for you"));
  assert.ok(list.some((r) => r.why === "You like Gospel"));
  assert.ok(!styles.includes("style:trap"));
  for (let i = 2; i < 6; i += 1) assert.ok(new Set(styles.slice(i - 2, i + 1)).size > 1, styles.join());
  assert.equal(new Set(list.map((r) => r.item.id)).size, 8);
});

test("music videos cut on the bar and cover the whole song", () => {
  const { song } = B.render(B.recipe({ genre: "trap", seed: "cut", seconds: 40 }));
  const film = M.musicVideo(song, { lyrics: "line one\nline two\n\nline three", media: 2, artist: "Me" });
  assert.equal(film.scenes[0].start, 0);
  assert.ok(Math.abs(film.scenes.at(-1).end - song.seconds) < 1e-6);
  film.scenes.forEach((s, i) => {
    if (i) assert.ok(Math.abs(s.start - film.scenes[i - 1].end) < 1e-9);
    const bars = s.start / song.bar;
    assert.ok(Math.abs(bars - Math.round(bars)) < 1e-6);
  });
  assert.deepEqual(film.words.map((w) => w.text), ["line one", "line two", "line three"]);
  assert.ok(film.scenes.some((s) => s.media === 0) && film.scenes.some((s) => s.media === null));
});

test("short movies give every line time to be read, and edits re-time them", () => {
  for (const story of Object.keys(M.STORIES)) {
    const film = M.shortMovie({ seed: "x", story, hero: "Bee" });
    assert.equal(film.scenes.length, 5);
    assert.ok(film.words.some((w) => w.text.includes("Bee")), story);
    assert.ok(!film.words.some((w) => /[{}]/.test(w.text)), story);
    for (const w of film.words) assert.ok(w.text.length / (w.end - w.start) < 17, w.text);
  }
  const film = M.shortMovie({ seed: "x", story: "rise" });
  film.scenes[0].lines = ["One much longer line that needs quite a bit more time on the screen than the others did."];
  const again = M.timeMovie(film);
  assert.equal(again.words[0].text, film.scenes[0].lines[0]);
  assert.ok(again.seconds > 25);
});

test("the video file is laid out so players can find every frame", () => {
  const sample = (n, duration, key) => ({ data: new Uint8Array(n).fill(n), duration, key });
  const video = { width: 1080, height: 1920, config: Uint8Array.of(1, 100, 0, 40), samples: Array.from({ length: 65 }, (_, i) => sample(10 + (i % 5), 3000, i % 60 === 0)) };
  const audio = { codec: "aac", config: Uint8Array.of(0x11, 0x90), rate: 48000, bitrate: 192000, samples: Array.from({ length: 101 }, () => sample(7, 1024)) };
  const file = Buffer.concat(P.write(video, audio).map((p) => Buffer.from(p)));
  assert.equal(file.toString("latin1", 4, 8), "ftyp");
  const find = (name, from = 0) => file.indexOf(name, from, "latin1");
  const stco = find("stco") + 4;
  const first = file.readUInt32BE(stco + 8);
  assert.equal(file[first], 10);
  const second = find("stco", stco) + 4;
  assert.equal(file[file.readUInt32BE(second + 8)], 7);
  assert.equal(file.length - (find("mdat") + 4), video.samples.concat(audio.samples).reduce((n, s) => n + s.data.length, 0));
});

test("the page is honest, connected and in the menu", () => {
  const page = read("my-studio.html");
  for (const script of ["beat-engine.js", "taste.js", "movie-engine.js", "mp4-writer.js", "film-export.js", "my-studio.js"]) assert.ok(page.includes(`src="${script}"`), script);
  assert.match(page, /can't see Spotify, TikTok, YouTube/);
  assert.match(page, /not camera footage/);
  assert.ok(read("nav.js").includes("'my-studio.html'"));
  assert.ok(read("service-worker.js").includes("'./beat-worker.js'"));
  const code = read("my-studio.js") + read("taste.js");
  assert.ok(!/fetch\(|XMLHttpRequest|sendBeacon|WebSocket|innerHTML/.test(code), "the studio must not send anything out or inject markup");
});

test("Buddy chat sends the right requests to the studio", () => {
  const source = read("buddy.js").match(/const studio = objective\.match\((\/.*\/i)\);\n\s+if \(studio && !(\/.*?\/i)\.test/);
  const ask = Function(`return (t) => { const m = t.match(${source[1]}); return m && !${source[2]}.test(t) ? m[1].toLowerCase() : null; }`)();
  assert.equal(ask("Buddy, make me a dark trap beat"), "beat");
  assert.equal(ask("can you make a music video for my song"), "music video");
  assert.equal(ask("create a short spooky movie"), "movie");
  assert.equal(ask("make me a playlist for the gym"), "playlist");
  for (const no of ["build me a movie ticket website", "write lyrics for a song", "what beat is this", "make a space game", "give me a list of movies"]) assert.equal(ask(no), null, no);
});
