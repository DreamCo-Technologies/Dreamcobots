// What Buddy has learned about one person's taste. It is off until they turn it on,
// it stays on this device, and it only counts what happens inside Buddy's own studio.
(function (root) {
  const KEY = "dreamco-taste-v1";
  const WORTH = { play: 0.3, finish: 1, like: 3, dislike: -3, skip: -1.5, passed: -0.25, made: 1, picked: 4, typed: 1.5, asked: 2 };
  const DID = { play: "played", finish: "finished", like: "liked", dislike: "disliked", skip: "skipped", passed: "scrolled past", made: "made", picked: "picked", typed: "typed about", asked: "asked for" };
  const KINDS = { style: "music style", mood: "mood", energy: "energy", speed: "speed", sound: "sound", story: "story", place: "place", look: "look" };

  function blank() { return { v: 1, on: false, paused: false, tags: {}, count: 0 }; }

  function open(storage) {
    let data = blank();
    try { const saved = JSON.parse(storage.getItem(KEY)); if (saved && saved.v === 1 && saved.tags) data = Object.assign(blank(), saved); } catch (error) { /* A private window has no storage, so taste lasts until the page closes. */ }
    const save = function () { try { if (data.on || data.count) storage.setItem(KEY, JSON.stringify(data)); else storage.removeItem(KEY); } catch (error) { /* same */ } };
    const tag = function (name) { return Object.prototype.hasOwnProperty.call(data.tags, name) ? data.tags[name] : null; };

    const taste = {
      get on() { return data.on; },
      get paused() { return data.paused; },
      get count() { return data.count; },
      turnOn: function () { data.on = true; data.paused = false; save(); },
      pause: function (yes) { data.paused = Boolean(yes); save(); },
      forget: function () { data = blank(); try { storage.removeItem(KEY); } catch (error) { /* same */ } },
      /** Count one thing the person did. Nothing is counted while taste is off or paused. */
      learn: function (what, names) {
        if (!data.on || data.paused || !(what in WORTH)) return false;
        data.count += 1;
        // Older habits slowly count for less, so taste can change.
        Object.keys(data.tags).forEach(function (name) { if (!data.tags[name].fixed) data.tags[name].score *= 0.985; });
        new Set(names).forEach(function (name) {
          if (!/^(style|mood|energy|speed|sound|story|place|look):[a-z0-9 -]{1,30}$/.test(name)) return;
          const now = tag(name) || (data.tags[name] = { score: 0, why: {} });
          if (!now.fixed) now.score = Math.max(-12, Math.min(12, now.score + WORTH[what]));
          now.why[what] = (now.why[what] || 0) + 1;
        });
        save();
        return true;
      },
      /** The person's own correction always wins: "more", "less" or remove. */
      set: function (name, score) { if (score === null) delete data.tags[name]; else data.tags[name] = { score: score, fixed: true, why: {} }; save(); },
      score: function (names) { return (names || []).reduce(function (sum, name) { const t = tag(name); return sum + (t ? t.score : 0); }, 0); },
      /** Everything learned, strongest first, with the reason in plain words. */
      list: function () {
        return Object.keys(data.tags).map(function (name) {
          const t = data.tags[name];
          const parts = name.split(":");
          const why = t.fixed ? "You set this" : Object.keys(t.why).sort(function (a, b) { return t.why[b] - t.why[a]; }).slice(0, 2).map(function (w) { return "you " + DID[w] + " it " + (t.why[w] === 1 ? "once" : t.why[w] + " times"); }).join(" and ");
          return { name: name, kind: KINDS[parts[0]], value: parts[1], score: t.score, fixed: Boolean(t.fixed), feeling: t.score >= 4 ? "Loves" : t.score > 0.5 ? "Likes" : t.score < -4 ? "Avoids" : t.score < -0.5 ? "Not keen on" : "Not sure about", why: why };
        }).sort(function (a, b) { return Math.abs(b.score) - Math.abs(a.score); });
      },
      /** Choose from a list, mostly by taste. One pick in five ignores taste, so there is always something new. */
      choose: function (kind, values, random) {
        if (!data.on || random() < 0.2) return { value: values[Math.floor(random() * values.length)], why: data.on ? "something new" : "a random pick" };
        const weights = values.map(function (value) { const t = tag(kind + ":" + value); return Math.exp(Math.max(-3, Math.min(3, (t ? t.score : 0) * 0.6))); });
        let left = random() * weights.reduce(function (a, b) { return a + b; }, 0);
        const at = Math.max(0, weights.findIndex(function (w) { left -= w; return left <= 0; }));
        const t = tag(kind + ":" + values[at]);
        return { value: values[at], why: t && t.score > 0.5 ? "you like " + values[at] : "a fresh pick" };
      },
      copy: function () { return JSON.parse(JSON.stringify(data)); }
    };
    return taste;
  }

  /** A beat recipe shaped by taste. */
  function beatFor(taste, seed, seconds) {
    const B = root.DreamBeats;
    const random = B.randomFrom("for you" + seed);
    const style = taste.choose("style", Object.keys(B.GENRES), random);
    const g = B.GENRES[style.value];
    const mood = taste.choose("mood", random() < 0.6 ? g.moods : B.MOODS, random);
    const energy = taste.choose("energy", ["low", "medium", "high"], random);
    const speed = taste.score(["speed:fast"]) - taste.score(["speed:slow"]);
    const recipe = B.recipe({
      seed: seed, genre: style.value, mood: mood.value, seconds: seconds,
      energy: taste.on ? { low: 0.25, medium: 0.55, high: 0.85 }[energy.value] * 0.6 + g.energy * 0.4 : undefined,
      bpm: taste.on ? g.bpm[0] + (g.bpm[1] - g.bpm[0]) * Math.max(0, Math.min(1, 0.5 + speed * 0.08 + (random() - 0.5) * 0.3)) : undefined,
      bass: taste.score(["sound:big bass"]) > 2 ? 1.35 : undefined, drums: taste.score(["sound:hard drums"]) > 2 ? 1.35 : undefined
    });
    const reasons = [style, mood].map(function (x) { return x.why; }).filter(function (why) { return why.indexOf("you like") === 0; });
    return { recipe: recipe, why: reasons.length ? "Because " + Array.from(new Set(reasons)).map(function (w) { const v = w.slice(9); return "you like " + (B.GENRES[v] ? B.GENRES[v].label : v); }).join(" and ") : taste.on ? "Something new to try" : "A random pick. Turn on My taste to shape this" };
  }

  /** A tag in plain words. */
  function nameOf(name) {
    const parts = name.split(":");
    if (parts[0] === "style" && root.DreamBeats.GENRES[parts[1]]) return root.DreamBeats.GENRES[parts[1]].label;
    if (parts[0] === "story") return { rise: "come-up", love: "love story" }[parts[1]] ? { rise: "come-up movies", love: "love stories" }[parts[1]] : parts[1] + " movies";
    return { mood: parts[1] + " music", energy: parts[1] + " energy", speed: parts[1] === "medium" ? "mid-speed songs" : parts[1] + " songs", place: parts[1] + " scenes", look: "the " + parts[1] + " look" }[parts[0]] || parts[1];
  }

  /** Tags found in the person's own words. */
  function tagsIn(words) {
    const text = String(words).toLowerCase();
    const B = root.DreamBeats;
    const out = [];
    const style = B.genreIn(text);
    if (style) out.push("style:" + style);
    [["mood:dark", /\bdark|sinister/], ["mood:joyful", /\bhappy|fun|party|joy/], ["mood:romantic", /\blove|romantic|sexy/], ["mood:uplifting", /\buplift|inspir|hope|praise|motivat/], ["mood:calm", /\bcalm|chill|relax|sleep|peace/], ["mood:thoughtful", /\bsad|deep|thought|pain/], ["mood:tense", /\btense|scary|suspense|spooky/], ["mood:confident", /\bconfiden|swag|boss|winner/], ["energy:high", /\bhype|hard|energy|gym|workout/], ["energy:low", /\bchill|slow|soft|mellow/], ["speed:fast", /\bfast/], ["speed:slow", /\bslow/], ["sound:big bass", /\bbass|808/], ["sound:hard drums", /\bhard(er)? drums/],
      ["story:space", /\bspace|alien|robot|future|sci-?fi/], ["story:spooky", /\bspooky|scary|ghost|horror/], ["story:love", /\blove story|romance|romantic/], ["story:comedy", /\bfunny|comedy|laugh/], ["story:rise", /\bmade it|come up|hustle|rapper|dream|boss/], ["story:quest", /\badventure|quest|treasure|hero/],
      ["place:city", /\bcity|street|downtown/], ["place:ocean", /\bocean|beach|sea\b/], ["place:space", /\bspace|stars|galaxy/], ["place:stage", /\bstage|concert|show\b/], ["place:desert", /\bdesert/], ["place:forest", /\bforest|woods|nature/]].forEach(function (row) { if (row[1].test(text)) out.push(row[0]); });
    return out;
  }

  /**
   * Put things in an order this person should enjoy. About one in five is a discovery,
   * and the same style is not played three times in a row.
   */
  function playlist(items, taste, seed, size) {
    const random = root.DreamBeats.randomFrom("playlist" + seed);
    const left = items.map(function (item) { return { item: item, score: taste.score(item.tags) + random() * 0.5, known: (item.tags || []).some(function (t) { return taste.score([t]) > 0.5; }) }; }).sort(function (a, b) { return b.score - a.score; });
    const out = [];
    const styleOf = function (row) { return (row.item.tags || []).find(function (t) { return t.indexOf("style:") === 0; }); };
    while (left.length && out.length < (size || 20)) {
      const discover = out.length % 5 === 3;
      let at = discover ? left.findIndex(function (row) { return !row.known && row.score > -3; }) : 0;
      const new_ = discover && at >= 0;
      if (at < 0) at = 0;
      const two = out.slice(-2);
      if (two.length === 2 && styleOf(two[0]) && styleOf(two[0]) === styleOf(two[1]) && styleOf(left[at]) === styleOf(two[0])) { const other = left.findIndex(function (row) { return styleOf(row) !== styleOf(two[0]); }); if (other >= 0) at = other; }
      const row = left.splice(at, 1)[0];
      const best = (row.item.tags || []).map(function (t) { return [t, taste.score([t])]; }).sort(function (a, b) { return b[1] - a[1]; })[0];
      const label = best && nameOf(best[0]);
      out.push({ item: row.item, tags: row.item.tags, why: new_ ? "New for you" : best && best[1] > 0.5 ? "You like " + label : row.item.kind === "beat" ? "You made this" : "From your library" });
    }
    return out;
  }

  root.DreamTaste = { open: open, nameOf: nameOf, beatFor: beatFor, playlist: playlist, tagsIn: tagsIn };
})(typeof globalThis !== "undefined" ? globalThis : this);
