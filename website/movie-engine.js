// DreamCo's own animated film maker. It plans scenes to the music and draws every frame itself.
// Everything on screen is drawn from shapes, or is the person's own picture or clip shown as it is.
(function (root) {
  const TAU = Math.PI * 2;
  const LOOKS = {
    neon: { sky: ["#12062b", "#5b1a8c"], far: "#1d0c3f", near: "#0b0418", light: "#ff4fd8", second: "#33e1ff", skin: "#8a5a44", cloth: "#ff4fd8" },
    sunset: { sky: ["#2b1055", "#ff8a5c"], far: "#5a2a5e", near: "#241033", light: "#ffd166", second: "#ff6b6b", skin: "#7a4a35", cloth: "#ffd166" },
    gold: { sky: ["#0d0b08", "#4a3512"], far: "#2a1e0c", near: "#0c0905", light: "#ffc94d", second: "#fff1c9", skin: "#6f452f", cloth: "#f5f0e1" },
    ice: { sky: ["#061a2e", "#4aa3d8"], far: "#123a5a", near: "#06121f", light: "#c8f4ff", second: "#7df0d0", skin: "#a87358", cloth: "#eaf8ff" },
    pastel: { sky: ["#ffd9e8", "#b9e3ff"], far: "#c7b6f2", near: "#7a68b8", light: "#fff6c9", second: "#ff9ec4", skin: "#b97f5f", cloth: "#ff7fb0" },
    noir: { sky: ["#050505", "#3a3a3f"], far: "#1b1b1f", near: "#070708", light: "#f4f4f4", second: "#9b9ba5", skin: "#77777d", cloth: "#d9d9dd" },
    forest: { sky: ["#0c2b2a", "#8fd18a"], far: "#1c5146", near: "#0a201c", light: "#eaffb0", second: "#ffcf6e", skin: "#8a5a44", cloth: "#f2b84b" }
  };
  const PLACES = ["city", "stage", "space", "ocean", "desert", "forest", "tunnel", "rooftop"];
  const BY_MOOD = { dark: ["neon", "noir"], confident: ["gold", "neon"], tense: ["noir", "ice"], thoughtful: ["ice", "sunset"], romantic: ["sunset", "pastel"], calm: ["ice", "forest"], uplifting: ["sunset", "forest"], joyful: ["pastel", "neon"] };
  const clamp = function (v, a, b) { return Math.max(a, Math.min(b, v)); };
  const ease = function (t) { const x = clamp(t, 0, 1); return x * x * (3 - 2 * x); };
  const hash = function (n) { const x = Math.sin(n * 127.1 + 11.7) * 43758.5453; return x - Math.floor(x); };

  function beatTimes(song) { return song.events.filter(function (e) { return e.voice === "kick"; }).map(function (e) { return e.time; }).sort(function (a, b) { return a - b; }); }

  function pickFrom(kind, values, taste, random) { return taste ? taste.choose(kind, values, random).value : values[Math.floor(random() * values.length)]; }

  /** A music video: cuts land on bar lines, faster in the hook. */
  function musicVideo(song, options) {
    const set = Object.assign({ lyrics: "", media: 0, title: song.recipe.title, artist: "" }, options);
    const random = root.DreamBeats.randomFrom("video" + song.recipe.seed + (set.version || ""));
    const look = LOOKS[set.look] ? set.look : pickFrom("look", BY_MOOD[song.recipe.mood], set.taste, random);
    const scenes = [];
    const favorite = PLACES.indexOf(set.place) !== -1 ? set.place : pickFrom("place", PLACES, set.taste, random);
    let used = [];
    let own = 0;
    song.sections.forEach(function (section) {
      const bars = Math.round((section.end - section.start) / song.bar);
      const each = section.name === "hook" ? (song.bar > 2.2 ? 1 : 2) : song.bar > 2.2 ? 2 : 4;
      for (let b = 0; b < bars; b += each) {
        const start = section.start + b * song.bar;
        const end = Math.min(section.end, start + each * song.bar);
        let place = section.name === "hook" && b % (each * 4) === 0 ? favorite : pickFrom("place", PLACES.filter(function (p) { return used.slice(-2).indexOf(p) === -1; }), set.taste, random);
        if (!scenes.length) place = favorite;
        used.push(place);
        const mine = set.media > 0 && scenes.length % 2 === 1;
        scenes.push({ start: start, end: end, part: section.name, place: place, look: look, shot: ["wide", "side", "close"][Math.floor(random() * 3)], act: section.name === "hook" ? "dance" : random() < 0.5 ? "walk" : "stand", people: section.name === "hook" ? 3 : 1, media: mine ? own++ % set.media : null, text: "" });
      }
    });
    const lines = String(set.lyrics).split(/\n+/).map(function (l) { return l.trim().slice(0, 90); }).filter(Boolean).slice(0, 200);
    const from = song.sections.find(function (s) { return s.name !== "intro"; }) || song.sections[0];
    const until = (song.sections.filter(function (s) { return s.name !== "outro"; }).pop() || from).end;
    const gap = lines.length ? Math.max(song.bar / 2, (until - from.start) / lines.length) : 0;
    const words = lines.map(function (line, i) { return { start: from.start + i * gap, end: Math.min(until, from.start + (i + 1) * gap), text: line }; }).filter(function (w) { return w.start < until - 0.2; });
    return { kind: "music video", title: String(set.title).slice(0, 60), by: String(set.artist).slice(0, 60), seconds: song.seconds, bar: song.bar, beats: beatTimes(song), scenes: scenes, words: words, seed: song.recipe.seed };
  }

  const NAMES = ["Nova", "Malik", "Zuri", "Theo", "Amara", "Jules", "Kofi", "Rae", "Dante", "Imani", "Sol", "Mika"];
  const STORIES = {
    space: { label: "Space", mood: "uplifting", look: ["neon", "ice"], places: ["rooftop", "space", "tunnel", "space", "city"], lines: [["{A} fixed radios nobody else could fix.", "One night, a radio answered back."], ["{A}: Who is this?", "Voice: Someone very far from home."], ["The signal led through a door in the sky.", "{B}: You came. Nobody ever comes."], ["The door began to close.", "{A}: Take my hand. Don't look down."], ["The radio is quiet now.", "But {A} always leaves it on."]] },
    spooky: { label: "Spooky", mood: "tense", look: ["noir", "forest"], places: ["forest", "tunnel", "forest", "tunnel", "rooftop"], lines: [["Everyone in town had the same dream.", "Only {A} woke up with muddy shoes."], ["{A}: Hello?", "The echo answered a second too early."], ["{B}: I've been walking behind you for years.", "{A}: Then why do you look so scared?"], ["Something larger was behind them both.", "{B}: Because it's been behind me."], ["In the morning, there were two sets of footprints.", "They stopped at {A}'s front door."]] },
    love: { label: "Love story", mood: "romantic", look: ["sunset", "pastel"], places: ["city", "rooftop", "ocean", "city", "rooftop"], lines: [["{A} took the same train every day.", "So did {B}. They never spoke."], ["Then the train stopped between stations.", "{B}: I guess we have time now."], ["They talked until the last stop.", "Then they stayed on and rode it back."], ["{A} moved away in the spring.", "{B}: The train is too quiet now."], ["One morning, a voice from the next seat over.", "{A}: Is this seat taken?"]] },
    comedy: { label: "Comedy", mood: "joyful", look: ["pastel", "sunset"], places: ["city", "stage", "desert", "stage", "city"], lines: [["{A} told everyone about a sold-out show.", "There was no show."], ["{B}: I bought twelve tickets.", "{A}: To what?"], ["So {A} had one day to learn anything at all.", "Juggling did not go well."], ["{A}: Ladies and gentlemen... I have nothing.", "They gave a standing ovation."], ["{B}: That was the most honest thing I ever saw.", "{A}: We're doing it again Friday."]] },
    rise: { label: "Come up", mood: "confident", look: ["gold", "neon"], places: ["city", "tunnel", "rooftop", "stage", "city"], lines: [["{A} wrote songs on the night shift.", "The mop bucket kept the beat."], ["{B}: Nobody's going to listen to that.", "{A}: You just did. Twice."], ["Forty-one doors closed.", "{A} kept a list, and kept walking."], ["Door forty-two had a stage behind it.", "{A}: This one's for the night shift."], ["{B}: Play it again.", "{A}: I told you. Twice."]] },
    quest: { label: "Adventure", mood: "uplifting", look: ["forest", "sunset"], places: ["desert", "ocean", "forest", "tunnel", "ocean"], lines: [["The map had been folded for a hundred years.", "{A} was the first to unfold it."], ["{B}: It ends in the middle of the sea.", "{A}: Then that's where we start."], ["They lost the boat. They lost the food.", "They did not lose the map."], ["The chest held one thing: another map.", "{B}: You have to be joking."], ["{A}: Look where it leads.", "It led home, by the long way."]] }
  };

  /** A short film: five scenes, original names and lines, timed so each line can be read. */
  function shortMovie(options) {
    const set = Object.assign({ seed: "film" }, options);
    const random = root.DreamBeats.randomFrom("movie" + set.seed);
    const story = STORIES[set.story] ? set.story : pickFrom("story", Object.keys(STORIES), set.taste, random);
    const s = STORIES[story];
    const a = set.hero ? String(set.hero).trim().slice(0, 24) : NAMES[Math.floor(random() * NAMES.length)];
    const others = NAMES.filter(function (n) { return n !== a; });
    const b = others[Math.floor(random() * others.length)];
    const look = LOOKS[set.look] ? set.look : pickFrom("look", s.look, set.taste, random);
    const fill = function (line) { return line.replace(/\{A\}/g, a).replace(/\{B\}/g, b); };
    const scenes = s.lines.map(function (lines, i) { return { place: s.places[i], look: look, shot: ["wide", "side", "close", "wide", "side"][i], act: ["stand", "talk", "walk", "talk", "stand"][i], people: /\{B\}|Voice/.test(lines.join()) ? 2 : 1, media: null, lines: lines.map(fill), part: "scene " + (i + 1) }; });
    return timeMovie({ kind: "short movie", story: story, title: set.title || { space: "The Open Channel", spooky: "Muddy Shoes", love: "Between Stations", comedy: "Sold Out", rise: "Door Forty-Two", quest: "The Long Way" }[story], by: "", scenes: scenes, words: [], beats: [], bar: 2, seed: String(set.seed), mood: s.mood });
  }

  const readTime = function (line) { return Math.max(2.2, 0.9 + String(line).length / 15); };
  /** Work out scene lengths again after the person edits the lines. */
  function timeMovie(film) {
    let at = 3.5;
    const words = [];
    const scenes = film.scenes.map(function (scene) {
      const start = at;
      at += 0.6;
      scene.lines.filter(function (l) { return l.trim(); }).forEach(function (line) { const long = readTime(line); words.push({ start: at, end: at + long, text: line.trim().slice(0, 140) }); at += long + 0.25; });
      at += 0.5;
      return Object.assign({}, scene, { start: start, end: at });
    });
    if (scenes.length) scenes[0].start = 0;
    return Object.assign({}, film, { scenes: scenes, words: words, seconds: at + 3 });
  }

  /** Line a film up with its music: the pulse follows the kick. */
  function score(film, song) { return Object.assign({}, film, { beats: beatTimes(song), bar: song.bar }); }

  // ---- Drawing ---------------------------------------------------------------
  function pulseAt(film, t) { let low = 0, high = film.beats.length; while (low < high) { const mid = (low + high) >> 1; if (film.beats[mid] <= t) low = mid + 1; else high = mid; } return low ? Math.exp(-(t - film.beats[low - 1]) * 7) : 0; }
  function sky(c, w, h, p) { const g = c.createLinearGradient(0, 0, 0, h); g.addColorStop(0, p.sky[0]); g.addColorStop(1, p.sky[1]); c.fillStyle = g; c.fillRect(0, 0, w, h); }
  function glow(c, x, y, r, color, strength) { const g = c.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, color); g.addColorStop(1, "rgba(0,0,0,0)"); c.save(); c.globalCompositeOperation = "lighter"; c.globalAlpha = clamp(strength, 0, 1); c.fillStyle = g; c.fillRect(x - r, y - r, r * 2, r * 2); c.restore(); }
  function hills(c, w, base, high, color, shift, seed) { c.fillStyle = color; c.beginPath(); c.moveTo(-10, base + high * 3); for (let x = -10; x <= w + 40; x += 20) c.lineTo(x, base - high * (0.5 + 0.5 * Math.sin((x + shift) / w * 5 + seed)) - high * 0.4 * Math.sin((x + shift) / w * 13 + seed * 2)); c.lineTo(w + 40, base + 4000); c.lineTo(-10, base + 4000); c.fill(); }

  function skyline(c, w, h, p, t, layer, seed, pulse) {
    const wide = w * [0.09, 0.14][layer];
    const move = t * w * [0.02, 0.055][layer];
    const first = Math.floor(move / wide);
    for (let i = first - 1; i < first + w / wide + 2; i += 1) {
      const tall = h * ([0.3, 0.42][layer] * (0.45 + 0.75 * hash(i + seed + layer * 50)));
      const x = i * wide - move;
      const top = h * 0.8 - tall;
      c.fillStyle = [p.far, p.near][layer];
      c.fillRect(x, top, wide * 0.92, h);
      const gap = wide / 5;
      for (let r = 0; r < tall / gap / 1.4; r += 1) for (let k = 0; k < 3; k += 1) if (hash(i * 31 + r * 7 + k + seed) > 0.62) { c.globalAlpha = (0.35 + 0.65 * hash(i + r * 3 + k)) * (0.6 + 0.4 * pulse); c.fillStyle = hash(i + r + k * 9) > 0.8 ? p.second : p.light; c.fillRect(x + gap * (0.75 + k * 1.25), top + gap * (0.8 + r * 1.4), gap * 0.55, gap * 0.7); }
      c.globalAlpha = 1;
    }
  }

  const DRAW = {
    city: function (c, w, h, p, t, seed, pulse) {
      sky(c, w, h, p); glow(c, w * 0.75, h * 0.24, h * 0.22, p.light, 0.75);
      skyline(c, w, h, p, t, 0, seed, pulse); skyline(c, w, h, p, t, 1, seed + 9, pulse);
      c.fillStyle = p.near; c.fillRect(0, h * 0.8, w, h * 0.2);
      for (let i = 0; i < 9; i += 1) { const x = w * (((i / 9 - t * 0.35) % 1 + 1) % 1); c.fillStyle = p.light; c.globalAlpha = 0.7; c.fillRect(x, h * 0.93, w * 0.06, h * 0.006); }
      c.globalAlpha = 1;
      for (let i = 0; i < 5; i += 1) { const x = w * (((hash(i + seed) + t * (i % 2 ? 0.24 : -0.19)) % 1 + 1) % 1); glow(c, x, h * 0.86, h * 0.05, i % 2 ? p.second : p.light, 0.8); }
    },
    rooftop: function (c, w, h, p, t, seed, pulse) {
      sky(c, w, h, p); for (let i = 0; i < 70; i += 1) { c.globalAlpha = 0.3 + 0.7 * Math.abs(Math.sin(t * 1.5 + i)); c.fillStyle = "#fff"; c.fillRect(hash(i + seed) * w, hash(i * 3 + seed) * h * 0.45, w * 0.003, w * 0.003); } c.globalAlpha = 1;
      glow(c, w * 0.25, h * 0.2, h * 0.16, p.light, 0.9); c.fillStyle = p.light; c.beginPath(); c.arc(w * 0.25, h * 0.2, h * 0.045, 0, TAU); c.fill();
      skyline(c, w, h * 1.08, p, t * 0.2, 0, seed, pulse);
      c.fillStyle = p.near; c.fillRect(0, h * 0.82, w, h); c.fillRect(w * 0.76, h * 0.62, w * 0.16, h * 0.3); c.fillStyle = p.second; c.globalAlpha = 0.35 + pulse * 0.65; c.fillRect(0, h * 0.82, w, h * 0.006); c.globalAlpha = 1;
    },
    stage: function (c, w, h, p, t, seed, pulse) {
      c.fillStyle = p.near; c.fillRect(0, 0, w, h);
      c.save(); c.globalCompositeOperation = "lighter";
      for (let i = 0; i < 6; i += 1) { const x = w * (i + 0.5) / 6; const lean = Math.sin(t * 1.3 + i * 1.7) * w * 0.28; const g = c.createLinearGradient(0, 0, 0, h * 0.85); g.addColorStop(0, i % 2 ? p.light : p.second); g.addColorStop(1, "rgba(0,0,0,0)"); c.globalAlpha = 0.2 + pulse * 0.4; c.fillStyle = g; c.beginPath(); c.moveTo(x - w * 0.012, 0); c.lineTo(x + w * 0.012, 0); c.lineTo(x + lean + w * 0.12, h * 0.85); c.lineTo(x + lean - w * 0.12, h * 0.85); c.fill(); }
      c.restore();
      const bars = 21; for (let i = 0; i < bars; i += 1) { const tall = h * (0.06 + 0.2 * Math.abs(Math.sin(t * 5 + i * 0.9)) * (0.4 + pulse)); c.fillStyle = i % 2 ? p.light : p.second; c.globalAlpha = 0.45; c.fillRect(w * (i + 0.2) / bars, h * 0.6 - tall, w / bars * 0.6, tall); }
      c.globalAlpha = 1; c.fillStyle = p.far; c.fillRect(0, h * 0.8, w, h * 0.2);
    },
    space: function (c, w, h, p, t, seed) {
      sky(c, w, h, p);
      for (let i = 0; i < 160; i += 1) { const depth = 1 - ((hash(i + seed) + t * 0.07) % 1); const a = hash(i * 2 + seed) * TAU; const d = (0.05 + hash(i * 5) * 0.6) / depth; const x = w / 2 + Math.cos(a) * d * w * 0.4; const y = h * 0.42 + Math.sin(a) * d * w * 0.4; const r = w * 0.0022 / (depth + 0.15); c.globalAlpha = clamp(1.4 - depth, 0.1, 1); c.fillStyle = i % 7 ? "#fff" : p.second; c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill(); }
      c.globalAlpha = 1; const r = h * 0.13; const x = w * 0.7, y = h * 0.26; glow(c, x, y, r * 2.2, p.light, 0.5); const g = c.createRadialGradient(x - r * 0.4, y - r * 0.4, r * 0.1, x, y, r); g.addColorStop(0, p.light); g.addColorStop(1, p.far); c.fillStyle = g; c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill();
      c.strokeStyle = p.second; c.lineWidth = r * 0.09; c.beginPath(); c.ellipse(x, y, r * 1.7, r * 0.35, -0.3, 0.15, Math.PI - 0.15); c.stroke();
      hills(c, w, h * 0.86, h * 0.02, p.near, t * w * 0.02, seed);
    },
    ocean: function (c, w, h, p, t, seed, pulse) {
      sky(c, w, h, p); glow(c, w * 0.5, h * 0.44, h * 0.3, p.light, 0.8); c.fillStyle = p.light; c.beginPath(); c.arc(w * 0.5, h * 0.44, h * 0.08, 0, TAU); c.fill();
      for (let k = 0; k < 7; k += 1) { const y = h * (0.52 + k * 0.055); c.fillStyle = k % 2 ? p.far : p.near; c.globalAlpha = 0.82; c.beginPath(); c.moveTo(0, h); for (let x = 0; x <= w; x += w / 48) c.lineTo(x, y + Math.sin(x / w * (9 - k) + t * (0.7 + k * 0.16) + k) * h * (0.006 + k * 0.0025) * (1 + pulse * 0.5)); c.lineTo(w, h); c.fill(); }
      c.globalAlpha = 0.6; for (let i = 0; i < 16; i += 1) { const y = h * (0.54 + i * 0.018); const wide = w * (0.04 + 0.09 * hash(i + Math.floor(t * 3))); c.fillStyle = p.light; c.fillRect(w * 0.5 - wide / 2, y, wide, h * 0.003); } c.globalAlpha = 1; c.fillStyle = p.near; c.fillRect(0, h * 0.86, w, h);
    },
    desert: function (c, w, h, p, t, seed) { sky(c, w, h, p); glow(c, w * 0.3, h * 0.3, h * 0.26, p.light, 0.95); c.fillStyle = p.light; c.beginPath(); c.arc(w * 0.3, h * 0.3, h * 0.06, 0, TAU); c.fill(); hills(c, w, h * 0.68, h * 0.05, p.far, t * w * 0.02, seed); hills(c, w, h * 0.78, h * 0.035, p.near, t * w * 0.06, seed + 3); c.globalAlpha = 0.25; c.fillStyle = p.light; for (let i = 0; i < 30; i += 1) c.fillRect(((hash(i) + t * 0.12) % 1) * w, h * (0.6 + hash(i * 4) * 0.35), w * 0.03, h * 0.0015); c.globalAlpha = 1; },
    forest: function (c, w, h, p, t, seed) {
      sky(c, w, h, p); glow(c, w * 0.6, h * 0.25, h * 0.3, p.light, 0.55);
      [0, 1, 2].forEach(function (layer) { const wide = w * (0.1 + layer * 0.09); const move = t * w * (0.01 + layer * 0.028); const first = Math.floor(move / wide); for (let i = first - 1; i < first + w / wide + 2; i += 1) { const x = (i + hash(i + layer * 20 + seed) * 0.6) * wide - move; const tall = h * (0.3 + layer * 0.16) * (0.7 + hash(i * 3 + layer) * 0.5); const base = h * (0.8 + layer * 0.03); c.fillStyle = [p.far, "#0f3a33", p.near][layer]; for (let k = 0; k < 4; k += 1) { const y = base - tall * (0.15 + k * 0.22); const half = wide * (0.42 - k * 0.08); c.beginPath(); c.moveTo(x, y - tall * 0.3); c.lineTo(x + half, y); c.lineTo(x - half, y); c.fill(); } c.fillRect(x - wide * 0.04, base - tall * 0.2, wide * 0.08, tall); } });
      for (let i = 0; i < 14; i += 1) glow(c, w * ((hash(i) + Math.sin(t * 0.5 + i) * 0.05 + 1) % 1), h * (0.5 + 0.3 * hash(i * 7) + Math.sin(t + i) * 0.02), h * 0.013, p.light, 0.5 + 0.5 * Math.sin(t * 2 + i * 2));
      c.fillStyle = p.near; c.fillRect(0, h * 0.85, w, h);
    },
    tunnel: function (c, w, h, p, t, seed, pulse) {
      c.fillStyle = p.near; c.fillRect(0, 0, w, h); const x = w / 2, y = h * 0.42;
      for (let i = 14; i >= 0; i -= 1) { const z = (i + 1 - (t * 1.4) % 1) / 3; const s = 1 / z; const half = Math.max(w, h) * 0.17 * s; c.strokeStyle = (i + Math.floor(t * 1.4)) % 2 ? p.light : p.second; c.globalAlpha = clamp(1.25 - z / 4.4, 0, 1) * (0.35 + pulse * 0.65); c.lineWidth = Math.max(1, w * 0.006 * s); c.strokeRect(x - half, y - half, half * 2, half * 2); }
      c.globalAlpha = 1; glow(c, x, y, h * 0.16, p.light, 0.6); c.fillStyle = p.near; c.globalAlpha = 0.75; c.fillRect(0, h * 0.84, w, h); c.globalAlpha = 1;
    }
  };

  /** A made-up person, drawn from simple shapes and moved by the beat. */
  function person(c, x, ground, tall, p, act, t, beat, id) {
    const cloth = [p.cloth, p.second, p.light][id % 3];
    const skin = ["#7a4a35", "#c58c6a", "#5a3626", "#e0b08c"][(id * 7 + 1) % 4];
    const swing = act === "walk" ? Math.sin(t * 6) : act === "dance" ? Math.sin(beat * Math.PI) : Math.sin(t * 1.4 + id) * 0.12;
    const bounce = act === "dance" ? Math.abs(Math.sin(beat * Math.PI)) * tall * 0.05 : act === "walk" ? Math.abs(Math.cos(t * 6)) * tall * 0.02 : 0;
    const hip = ground - tall * 0.46 - bounce;
    const neck = ground - tall * 0.8 - bounce;
    const lean = act === "dance" ? swing * tall * 0.06 : 0;
    const limb = function (ax, ay, bx, by, cx, cy, width, color) { c.strokeStyle = color; c.lineWidth = width; c.lineCap = "round"; c.lineJoin = "round"; c.beginPath(); c.moveTo(ax, ay); c.quadraticCurveTo(bx, by, cx, cy); c.stroke(); };
    c.save();
    c.globalAlpha = 0.35; c.fillStyle = "#000"; c.beginPath(); c.ellipse(x, ground + tall * 0.01, tall * 0.18, tall * 0.025, 0, 0, TAU); c.fill(); c.globalAlpha = 1;
    [-1, 1].forEach(function (side) { const foot = x + side * tall * 0.06 + side * swing * tall * (act === "walk" ? 0.13 : 0.06); limb(x + lean * 0.4 + side * tall * 0.045, hip, x + side * tall * 0.08 + lean, hip + tall * 0.22, foot, ground - tall * 0.02, tall * 0.075, "#1c1c26"); c.fillStyle = "#f3f3f3"; c.beginPath(); c.ellipse(foot + tall * 0.02, ground - tall * 0.008, tall * 0.045, tall * 0.02, 0, 0, TAU); c.fill(); });
    const arm = function (side) { const up = act === "dance" ? 0.5 + 0.5 * Math.sin(beat * Math.PI + (side > 0 ? 0 : 1.6) + id) : act === "talk" ? 0.32 + 0.2 * Math.sin(t * 3 + side) : 0; const hx = x + lean + side * tall * (0.17 + up * 0.08) - side * swing * tall * (act === "walk" ? 0.1 : 0); const hy = neck + tall * (0.36 - up * 0.5); limb(x + lean + side * tall * 0.1, neck + tall * 0.06, x + lean + side * tall * 0.2, neck + tall * 0.2, hx, hy, tall * 0.055, cloth); c.fillStyle = skin; c.beginPath(); c.arc(hx, hy, tall * 0.03, 0, TAU); c.fill(); };
    arm(-1);
    c.fillStyle = cloth; c.beginPath(); c.moveTo(x + lean - tall * 0.11, neck + tall * 0.05); c.quadraticCurveTo(x + lean, neck - tall * 0.02, x + lean + tall * 0.11, neck + tall * 0.05); c.lineTo(x + tall * 0.085 + lean * 0.4, hip + tall * 0.04); c.lineTo(x - tall * 0.085 + lean * 0.4, hip + tall * 0.04); c.fill();
    arm(1);
    const hx = x + lean * 1.4, hy = neck - tall * 0.07;
    c.fillStyle = skin; c.fillRect(hx - tall * 0.025, neck - tall * 0.03, tall * 0.05, tall * 0.06); c.beginPath(); c.ellipse(hx, hy, tall * 0.065, tall * 0.08, 0, 0, TAU); c.fill();
    c.fillStyle = ["#17100d", "#2b1a12", "#0f0f16"][id % 3]; c.beginPath(); c.arc(hx, hy - tall * 0.02, tall * (id % 2 ? 0.075 : 0.095), Math.PI * 1.02, TAU * 0.99); c.fill(); if (id % 2 === 0) { c.beginPath(); c.arc(hx - tall * 0.075, hy, tall * 0.035, 0, TAU); c.arc(hx + tall * 0.075, hy, tall * 0.035, 0, TAU); c.fill(); }
    const blink = Math.sin(t * 2.1 + id * 3) > 0.985; c.fillStyle = "#101014"; [-1, 1].forEach(function (side) { c.beginPath(); c.ellipse(hx + side * tall * 0.026, hy + tall * 0.008, tall * 0.008, blink ? tall * 0.001 : tall * 0.011, 0, 0, TAU); c.fill(); });
    c.strokeStyle = "#3a1712"; c.lineWidth = tall * 0.008; c.beginPath(); if (act === "talk" && Math.sin(t * 14) > 0) { c.ellipse(hx, hy + tall * 0.042, tall * 0.014, tall * 0.011, 0, 0, TAU); c.fillStyle = "#3a1712"; c.fill(); } else { c.arc(hx, hy + tall * 0.03, tall * 0.02, 0.35, Math.PI - 0.35); c.stroke(); }
    c.restore();
  }

  function own(c, w, h, media, moved) {
    const mw = media.videoWidth || media.naturalWidth || media.width;
    const mh = media.videoHeight || media.naturalHeight || media.height;
    if (!mw || !mh) return false;
    // The whole picture stays visible and in proportion. Only the frame around it is ours.
    const fit = Math.min(w / mw, h * 0.86 / mh) * (0.94 + 0.04 * moved);
    c.save(); c.shadowColor = "rgba(0,0,0,.6)"; c.shadowBlur = w * 0.03; c.drawImage(media, w / 2 - mw * fit / 2, h * 0.46 - mh * fit / 2, mw * fit, mh * fit); c.restore();
    return true;
  }

  function wrap(c, text, wide) { const lines = []; let line = ""; String(text).split(/\s+/).forEach(function (word) { const next = line ? line + " " + word : word; if (line && c.measureText(next).width > wide) { lines.push(line); line = word; } else line = next; }); if (line) lines.push(line); return lines; }
  function say(c, text, x, y, size, wide, color, back) {
    let fit = size;
    let lines;
    do { c.font = "800 " + Math.round(fit) + "px system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"; lines = wrap(c, text, wide); fit *= 0.92; } while ((lines.length > 3 || lines.some(function (l) { return c.measureText(l).width > wide; })) && fit > size * 0.4);
    const high = fit * 1.3;
    c.textAlign = "center"; c.textBaseline = "middle";
    lines.forEach(function (line, i) { const ly = y + (i - (lines.length - 1) / 2) * high; if (back) { const half = c.measureText(line).width / 2 + fit * 0.5; c.fillStyle = "rgba(0,0,0,.62)"; c.beginPath(); c.roundRect(x - half, ly - high / 2, half * 2, high, fit * 0.25); c.fill(); } else { c.lineWidth = fit * 0.16; c.strokeStyle = "rgba(0,0,0,.75)"; c.lineJoin = "round"; c.strokeText(line, x, ly); } c.fillStyle = color; c.fillText(line, x, ly); });
  }

  /** Draw one moment of the film. The same moment always looks the same. */
  function draw(c, w, h, film, time, media) {
    const t = clamp(time, 0, film.seconds);
    const at = Math.max(0, film.scenes.findIndex(function (s) { return t < s.end; }));
    const scene = t >= film.scenes[film.scenes.length - 1].end ? film.scenes[film.scenes.length - 1] : film.scenes[at];
    const p = LOOKS[scene.look] || LOOKS.neon;
    const pulse = pulseAt(film, t);
    const moved = ease((t - scene.start) / Math.max(0.1, scene.end - scene.start));
    const seed = hash(scene.start + film.seed.length) * 40;
    const beat = film.bar ? t / (film.bar / 4) : t * 2;
    const small = Math.min(w, h);
    c.save();
    const zoom = 1 + (scene.shot === "wide" ? 0.02 + moved * 0.05 : 0.09 - moved * 0.04) + pulse * 0.012;
    c.translate(w / 2, h / 2); c.scale(zoom, zoom); c.translate(-w / 2 + (scene.shot === "side" ? (moved - 0.5) * w * 0.035 : 0), -h / 2);
    (DRAW[scene.place] || DRAW.city)(c, w, h, p, t - scene.start + seed, seed, pulse);
    const mine = scene.media !== null && media && media[scene.media];
    if (!(mine && own(c, w, h, mine, moved))) {
      const size = Math.min((w > h ? 1.25 : 1) * h * (scene.shot === "close" ? 0.72 : scene.shot === "side" ? 0.52 : 0.4), w * (scene.shot === "close" ? 1.1 : 0.85));
      const ground = h * (scene.shot === "close" ? (w > h ? 1.12 : 1.02) : w > h ? 0.885 : 0.9);
      const count = scene.shot === "close" ? Math.min(2, scene.people) : scene.people;
      const order = Array.from({ length: count }, function (_, i) { return i; }).sort(function (a, b) { return Math.abs(b - (count - 1) / 2) - Math.abs(a - (count - 1) / 2); });
      order.forEach(function (i) { const back = count === 3 && i !== 1; const gap = Math.min(size * 0.46, w / (count + 0.4)); const walk = scene.act === "walk" ? (moved - 0.5) * w * 0.25 : 0; person(c, w / 2 + (i - (count - 1) / 2) * gap + walk, ground - (back ? size * 0.05 : 0), size * (back ? 0.86 : 1), p, scene.act, t + i * 0.13, beat + i * 0.5, i + Math.floor(hash(film.seed.length + film.title.length) * 4)); });
    }
    c.restore();
    // Edges darken, and cuts open with a short flash in music videos or a dip in films.
    const g = c.createRadialGradient(w / 2, h / 2, small * 0.45, w / 2, h / 2, Math.max(w, h) * 0.75); g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(1, "rgba(0,0,0,.55)"); c.fillStyle = g; c.fillRect(0, 0, w, h);
    const since = t - scene.start;
    if (film.kind === "music video") { if (since < 0.12 && at) { c.globalAlpha = (1 - since / 0.12) * 0.45; c.fillStyle = "#fff"; c.fillRect(0, 0, w, h); c.globalAlpha = 1; } }
    else { const dip = Math.max(1 - since / 0.35, 1 - (scene.end - t) / 0.35, 0); if (dip > 0 && at + 1 <= film.scenes.length) { c.globalAlpha = clamp(dip, 0, 1); c.fillStyle = "#000"; c.fillRect(0, 0, w, h); c.globalAlpha = 1; } const bar = h * (w > h ? 0.09 : 0.05); c.fillStyle = "#000"; c.fillRect(0, 0, w, bar); c.fillRect(0, h - bar, w, bar); }
    const word = film.words.find(function (x) { return t >= x.start && t < x.end; });
    if (word) { const inn = ease((t - word.start) / 0.15) * ease((word.end - t) / 0.12); c.save(); c.globalAlpha = inn; if (film.kind === "music video") say(c, word.text, w / 2, h * (mine ? 0.86 : 0.24), small * 0.085 * (1 + pulse * 0.05), w * 0.88, "#fff", false); else say(c, word.text, w / 2, h * (w > h ? 0.84 : 0.82), small * 0.055, w * 0.86, /^[^:]{1,24}:/.test(word.text) ? p.light : "#fff", true); c.restore(); }
    const intro = film.kind === "music video" ? Math.min(3, film.scenes[0].end) : 3.2;
    if (t < intro) { const a = ease(t / 0.5) * ease((intro - t) / 0.5); c.save(); c.globalAlpha = a; if (film.kind !== "music video") { c.fillStyle = "rgba(0,0,0,.45)"; c.fillRect(0, 0, w, h); } say(c, film.title, w / 2, h * 0.24, small * 0.12, w * 0.88, "#fff", false); if (film.by) say(c, film.by, w / 2, h * 0.36, small * 0.05, w * 0.85, p.light, false); c.restore(); }
    const left = film.seconds - t;
    if (film.kind !== "music video" && left < 3) { c.save(); c.globalAlpha = ease((3 - left) / 0.5); c.fillStyle = "#000"; c.fillRect(0, 0, w, h); say(c, film.ending || "The End", w / 2, h * 0.48, small * 0.1, w * 0.8, "#fff", false); c.restore(); }
    if (film.note) { c.save(); c.globalAlpha = 0.8; c.textAlign = "left"; c.textBaseline = "bottom"; c.font = "600 " + Math.round(small * 0.022) + "px system-ui, sans-serif"; c.fillStyle = "#fff"; c.fillText(film.note, w * 0.02, h * 0.985); c.restore(); }
    if (left < 0.6) { c.globalAlpha = clamp(1 - left / 0.6, 0, 1); c.fillStyle = "#000"; c.fillRect(0, 0, w, h); c.globalAlpha = 1; }
    if (t < 0.25) { c.globalAlpha = 1 - t / 0.25; c.fillStyle = "#000"; c.fillRect(0, 0, w, h); c.globalAlpha = 1; }
  }

  const tags = function (film) { const count = {}; film.scenes.forEach(function (s) { count[s.place] = (count[s.place] || 0) + 1; }); const top = Object.keys(count).sort(function (a, b) { return count[b] - count[a]; })[0]; return ["look:" + film.scenes[0].look, "place:" + top].concat(film.story ? ["story:" + film.story] : []); };

  root.DreamMovie = { LOOKS: LOOKS, PLACES: PLACES, STORIES: STORIES, musicVideo: musicVideo, shortMovie: shortMovie, timeMovie: timeMovie, score: score, draw: draw, tags: tags };
})(typeof globalThis !== "undefined" ? globalThis : this);
