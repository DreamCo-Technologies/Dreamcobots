// DreamCo's own beat engine. Every sound is computed here: no samples, no model, no internet.
// The same recipe always gives the same beat, so a saved beat is only a few words of data.
(function (root) {
  const RATE = 48000;
  const PARTS = ["drums", "percussion", "bass", "chords", "melody"];
  const NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
  const SCALES = { minor: [0, 2, 3, 5, 7, 8, 10], major: [0, 2, 4, 5, 7, 9, 11], dorian: [0, 2, 3, 5, 7, 9, 10] };
  const MOVES = {
    minor: [[0, 5, 2, 6], [0, 3, 5, 4], [0, 6, 5, 6], [0, 5, 3, 4], [0, 2, 6, 3]],
    major: [[0, 4, 5, 3], [0, 5, 3, 4], [3, 4, 2, 5], [1, 4, 0, 5], [0, 2, 3, 4]],
    dorian: [[0, 3, 0, 4], [0, 6, 3, 0], [1, 4, 0, 0], [0, 2, 3, 6]]
  };
  // Patterns are 16 steps to a bar: x is a hit, o a softer hit.
  const GENRES = {
    trap: { label: "Trap", bpm: [130, 150], modes: ["minor"], swing: 0, half: true, kick: ["x.....x...x.....", "x..x......x..x..", "x......x..x....."], snare: ["........x......."], hat: ["x.x.x.x.x.x.x.x."], rolls: 0.6, perc: [], bass: "slide", keys: "pad", lead: ["bell", "pluck"], seventh: false, dust: 0, energy: 0.75, moods: ["dark", "confident"] },
    drill: { label: "Drill", bpm: [138, 146], modes: ["minor"], swing: 0, half: true, kick: ["x.....x....x....", "x..x.....x......"], snare: ["........x.......", "........x.....x."], hat: ["x..x..x.x..x..x."], rolls: 0.45, perc: ["...o......o....."], bass: "slide", keys: "strings", lead: ["piano", "bell"], seventh: false, dust: 0, energy: 0.85, moods: ["dark", "tense"] },
    boombap: { label: "Boom bap", bpm: [84, 96], modes: ["minor", "dorian"], swing: 0.3, kick: ["x......xx.x.....", "x.x.....x.x....."], snare: ["....x.......x..."], hat: ["x.x.x.x.x.x.x.x."], rolls: 0, perc: [], bass: "finger", keys: "electric", lead: ["piano", "pluck"], seventh: true, dust: 0.35, energy: 0.55, moods: ["confident", "thoughtful"] },
    rnb: { label: "R&B", bpm: [64, 78], modes: ["dorian", "major", "minor"], swing: 0.18, kick: ["x.....x...x.....", "x..x....x......."], snare: ["....x.......x..."], hat: ["x.xxx.x.x.xxx.x."], rolls: 0.2, perc: ["......o.......o."], bass: "sub", keys: "electric", lead: ["bell", "pluck"], seventh: true, dust: 0, energy: 0.35, moods: ["romantic", "calm"] },
    gospel: { label: "Gospel", bpm: [72, 104], modes: ["major"], swing: 0.22, kick: ["x.......x.x.....", "x..x....x..x...."], snare: ["....x.......x..."], hat: ["x.x.x.x.x.x.x.x."], rolls: 0, perc: ["....x.......x..."], bass: "walk", keys: "organ", lead: ["piano"], seventh: true, dust: 0, energy: 0.6, moods: ["uplifting", "joyful"] },
    house: { label: "House", bpm: [120, 127], modes: ["minor", "major"], swing: 0.06, kick: ["x...x...x...x..."], snare: ["....x.......x..."], hat: ["..x...x...x...x."], rolls: 0, perc: ["x.o.x.o.x.o.x.o.", ".o.x..o..o.x..o."], bass: "offbeat", keys: "stab", lead: ["pluck", "organ"], seventh: true, dust: 0, energy: 0.8, moods: ["joyful", "confident"] },
    afrobeats: { label: "Afrobeats", bpm: [100, 112], modes: ["major", "minor"], swing: 0.12, kick: ["x.....x.x.....x.", "x...x..x....x..."], snare: ["...x..x....x..x.", "...x......x....."], hat: ["x.xxx.xxx.xxx.xx"], rolls: 0, perc: ["x..x..x...x.x...", "x..x...x..x.x..."], bass: "bounce", keys: "electric", lead: ["pluck"], seventh: false, dust: 0, energy: 0.65, moods: ["joyful", "romantic"] },
    amapiano: { label: "Amapiano", bpm: [110, 115], modes: ["minor", "dorian"], swing: 0.1, kick: ["x...x...x...x..."], snare: ["......o.....o..."], hat: ["xxxxxxxxxxxxxxxx"], rolls: 0, perc: ["...x..x...x..x.."], bass: "log", keys: "electric", lead: ["piano", "pluck"], seventh: true, dust: 0, energy: 0.6, moods: ["calm", "confident"] },
    reggaeton: { label: "Reggaeton", bpm: [88, 98], modes: ["minor"], swing: 0, kick: ["x...x...x...x..."], snare: ["...x..x....x..x."], hat: ["x.x.x.x.x.x.x.x."], rolls: 0, perc: ["..o...o...o...o."], bass: "sub", keys: "pad", lead: ["pluck", "bell"], seventh: false, dust: 0, energy: 0.75, moods: ["confident", "romantic"] },
    lofi: { label: "Lo-fi", bpm: [70, 84], modes: ["dorian", "major", "minor"], swing: 0.34, kick: ["x......x..x.....", "x.........x....."], snare: ["....x.......x..."], hat: ["x.x.x.x.x.x.x.x."], rolls: 0, perc: [], bass: "finger", keys: "electric", lead: ["bell", "piano"], seventh: true, dust: 0.8, energy: 0.2, moods: ["calm", "thoughtful"] },
    pop: { label: "Pop", bpm: [100, 124], modes: ["major", "minor"], swing: 0, kick: ["x...x...x...x...", "x.....x.x......."], snare: ["....x.......x..."], hat: ["x.x.x.x.x.x.x.x."], rolls: 0.1, perc: [], bass: "drive", keys: "pad", lead: ["pluck", "bell"], seventh: false, dust: 0, energy: 0.7, moods: ["joyful", "uplifting"] },
    cinematic: { label: "Film score", bpm: [72, 100], modes: ["minor", "major"], swing: 0, kick: ["x.......x......."], snare: ["............o..."], hat: ["................"], rolls: 0, perc: ["x..x..x.x..x..x."], bass: "drive", keys: "strings", lead: ["piano", "bell"], seventh: false, dust: 0, energy: 0.5, moods: ["tense", "uplifting"] }
  };
  const MOODS = ["dark", "confident", "tense", "thoughtful", "romantic", "calm", "uplifting", "joyful"];
  const BRIGHT = { uplifting: 1, joyful: 1, romantic: 0, calm: 0, confident: 0, thoughtful: -0.5, tense: -1, dark: -1 };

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
  const pick = function (random, list) { return list[Math.floor(random() * list.length)]; };
  const clamp = function (value, low, high) { return Math.max(low, Math.min(high, value)); };

  const FIRST = { dark: ["Midnight", "Black Glass", "Cold", "Shadow"], confident: ["Gold", "Front Row", "Crown", "Heavy"], tense: ["Red Light", "Countdown", "Wire", "Last Exit"], thoughtful: ["Paper", "Slow", "Window", "Late"], romantic: ["Velvet", "Close", "Candle", "Honey"], calm: ["Cloud", "Quiet", "Blue", "Drift"], uplifting: ["Sunrise", "Higher", "Open Sky", "New"], joyful: ["Summer", "Bright", "Block Party", "Neon"] };
  const LAST = ["Avenue", "Motion", "Signal", "Season", "Letters", "Engine", "Weather", "Rooftop", "Frequency", "Mileage", "Harbor", "Static"];

  /** A recipe is everything needed to make a beat again. Anything left out is chosen from the seed. */
  function recipe(options) {
    const set = options || {};
    const seed = String(set.seed || "dreamco");
    const random = randomFrom("recipe" + seed + (set.genre || ""));
    const genre = GENRES[set.genre] ? set.genre : pick(random, Object.keys(GENRES));
    const g = GENRES[genre];
    const mood = MOODS.indexOf(set.mood) !== -1 ? set.mood : pick(random, g.moods);
    const wanted = BRIGHT[mood] > 0 ? "major" : BRIGHT[mood] < 0 ? "minor" : null;
    const mode = SCALES[set.mode] ? set.mode : wanted && g.modes.indexOf(wanted) !== -1 ? wanted : pick(random, g.modes);
    const energy = clamp(Number.isFinite(set.energy) ? set.energy : g.energy + (random() - 0.5) * 0.2, 0, 1);
    const natural = Math.round(g.bpm[0] + (g.bpm[1] - g.bpm[0]) * random());
    return {
      v: 1, seed: seed, genre: genre, mood: mood, mode: mode, energy: Math.round(energy * 100) / 100,
      bpm: clamp(Math.round(Number.isFinite(set.bpm) ? set.bpm : natural), 55, 180),
      root: Number.isInteger(set.root) ? ((set.root % 12) + 12) % 12 : Math.floor(random() * 12),
      drums: clamp(Number.isFinite(set.drums) ? set.drums : 1, 0, 2), bass: clamp(Number.isFinite(set.bass) ? set.bass : 1, 0, 2),
      chords: clamp(Number.isFinite(set.chords) ? set.chords : 1, 0, 2), melody: clamp(Number.isFinite(set.melody) ? set.melody : 1, 0, 2),
      bright: clamp(Number.isFinite(set.bright) ? set.bright : 0.5 + BRIGHT[mood] * 0.18, 0, 1),
      seconds: clamp(Math.round(Number.isFinite(set.seconds) ? set.seconds : 60), 10, 240),
      title: String(set.title || pick(random, FIRST[mood]) + " " + pick(random, LAST)).slice(0, 60)
    };
  }

  /** "harder drums", "slower", "more bass" ... Returns the changed recipe and what was understood. */
  function adjust(before, words) {
    const text = " " + String(words).toLowerCase() + " ";
    const next = Object.assign({}, before);
    const did = [];
    const change = function (test, key, amount, note, low, high) { if (test.test(text)) { next[key] = Math.round(clamp(before[key] + amount, low === undefined ? 0 : low, high === undefined ? 2 : high) * 100) / 100; did.push(note); } };
    change(/\b(harder|louder|bigger|more|heavier|stronger)\b[^,.;]{0,14}\b(drums?|kick|snare|beat)/, "drums", 0.45, "Harder drums");
    change(/\b(softer|quieter|less|lighter|fewer)\b[^,.;]{0,14}\b(drums?|kick|snare|beat)/, "drums", -0.45, "Softer drums");
    change(/\b(more|bigger|louder|deeper|heavier|harder)\b[^,.;]{0,10}\b(bass|808s?|low end)/, "bass", 0.45, "More bass");
    change(/\b(less|softer|quieter|lighter)\b[^,.;]{0,10}\b(bass|808s?|low end)/, "bass", -0.45, "Less bass");
    change(/\b(more|louder|stronger)\b[^,.;]{0,10}\b(melody|lead|tune)/, "melody", 0.5, "Louder melody");
    change(/\b(less|softer|quieter)\b[^,.;]{0,10}\b(melody|lead|tune)/, "melody", -0.5, "Softer melody");
    [["melody", /\b(no|without|remove the|drop the) (melody|lead|tune)/], ["drums", /\b(no|without|remove the|drop the) drums?/], ["bass", /\b(no|without|remove the|drop the) (bass|808)/], ["chords", /\b(no|without|remove the|drop the) (chords?|keys|piano|pads?)/]].forEach(function (row) { if (row[1].test(text)) { next[row[0]] = 0; did.push("No " + row[0]); } });
    change(/\b(faster|speed (it )?up|quicker)\b/, "bpm", Math.round(before.bpm * 0.08), "Faster", 55, 180);
    change(/\b(slower|slow (it )?down)\b/, "bpm", -Math.round(before.bpm * 0.08), "Slower", 55, 180);
    const exact = text.match(/\b(\d{2,3})\s*bpm\b/);
    if (exact) { next.bpm = clamp(Number(exact[1]), 55, 180); did.push(next.bpm + " beats a minute"); }
    change(/\b(more energy|hype|hyper)\b|\b(harder|bigger)\b(?![^,.;]{0,14}\b(drums?|kick|snare|beat|bass|808s?))/, "energy", 0.2, "More energy", 0, 1);
    change(/\b(chill(er)?|calmer|relax(ed|ing)?|less energy|mellow)\b/, "energy", -0.25, "Calmer", 0, 1);
    change(/\b(brighter|sharper|crisper)\b/, "bright", 0.25, "Brighter", 0, 1);
    change(/\b(warmer|smoother)\b/, "bright", -0.25, "Warmer", 0, 1);
    const moods = [[/\b(darker|dark|sinister|menacing)\b/, "dark"], [/\b(happier|happy|joyful|fun|party)\b/, "joyful"], [/\b(sad(der)?|thoughtful|deep(er)? feeling|reflective)\b/, "thoughtful"], [/\b(romantic|love|sexy|sensual)\b/, "romantic"], [/\b(uplifting|inspiring|hopeful|praise)\b/, "uplifting"], [/\b(tense|suspense|scary|spooky)\b/, "tense"], [/\b(confident|swagger|boss)\b/, "confident"], [/\b(calm|peaceful|sleepy)\b/, "calm"]];
    const mood = moods.find(function (row) { return row[0].test(text); });
    if (mood && mood[1] !== before.mood) {
      next.mood = mood[1];
      if (BRIGHT[mood[1]] > 0) next.mode = "major";
      if (BRIGHT[mood[1]] < 0) next.mode = "minor";
      did.push("Mood: " + mood[1]);
    }
    const genre = genreIn(text);
    if (genre && genre !== before.genre) { const g = GENRES[genre]; next.genre = genre; if (!exact) next.bpm = Math.round((g.bpm[0] + g.bpm[1]) / 2); did.push("Style: " + g.label); }
    if (/\b(different|another|new|change the) (melody|tune|one|version|beat)\b|\btry again\b/.test(text)) { next.seed = before.seed + "'"; did.push("New notes"); }
    const long = text.match(/\b(\d+(?:\.\d+)?)\s*(seconds?|secs?|minutes?|mins?)\b/);
    if (long) { next.seconds = clamp(Math.round(Number(long[1]) * (long[2][0] === "m" ? 60 : 1)), 10, 240); did.push(next.seconds + " seconds long"); }
    const called = String(words).match(/\b(?:called|named|call it|name it)\s+["“]?([^"”.,!?\n]{1,50})/i);
    if (called) { next.title = called[1].trim(); did.push("Title: " + next.title); }
    return { recipe: next, did: did };
  }

  function genreIn(words) {
    const text = String(words).toLowerCase();
    const names = [["drill", /\bdrill\b/], ["trap", /\btrap\b/], ["boombap", /\bboom.?bap\b|\bold.?school\b|\bhip.?hop\b|\brap\b/], ["rnb", /\br\s?(&|and|n)\s?b\b|\brnb\b|\bsoul\b|\bslow jam\b/], ["gospel", /\bgospel\b|\bchurch\b|\bworship\b|\bpraise\b/], ["house", /\bhouse (music|beat|track)\b|\bhouse\b|\bedm\b|\bdance\b|\bclub\b/], ["amapiano", /\bamapiano\b/], ["afrobeats", /\bafro.?(beats?|pop)?\b/], ["reggaeton", /\breggaeton\b|\bdembow\b|\blatin\b/], ["lofi", /\blo.?fi\b|\bstudy\b|\bsleep\b/], ["cinematic", /\bcinematic\b|\bfilm\b|\bmovie\b|\borchestra|\bepic\b|\bscore\b/], ["pop", /\bpop\b/]];
    const hit = names.find(function (row) { return row[1].test(text); });
    return hit ? hit[0] : null;
  }

  // ---- Sound building blocks -------------------------------------------------
  const TABLE = new Float32Array(8193);
  for (let i = 0; i <= 8192; i += 1) TABLE[i] = Math.sin(i / 8192 * Math.PI * 2);
  /** Sine of a phase counted in whole turns. */
  function wave(turns) { const at = (turns - Math.floor(turns)) * 8192; const i = at | 0; return TABLE[i] + (TABLE[i + 1] - TABLE[i]) * (at - i); }
  const hertz = function (note) { return 440 * Math.pow(2, (note - 69) / 12); };
  const room = function (seconds) { return new Float32Array(Math.max(1, Math.round(seconds * RATE))); };

  /** Standard two-pole filter, run in place. */
  function filter(data, kind, freq, q) {
    const w = 2 * Math.PI * Math.min(freq, RATE * 0.45) / RATE;
    const alpha = Math.sin(w) / (2 * (q || 0.707));
    const cos = Math.cos(w);
    const a0 = 1 + alpha;
    let b;
    if (kind === "low") b = [(1 - cos) / 2, 1 - cos, (1 - cos) / 2];
    else if (kind === "high") b = [(1 + cos) / 2, -(1 + cos), (1 + cos) / 2];
    else b = [alpha, 0, -alpha];
    return biquad(data, b.map(function (x) { return x / a0; }), [-2 * cos / a0, (1 - alpha) / a0]);
  }
  function biquad(data, b, a) {
    let x1 = 0, x2 = 0, y1 = 0, y2 = 0;
    for (let i = 0; i < data.length; i += 1) { const x = data[i]; const y = b[0] * x + b[1] * x1 + b[2] * x2 - a[0] * y1 - a[1] * y2; x2 = x1; x1 = x; y2 = y1; y1 = y; data[i] = y; }
    return data;
  }
  function fade(data, seconds) { const n = Math.min(data.length, Math.round((seconds || 0.004) * RATE)); for (let i = 0; i < n; i += 1) data[data.length - 1 - i] *= i / n; return data; }
  function noise(seconds, random, decay) { const out = room(seconds); for (let i = 0; i < out.length; i += 1) out[i] = (random() * 2 - 1) * Math.exp(-i / RATE / decay); return out; }

  const HITS = {
    kick: function (random, r) { const out = room(0.42); let p = 0; const low = 44 + random() * 8; const punch = 110 + r.drums * 45; for (let i = 0; i < out.length; i += 1) { const t = i / RATE; p += (low + punch * Math.exp(-t * 34)) / RATE; out[i] = Math.tanh(wave(p) * (1.3 + r.drums * 0.5)) * Math.exp(-t * 8.5) + (random() * 2 - 1) * Math.exp(-t * 420) * 0.25; } return fade(out, 0.03); },
    snare: function (random, r) { const body = noise(0.28, random, 0.075); filter(body, "high", 900 + r.bright * 700); filter(body, "low", 7000 + r.bright * 6000); let p = 0; for (let i = 0; i < body.length; i += 1) { const t = i / RATE; p += (185 + 70 * Math.exp(-t * 60)) / RATE; body[i] = body[i] * 0.95 + wave(p) * Math.exp(-t * 26) * 0.55; } return fade(body, 0.02); },
    clap: function (random) { const out = room(0.3); [0, 0.011, 0.023, 0.034].forEach(function (at, n) { const burst = noise(n === 3 ? 0.22 : 0.012, random, n === 3 ? 0.06 : 0.008); const s = Math.round(at * RATE); for (let i = 0; i < burst.length && s + i < out.length; i += 1) out[s + i] += burst[i]; }); filter(out, "band", 1500, 0.8); for (let i = 0; i < out.length; i += 1) out[i] *= 1.9; return fade(out, 0.02); },
    hat: function (random, r) { return fade(filter(noise(0.07, random, 0.014 + r.bright * 0.008), "high", 7200), 0.006); },
    open: function (random) { return fade(filter(noise(0.34, random, 0.1), "high", 6400), 0.03); },
    crash: function (random) { return fade(filter(noise(1.8, random, 0.5), "high", 4200), 0.2); },
    shaker: function (random) { const out = noise(0.09, random, 0.03); for (let i = 0; i < 480; i += 1) out[i] *= i / 480; return fade(filter(out, "band", 5600, 0.9), 0.01); },
    rim: function () { const out = room(0.08); for (let i = 0; i < out.length; i += 1) { const t = i / RATE; out[i] = (wave(1720 * t) * 0.6 + wave(860 * t) * 0.5) * Math.exp(-t * 75); } return out; },
    drum: function (random) { const out = room(0.34); let p = 0; const f = 150 + random() * 60; for (let i = 0; i < out.length; i += 1) { const t = i / RATE; p += (f + 60 * Math.exp(-t * 40)) / RATE; out[i] = wave(p) * Math.exp(-t * 13); } return fade(out, 0.03); }
  };

  const env = function (t, length, attack, release) { return Math.min(1, t / attack) * (t > length ? Math.max(0, 1 - (t - length) / release) : 1); };
  /** Tone made of exact overtones, so nothing folds back above hearing. */
  function overtones(freq, seconds, release, attack, weight, spread) {
    const out = room(seconds + release);
    const voices = spread ? [-spread, spread] : [0];
    voices.forEach(function (cents, side) {
      const f = freq * Math.pow(2, cents / 1200);
      for (let n = 1; n * f < 11000 && n < 40; n += 1) {
        const w = weight(n, n * f) / voices.length;
        if (w < 0.0015) continue;
        const step = f * n / RATE;
        let p = (n * 0.37 + side * 0.21) % 1;
        for (let i = 0; i < out.length; i += 1) { out[i] += wave(p) * w; p += step; if (p >= 1) p -= 1; }
      }
    });
    for (let i = 0; i < out.length; i += 1) out[i] *= env(i / RATE, seconds, attack, release);
    return out;
  }
  function bent(freq, seconds, ratio, depth, decay, bodyDecay, random) {
    const out = room(seconds + 0.25);
    let p = 0, m = 0;
    for (let i = 0; i < out.length; i += 1) { const t = i / RATE; m += freq * ratio / RATE; p += freq / RATE; out[i] = wave(p + wave(m) * depth * Math.exp(-t * decay)) * Math.exp(-t * bodyDecay) * env(t, seconds, 0.003, 0.25); }
    return out;
  }
  const VOICES = {
    pad: function (f, s, r) { const cut = 500 + r.bright * 2200; return overtones(f, s, 0.5, 0.12, function (n, h) { return 0.5 / n / (1 + Math.pow(h / cut, 3)); }, 9); },
    strings: function (f, s, r) { const cut = 900 + r.bright * 2600; return overtones(f, s, 0.45, 0.09, function (n, h) { return 0.5 / n / (1 + Math.pow(h / cut, 2)); }, 6); },
    organ: function (f, s) { return overtones(f, s, 0.06, 0.008, function (n) { return [0, 0.5, 0.36, 0.3, 0.2, 0, 0.12, 0, 0.12][n] || 0; }, 4); },
    stab: function (f, s, r) { return overtones(f, Math.min(s, 0.18), 0.16, 0.004, function (n, h) { return 0.6 / n / (1 + Math.pow(h / (1400 + r.bright * 3000), 2)); }, 8); },
    electric: function (f, s, r, random) { return bent(f, s, 1, 0.2 + r.bright * 0.12, 3.5, 1.1, random); },
    bell: function (f, s, r, random) { return bent(f, Math.max(s, 0.8), 3.5, 0.22 + r.bright * 0.2, 5, 2.6, random); },
    piano: function (f, s) { const out = overtones(f, s, 0.3, 0.002, function (n) { return 0.75 * Math.pow(n, -1.35); }, 1.5); const slow = 1.4 + f / 500; for (let i = 0; i < out.length; i += 1) { const t = i / RATE; out[i] *= 0.65 * Math.exp(-t * slow) + 0.35 * Math.exp(-t * slow * 4); } return out; },
    pluck: function (f, s, r, random) {
      // A string: a burst of noise going round a loop that softens it a little each time.
      const out = room(Math.max(0.5, s) + 0.3);
      const period = RATE / f;
      const size = Math.floor(period - 0.5);
      const share = period - 0.5 - size;
      const loop = new Float32Array(size + 2);
      let soft = 0;
      for (let i = 0; i < loop.length; i += 1) { soft += (random() * 2 - 1 - soft) * (0.35 + r.bright * 0.4); loop[i] = soft; }
      let at = 0, last = 0;
      for (let i = 0; i < out.length; i += 1) {
        const a = loop[(at + loop.length - size) % loop.length];
        const b = loop[(at + loop.length - size - 1) % loop.length];
        const now = a + (b - a) * share;
        const value = (now + last) * 0.5 * 0.9965;
        last = now;
        loop[at] = value;
        at = (at + 1) % loop.length;
        out[i] = value * 1.5 * env(i / RATE, s, 0.001, 0.3);
      }
      return fade(out, 0.02);
    }
  };

  function bassNote(kind, from, to, seconds, r) {
    const out = room(seconds + 0.06);
    let p = 0;
    const glide = 0.09;
    for (let i = 0; i < out.length; i += 1) {
      const t = i / RATE;
      const f = from + (to - from) * clamp((t - seconds * 0.55) / glide, 0, 1);
      p += (kind === "log" ? f * (1 + 0.9 * Math.exp(-t * 45)) : f + (kind === "slide" ? 60 * Math.exp(-t * 50) : 0)) / RATE;
      let v = wave(p);
      if (kind === "slide") v = Math.tanh(v * (1.8 + r.bass * 0.8)) * 0.9 * Math.exp(-t * 0.8);
      else if (kind === "log") v = Math.tanh(v * 2.4) * Math.exp(-t * 6);
      else if (kind === "sub") v = v * 0.95 + wave(p * 2) * 0.12;
      else if (kind === "finger" || kind === "walk") v = (v + wave(p * 2) * 0.35 * Math.exp(-t * 6) + wave(p * 3) * 0.18 * Math.exp(-t * 10)) * 0.8 * Math.exp(-t * 1.8);
      else v = Math.tanh((v + wave(p * 2) * 0.4 + wave(p * 3) * 0.22) * 1.1) * 0.8;
      out[i] = v * env(t, seconds, 0.004, 0.06);
    }
    return out;
  }

  // ---- Writing the music -----------------------------------------------------
  function layout(r) {
    const bar = 240 / r.bpm;
    const total = Math.max(4, Math.round(r.seconds / bar / 2) * 2);
    const plan = [];
    const push = function (name, bars) { if (bars > 0) plan.push({ name: name, bar: plan.reduce(function (sum, s) { return sum + s.bars; }, 0), bars: bars }); };
    if (total < 12) { push("intro", total >= 8 ? 2 : 0); push("hook", total - (total >= 8 ? 2 : 0)); }
    else if (total < 24) { push("intro", 2); const rest = total - 4; const verse = Math.round(rest / 4) * 2; push("verse", verse); push("hook", rest - verse); push("outro", 2); }
    else {
      push("intro", 4);
      const rest = total - 8;
      const unit = Math.max(4, Math.floor(rest / 5 / 2) * 2);
      push("verse", unit); push("hook", unit); push("verse", unit); push("bridge", Math.max(2, Math.floor(unit / 2 / 2) * 2));
      push("hook", rest - plan.slice(1).reduce(function (sum, s) { return sum + s.bars; }, 0)); push("outro", 4);
    }
    return { bar: bar, bars: total, sections: plan };
  }

  function compose(input) {
    const r = recipe(input);
    const g = GENRES[r.genre];
    const random = randomFrom("notes" + r.seed + r.genre);
    const shape = layout(r);
    const scale = SCALES[r.mode];
    const step = shape.bar / 16;
    const degree = function (d) { return scale[((d % 7) + 7) % 7] + 12 * Math.floor(d / 7); };
    const moves = pick(random, MOVES[r.mode]);
    const each = g.half || r.bpm > 118 ? 2 : 1;
    const home = 48 + r.root > 55 ? 36 + r.root : 48 + r.root;
    const drums = { kick: pick(random, g.kick), kickB: pick(random, g.kick), snare: pick(random, g.snare), hat: pick(random, g.hat), perc: g.perc.length ? pick(random, g.perc) : "" };
    const lead = pick(random, g.lead);
    // One short idea, repeated and answered, is what makes a tune easy to remember.
    const idea = [];
    for (let s = 0; s < 32;) { const length = pick(random, r.energy > 0.6 ? [2, 2, 3, 4, 4] : [3, 4, 4, 6, 8]); if (random() < 0.78) idea.push({ step: s, length: Math.min(length, 32 - s), move: pick(random, [0, 1, 2, 2, 4, -1, 3]) }); s += length; }
    if (!idea.length || idea[0].step) idea.unshift({ step: 0, length: 3, move: 0 });
    const reply = idea.map(function (n, i) { return i > idea.length * 0.6 ? Object.assign({}, n, { move: n.move + pick(random, [-2, -1, 1, 2]) }) : n; });
    const events = [];
    const add = function (part, voice, time, more) { events.push(Object.assign({ part: part, voice: voice, time: Math.max(0, time) }, more)); };
    const when = function (bar, s) { return bar * shape.bar + s * step + (s % 2 ? g.swing * step : 0); };
    const human = function (size) { return (random() - 0.5) * size; };
    shape.sections.forEach(function (section, index) {
      const full = section.name === "hook";
      const thin = section.name === "intro" || section.name === "outro" || section.name === "bridge";
      if (index && !thin) add("drums", "crash", section.bar * shape.bar, { gain: 0.16, pan: 0.15 });
      for (let b = 0; b < section.bars; b += 1) {
        const bar = section.bar + b;
        const last = b === section.bars - 1;
        const beatOn = !(section.name === "intro" && b < section.bars / 2) && !(section.name === "outro" && b >= section.bars / 2);
        const chord = moves[Math.floor(bar / each) % moves.length];
        const start = bar * shape.bar;
        if (beatOn) {
          const kick = b % 4 === 3 ? drums.kickB : drums.kick;
          for (let s = 0; s < 16; s += 1) {
            if (kick[s] !== "." && !(section.name === "bridge" && s > 8)) add("drums", "kick", when(bar, s), { gain: kick[s] === "o" ? 0.55 : 0.95 });
            if (drums.snare[s] !== "." && section.name !== "intro") add("drums", g.half || r.genre === "house" || r.genre === "gospel" ? "clap" : r.genre === "afrobeats" || r.genre === "amapiano" ? "rim" : "snare", when(bar, s) + human(0.006), { gain: drums.snare[s] === "o" ? 0.4 : 0.72, pan: 0.03 });
            if (drums.hat[s] !== "." && !(thin && s % 4)) add("drums", r.genre === "house" ? "open" : r.genre === "afrobeats" || r.genre === "amapiano" ? "shaker" : "hat", when(bar, s) + human(0.005), { gain: (s % 4 ? 0.2 : 0.29) * (0.85 + random() * 0.3), pan: 0.22 });
            if (drums.perc && drums.perc[s] !== "." && !thin) add("percussion", r.genre === "gospel" ? "clap" : r.genre === "cinematic" ? "drum" : r.genre === "house" ? "shaker" : pick(random, ["drum", "rim"]), when(bar, s) + human(0.008), { gain: drums.perc[s] === "o" ? 0.16 : 0.3, pan: -0.35 });
          }
          if (g.rolls && !thin && random() < g.rolls * (0.4 + r.energy)) { const s = pick(random, [6, 10, 14]); const n = pick(random, [3, 4, 6]); for (let k = 0; k < n; k += 1) add("drums", "hat", start + s * step + k * step * 2 / n, { gain: 0.13 + 0.13 * k / n, pan: 0.22 }); }
          if (last && !thin && r.energy > 0.3) for (let s = 12; s < 16; s += 1) if (random() < 0.4 + r.energy * 0.5) add("drums", r.energy > 0.7 ? "snare" : "drum", when(bar, s), { gain: 0.28 + (s - 12) * 0.08 });
        }
        const low = home - 12 + degree(chord) - (home - 12 + degree(chord) > 45 ? 12 : 0);
        const play = function (s, length, move, next) { add("bass", g.bass, when(bar, s), { note: low + (move || 0), slide: next, length: length * step * 0.94, gain: 0.8 }); };
        if (section.name !== "intro" && !(section.name === "bridge" && b % 2)) {
          if (g.bass === "slide") { const spots = Array.from(drums.kick).map(function (x, s) { return x === "." ? -1 : s; }).filter(function (s) { return s >= 0; }); spots.forEach(function (s, i) { play(s, (spots[i + 1] || 16) - s, 0, i === spots.length - 1 && random() < 0.45 ? low + pick(random, [12, 7, -5]) : undefined); }); }
          else if (g.bass === "offbeat") [2, 6, 10, 14].forEach(function (s) { play(s, 2, s === 14 ? 7 : 0); });
          else if (g.bass === "drive") for (let s = 0; s < 16; s += 2) play(s, 1.8, 0);
          else if (g.bass === "walk") [0, 4, 8, 12].forEach(function (s, i) { play(s, 4, degree(chord + [0, 2, 4, 5][i]) - degree(chord)); });
          else if (g.bass === "log") [3, 6, 10, 13].forEach(function (s, i) { if (random() < 0.85) play(s, 3, [0, 0, 7, 12][i]); });
          else if (g.bass === "bounce") [0, 6, 8, 14].forEach(function (s, i) { play(s, i % 2 ? 2 : 5, i === 3 ? 7 : 0); });
          else { play(0, 6, 0); play(pick(random, [6, 7, 8]), 4, 0); if (random() < 0.6) play(13, 3, pick(random, [7, -2, 5])); }
        }
        const tones = [0, 2, 4].concat(g.seventh ? [6] : []).map(function (d) { let n = home + 12 + degree(chord + d); while (n > 72) n -= 12; return n; });
        const hits = g.keys === "stab" ? [0, 3, 6, 11] : g.keys === "organ" && full ? [0, 6, 10] : r.genre === "afrobeats" ? [0, 3, 6, 10] : g.keys === "electric" && r.energy > 0.45 ? [0, 7] : [0];
        hits.forEach(function (s, i) { const length = ((hits[i + 1] || 16) - s) * step; tones.forEach(function (n, k) { add("chords", g.keys, when(bar, s) + (g.keys === "electric" ? k * 0.012 : 0), { note: n, length: length * 0.96, gain: 0.2 * (thin ? 0.8 : 1), pan: (k - 1.5) * 0.22 }); }); });
        const sing = full || section.name === "intro" || section.name === "bridge" || (section.name === "verse" && b % 4 >= 2 && r.energy > 0.4);
        if (sing && b % 2 === 0) {
          (b % 8 >= 4 ? reply : idea).forEach(function (n) {
            const at = bar + Math.floor(n.step / 16);
            if (at >= section.bar + section.bars) return;
            const under = moves[Math.floor(at / each) % moves.length];
            let note = home + 24 + degree(under + n.move);
            while (note > 86) note -= 12;
            add("melody", lead, when(at, n.step % 16) + human(0.008), { note: note, length: n.length * step * 0.9, gain: full ? 0.34 : 0.24, pan: 0.08 });
          });
        }
      }
    });
    return { recipe: r, bar: shape.bar, bars: shape.bars, seconds: shape.bar * shape.bars, sections: shape.sections.map(function (s) { return { name: s.name, start: s.bar * shape.bar, end: (s.bar + s.bars) * shape.bar }; }), events: events, chords: moves, keys: g.keys, lead: lead };
  }

  // ---- Measuring -------------------------------------------------------------
  /** Loudness the way streaming services measure it (ITU-R BS.1770 with gating), for 48 kHz sound. */
  function loudness(left, right) {
    const sides = [left, right].map(function (side) { const copy = Float32Array.from(side); biquad(copy, [1.53512485958697, -2.69169618940638, 1.19839281085285], [-1.69065929318241, 0.73248077421585]); return biquad(copy, [1, -2, 1], [-1.99004745483398, 0.99007225036621]); });
    const hop = RATE / 10;
    const tenths = [];
    for (let at = 0; at + hop <= left.length; at += hop) { let sum = 0; for (let i = at; i < at + hop; i += 1) sum += sides[0][i] * sides[0][i] + sides[1][i] * sides[1][i]; tenths.push(sum / hop); }
    const blocks = [];
    for (let i = 0; i + 4 <= tenths.length; i += 1) blocks.push((tenths[i] + tenths[i + 1] + tenths[i + 2] + tenths[i + 3]) / 4);
    const level = function (list) { return list.length ? -0.691 + 10 * Math.log10(list.reduce(function (a, b) { return a + b; }, 0) / list.length) : -Infinity; };
    const loud = blocks.filter(function (b) { return -0.691 + 10 * Math.log10(b) > -70; });
    const gate = level(loud) - 10;
    return level(loud.filter(function (b) { return -0.691 + 10 * Math.log10(b) > gate; }));
  }
  const BETWEEN = [1, 2, 3].map(function (phase) { return Array.from({ length: 24 }, function (_, i) { const x = i - 11 - phase / 4; return Math.sin(Math.PI * x) / (Math.PI * x) * (0.5 + 0.5 * Math.cos(Math.PI * x / 12.5)); }); });
  /** Highest point of the real sound wave, including between samples. */
  function truePeak(side) {
    let top = 0;
    for (let i = 0; i < side.length; i += 1) top = Math.max(top, Math.abs(side[i]));
    const near = top * 0.7;
    for (let i = 12; i < side.length - 13; i += 1) {
      if (Math.abs(side[i]) < near && Math.abs(side[i + 1]) < near) continue;
      for (const taps of BETWEEN) { let sum = 0; for (let k = 0; k < 24; k += 1) sum += side[i - 11 + k] * taps[k]; if (Math.abs(sum) > top) top = Math.abs(sum); }
    }
    return top;
  }
  function measure(left, right) {
    const peak = Math.max(truePeak(left), truePeak(right));
    let clipped = 0, offset = 0;
    for (let i = 0; i < left.length; i += 1) { if (Math.abs(left[i]) >= 1 || Math.abs(right[i]) >= 1) clipped += 1; offset += left[i]; }
    return { seconds: left.length / RATE, loudness: Math.round(loudness(left, right) * 10) / 10, peak_db: Math.round(20 * Math.log10(peak || 1e-9) * 10) / 10, clipped: clipped, offset: offset / left.length };
  }

  // ---- Mixing ----------------------------------------------------------------
  function stereo(length) { return [new Float32Array(length), new Float32Array(length)]; }
  function mixIn(bus, sound, at, gain, pan) {
    const l = gain * Math.cos((pan + 1) * Math.PI / 4) * Math.SQRT2;
    const r = gain * Math.sin((pan + 1) * Math.PI / 4) * Math.SQRT2;
    const start = Math.round(at * RATE);
    const end = Math.min(sound.length, bus[0].length - start);
    for (let i = 0; i < end; i += 1) { bus[0][start + i] += sound[i] * l; bus[1][start + i] += sound[i] * r; }
  }
  /** Room sound: eight crossed echoes of different lengths. */
  function reverb(send, size) {
    const out = stereo(send.length);
    const delays = [1557, 1617, 1491, 1422, 1277, 1356, 1188, 1116].map(function (d) { return Math.round(d * (0.9 + size)); });
    delays.forEach(function (length, n) {
      const loop = new Float32Array(length);
      const side = out[n % 2];
      let at = 0, soft = 0;
      for (let i = 0; i < send.length; i += 1) { const y = loop[at]; soft = y * 0.72 + soft * 0.28; loop[at] = send[i] + soft * (0.72 + size * 0.14); at = at + 1 === length ? 0 : at + 1; side[i] += y * 0.25; }
    });
    out.forEach(function (side) { [556, 341, 225].forEach(function (length) { const loop = new Float32Array(length); let at = 0; for (let i = 0; i < side.length; i += 1) { const y = loop[at]; const x = side[i]; loop[at] = x + y * 0.5; side[i] = y - x * 0.5; at = at + 1 === length ? 0 : at + 1; } }); filter(side, "high", 220); });
    return out;
  }
  /** Raise to the wanted loudness, then catch the peaks 5 ms before they arrive. */
  function finish(mix, target) {
    const ceiling = Math.pow(10, -1.3 / 20);
    const [left, right] = mix;
    for (let pass = 0; pass < 4; pass += 1) {
      const now = loudness(left, right);
      if (!Number.isFinite(now) || (pass && Math.abs(target - now) < 0.25)) break;
      const gain = Math.pow(10, clamp(target - now, -40, pass ? 4 : 40) / 20);
      const ahead = Math.round(0.005 * RATE);
      const need = new Float32Array(left.length + ahead + 1).fill(1);
      for (let i = 0; i < left.length; i += 1) { left[i] *= gain; right[i] *= gain; const top = Math.max(Math.abs(left[i]), Math.abs(right[i])); if (top > ceiling) need[i] = ceiling / top; }
      // Lowest gain needed in the next 5 ms, then smoothed over the same 5 ms.
      const lowest = new Float32Array(left.length + ahead).fill(1);
      const queue = [];
      let head = 0;
      for (let i = 0; i < left.length + ahead; i += 1) { while (queue.length > head && need[queue[queue.length - 1]] >= need[i]) queue.pop(); queue.push(i); while (queue[head] < i - ahead) head += 1; if (i >= ahead) lowest[i - ahead] = need[queue[head]]; if (head > 5000) { queue.splice(0, head); head = 0; } }
      let held = 1;
      const release = Math.exp(-1 / (0.09 * RATE));
      for (let i = 0; i < left.length; i += 1) { held = lowest[i] < held ? lowest[i] : 1 - (1 - held) * release; if (held > lowest[i]) held = lowest[i]; lowest[i] = held; }
      let sum = ahead;
      const line = new Float32Array(ahead).fill(1);
      for (let i = 0; i < left.length; i += 1) { const slot = i % ahead; sum += lowest[i] - line[slot]; line[slot] = lowest[i]; const g = Math.min(sum / ahead, need[i]); left[i] *= g; right[i] *= g; }
    }
    const top = Math.max(truePeak(left), truePeak(right));
    const most = Math.pow(10, -1 / 20);
    if (top > most) for (let i = 0; i < left.length; i += 1) { left[i] *= most / top; right[i] *= most / top; }
    return mix;
  }

  /** Turn a recipe into sound. Returns the finished mix, the separate parts and measurements. */
  function render(input, options) {
    const set = options || {};
    const tell = set.progress || function () {};
    const song = compose(input);
    const r = song.recipe;
    const g = GENRES[r.genre];
    const random = randomFrom("sound" + r.seed + r.genre);
    const length = Math.round((song.seconds + 1.6) * RATE);
    const buses = {};
    PARTS.forEach(function (part) { buses[part] = stereo(length); });
    const kept = new Map();
    const sound = function (key, make) { if (!kept.has(key)) kept.set(key, make()); return kept.get(key); };
    const volume = { drums: r.drums, percussion: r.drums, bass: r.bass, chords: r.chords, melody: r.melody };
    song.events.forEach(function (e, index) {
      const gain = e.gain;
      if (!volume[e.part]) return;
      let data;
      if (HITS[e.voice]) data = sound(e.voice, function () { return HITS[e.voice](random, r); });
      else if (e.part === "bass") data = sound(["bass", e.note, e.slide, e.length.toFixed(3)].join(), function () { return bassNote(e.voice, hertz(e.note), hertz(e.slide || e.note), e.length, r); });
      else data = sound([e.voice, e.note, e.length.toFixed(3)].join(), function () { return VOICES[e.voice](hertz(e.note), e.length, r, random); });
      mixIn(buses[e.part], data, e.time, gain, e.pan || 0);
      if (index % 200 === 0) tell(0.6 * index / song.events.length);
    });
    // Set every part to a known level while it is playing, so no instrument choice can bury another.
    const heavy = g.bass === "slide" || r.genre === "reggaeton";
    const level = { drums: -13.5 - (1 - r.energy) * 2, percussion: -26, bass: heavy ? -13 : -15.5, chords: -18.5 - (heavy ? 1 : 0), melody: -18.5 };
    PARTS.forEach(function (part) {
      const block = 4800;
      const loud = [];
      for (let at = 0; at + block <= length; at += block) { let sum = 0; for (let i = at; i < at + block; i += 1) sum += buses[part][0][i] * buses[part][0][i] + buses[part][1][i] * buses[part][1][i]; if (sum > 1e-5 * block) loud.push(sum / block / 2); }
      if (!loud.length) return;
      const now = 10 * Math.log10(loud.reduce(function (x, y) { return x + y; }, 0) / loud.length);
      const gain = Math.pow(10, (level[part] - now) / 20) * Math.pow(volume[part], 1.2);
      buses[part].forEach(function (side) { for (let i = 0; i < length; i += 1) side[i] *= gain; });
    });
    // Low notes stay out of the way of the kick, and the room is shared by the soft parts.
    const duck = new Float32Array(length).fill(1);
    if (r.drums) song.events.forEach(function (e) { if (e.voice !== "kick") return; const at = Math.round(e.time * RATE); const depth = 0.42 * Math.min(1, r.drums); for (let i = 0; i < 0.16 * RATE && at + i < length; i += 1) duck[at + i] = Math.min(duck[at + i], 1 - depth * (1 - i / (0.16 * RATE))); });
    ["bass", "chords"].forEach(function (part) { const amount = part === "bass" ? 1 : r.genre === "house" ? 1 : 0.45; buses[part].forEach(function (side) { for (let i = 0; i < length; i += 1) side[i] *= 1 - (1 - duck[i]) * amount; }); });
    buses.chords.concat(buses.melody).forEach(function (side) { filter(side, "high", 150); });
    if (g.dust) buses.chords.forEach(function (side) { filter(side, "low", 3600 - g.dust * 1400); });
    // Width: the same sound is added to one side and taken from the other, so it still sums cleanly on a phone speaker.
    [["chords", 0.013, 0.55], ["melody", 0.019, 0.4], ["percussion", 0.009, 0.5]].forEach(function (row) {
      const bus = buses[row[0]];
      const side = new Float32Array(length);
      const late = Math.round(row[1] * RATE);
      for (let i = late; i < length; i += 1) side[i] = (bus[0][i - late] + bus[1][i - late]) * 0.5 * row[2];
      filter(side, "high", 260);
      for (let i = 0; i < length; i += 1) { bus[0][i] += side[i]; bus[1][i] -= side[i]; }
    });
    tell(0.68);
    const wet = 0.3 + (1 - r.energy) * 0.2;
    ["chords", "melody"].forEach(function (part) {
      const send = new Float32Array(length);
      for (let i = 0; i < length; i += 1) send[i] = (buses[part][0][i] + buses[part][1][i]) * 0.5 * wet * 0.5;
      if (part === "melody") { const gap = Math.round(song.bar * 3 / 16 * RATE); for (let i = gap; i < length; i += 1) send[i] += send[i - gap] * 0.4; }
      const space = reverb(send, 0.55);
      for (let i = 0; i < length; i += 1) { buses[part][0][i] += space[0][i]; buses[part][1][i] += space[1][i]; }
    });
    if (g.dust) { const hiss = randomFrom("dust" + r.seed); const side = buses.percussion; for (let i = 0; i < length; i += 1) { const crack = hiss() < 0.00006 ? (hiss() - 0.5) * 0.35 * g.dust : 0; side[0][i] += (hiss() - 0.5) * 0.006 * g.dust + crack; side[1][i] += (hiss() - 0.5) * 0.006 * g.dust + crack * 0.7; } }
    tell(0.8);
    const tail = Math.round(1.2 * RATE);
    const mix = stereo(length);
    PARTS.forEach(function (part) { buses[part].forEach(function (side, s) { for (let i = 0; i < tail; i += 1) side[length - 1 - i] *= i / tail; const off = set.mute && set.mute.indexOf(part) !== -1; if (!off) for (let i = 0; i < length; i += 1) mix[s][i] += side[i]; }); });
    mix.forEach(function (side) { filter(side, "high", 28); for (let i = 0; i < length; i += 1) side[i] = Math.tanh(side[i] * 0.55) / 0.55; });
    finish(mix, Number.isFinite(set.target) ? set.target : -14);
    tell(1);
    return { rate: RATE, song: song, left: mix[0], right: mix[1], stems: buses, measured: measure(mix[0], mix[1]) };
  }

  /** Put the person's own recording over the beat, unchanged except for level, rumble and room. */
  function addVoice(beat, voice, options) {
    const set = Object.assign({ start: 0, level: 1 }, options);
    const take = Float32Array.from(voice);
    filter(take, "high", 90);
    let follow = 0;
    for (let i = 0; i < take.length; i += 1) { const x = Math.abs(take[i]); follow = x > follow ? x * 0.02 + follow * 0.98 : follow * 0.9996; const over = follow / 0.18; if (over > 1) take[i] *= Math.pow(over, -0.6); }
    let power = 0, count = 0;
    for (let i = 0; i < take.length; i += 1) if (Math.abs(take[i]) > 0.004) { power += take[i] * take[i]; count += 1; }
    const gain = count ? 0.2 * set.level / Math.sqrt(power / count) : 0;
    const dry = stereo(beat.left.length);
    mixIn(dry, take, Math.max(0, set.start), gain, 0);
    const send = new Float32Array(beat.left.length);
    for (let i = 0; i < send.length; i += 1) send[i] = dry[0][i] * 0.07;
    const space = reverb(send, 0.3);
    const mix = stereo(beat.left.length);
    let near = 0;
    for (let i = 0; i < send.length; i += 1) { near = Math.max(Math.abs(dry[0][i]), near * 0.9999); const make = 1 - 0.3 * Math.min(1, near * 4); mix[0][i] = beat.left[i] * make + dry[0][i] + space[0][i]; mix[1][i] = beat.right[i] * make + dry[1][i] + space[1][i]; }
    finish(mix, -14);
    return Object.assign({}, beat, { left: mix[0], right: mix[1], measured: measure(mix[0], mix[1]) });
  }

  /** 24-bit, 48 kHz stereo WAV. */
  function wav(left, right) {
    const bytes = new Uint8Array(44 + left.length * 6);
    const view = new DataView(bytes.buffer);
    const word = function (at, text) { for (let i = 0; i < text.length; i += 1) bytes[at + i] = text.charCodeAt(i); };
    word(0, "RIFF"); view.setUint32(4, bytes.length - 8, true); word(8, "WAVEfmt "); view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 2, true);
    view.setUint32(24, RATE, true); view.setUint32(28, RATE * 6, true); view.setUint16(32, 6, true); view.setUint16(34, 24, true); word(36, "data"); view.setUint32(40, left.length * 6, true);
    let at = 44;
    for (let i = 0; i < left.length; i += 1) for (const side of [left, right]) { const v = Math.round(clamp(side[i], -1, 0.9999999) * 8388607); bytes[at] = v & 255; bytes[at + 1] = (v >> 8) & 255; bytes[at + 2] = (v >> 16) & 255; at += 3; }
    return bytes;
  }

  /** The separate parts as WAV files at one shared level, so they line up and keep their balance. */
  function stemFiles(beat) {
    let top = 0;
    PARTS.forEach(function (part) { beat.stems[part].forEach(function (side) { for (let i = 0; i < side.length; i += 1) top = Math.max(top, Math.abs(side[i])); }); });
    const gain = top > 0.89 ? 0.89 / top : 1;
    return PARTS.map(function (part) { const sides = beat.stems[part].map(function (side) { return gain === 1 ? side : side.map(function (x) { return x * gain; }); }); return { name: part + ".wav", bytes: wav(sides[0], sides[1]) }; });
  }

  const describe = function (r) { return GENRES[r.genre].label + ", " + r.mood + ", " + r.bpm + " beats a minute, " + NOTES[r.root] + " " + (r.mode === "major" ? "major" : r.mode === "dorian" ? "minor (dorian)" : "minor"); };
  const tags = function (r) { return ["style:" + r.genre, "mood:" + r.mood, "energy:" + (r.energy > 0.66 ? "high" : r.energy < 0.4 ? "low" : "medium"), "speed:" + (r.bpm > 118 ? "fast" : r.bpm < 86 ? "slow" : "medium")].concat(r.bass > 1.2 ? ["sound:big bass"] : [], r.drums > 1.2 ? ["sound:hard drums"] : []); };

  root.DreamBeats = { RATE: RATE, PARTS: PARTS, GENRES: GENRES, MOODS: MOODS, NOTES: NOTES, recipe: recipe, adjust: adjust, genreIn: genreIn, compose: compose, render: render, addVoice: addVoice, measure: measure, wav: wav, stemFiles: stemFiles, describe: describe, tags: tags, randomFrom: randomFrom };
})(typeof globalThis !== "undefined" ? globalThis : this);
