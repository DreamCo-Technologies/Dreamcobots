// Learn by doing: a how-to becomes a job simulation you play until you can do it without help.
// It runs in the browser with no AI model and costs nothing to run.
// Every simulation is checked by a robot player before anyone gets it.
(function (root) {
  const MAX_STEPS = 40;
  const MAX_TEXT = 300;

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

  function shuffle(items, seed) {
    const random = randomFrom(seed);
    const out = items.slice();
    for (let i = out.length - 1; i > 0; i -= 1) {
      const j = Math.floor(random() * (i + 1));
      const keep = out[i];
      out[i] = out[j];
      out[j] = keep;
    }
    return out;
  }

  function text(value, limit) {
    return String(value == null ? "" : value).replace(/\s+/g, " ").trim().slice(0, limit || MAX_TEXT);
  }

  function list(value) {
    return Array.isArray(value) ? value.map(function (item) { return text(item, 80); }).filter(Boolean) : [];
  }

  /** Checks a how-to before anyone plays it. Returns the problems found; none means it is ready. */
  function check(sim) {
    const problems = [];
    if (!sim || typeof sim !== "object") return ["The simulation is empty."];
    if (!text(sim.id) || !/^[a-z0-9-]{3,60}$/.test(sim.id)) problems.push("It needs an id made of lowercase letters, numbers and dashes.");
    if (!text(sim.title)) problems.push("It needs a title.");
    if (!Array.isArray(sim.steps) || sim.steps.length < 2) problems.push("It needs at least two steps.");
    if (Array.isArray(sim.steps) && sim.steps.length > MAX_STEPS) problems.push("It has more than " + MAX_STEPS + " steps. Split it into smaller jobs.");
    const toolbox = new Set(list(sim.tools).concat(list(sim.parts)));
    const extras = new Set(list(sim.distractors));
    toolbox.forEach(function (item) { if (extras.has(item)) problems.push("\"" + item + "\" is both needed and a wrong pick."); });
    let safetyDone = false;
    (sim.steps || []).forEach(function (step, index) {
      const where = "Step " + (index + 1);
      if (!text(step.do)) problems.push(where + " doesn't say what to do.");
      if (!text(step.why)) problems.push(where + " doesn't say why. Learners need the reason, not just the move.");
      const wrong = Array.isArray(step.wrong) ? step.wrong : [];
      if (wrong.length < 1) problems.push(where + " needs at least one wrong choice, or there's nothing to learn.");
      const seen = new Set([text(step.do).toLowerCase()]);
      wrong.forEach(function (choice) {
        if (!text(choice.do) || !text(choice.why)) problems.push(where + " has a wrong choice without its reason.");
        const key = text(choice.do).toLowerCase();
        if (seen.has(key)) problems.push(where + " has the same choice twice.");
        seen.add(key);
      });
      list(step.uses).forEach(function (item) {
        if (!toolbox.has(item)) problems.push(where + " uses \"" + item + "\", which isn't in the tools or parts list.");
      });
      // A risky step needs a safety step before it; marking one step as both doesn't count.
      if (step.hazard && !safetyDone) problems.push(where + " is risky, but no safety step comes before it.");
      if (step.safety) safetyDone = true;
    });
    return problems;
  }

  /** Starts a run. The seed only changes the order the choices appear in. */
  function start(sim, seed) {
    const problems = check(sim);
    if (problems.length) throw new Error("This simulation isn't ready: " + problems[0]);
    return { simId: sim.id, seed: String(seed == null ? sim.id : seed), step: 0, picked: [], mistakes: [], hints: 0, done: false, log: [] };
  }

  function current(sim, run) {
    return run.done ? null : sim.steps[run.step];
  }

  /** The toolbox for the whole job: what's needed plus things that look useful but aren't. */
  function toolbox(sim, run) {
    return shuffle(list(sim.tools).concat(list(sim.parts), list(sim.distractors)), run.seed + "#toolbox");
  }

  /** The choices for the current step: the right move and the wrong ones, mixed up. */
  function choices(sim, run) {
    const step = current(sim, run);
    if (!step) return [];
    const all = [{ do: step.do, right: true }].concat(step.wrong.map(function (choice) { return { do: choice.do, right: false }; }));
    return shuffle(all, run.seed + "#" + run.step).map(function (choice) { return choice.do; });
  }

  function copy(run) {
    return JSON.parse(JSON.stringify(run));
  }

  /** Picks up a tool or part. Wrong picks are allowed but counted, the same as on a real job. */
  function pick(sim, run, item) {
    const next = copy(run);
    const name = text(item, 80);
    if (next.done || next.picked.indexOf(name) !== -1) return { run: next, said: "" };
    const needed = list(sim.tools).concat(list(sim.parts)).indexOf(name) !== -1;
    next.picked.push(name);
    next.log.push({ step: next.step, pick: name, right: needed });
    if (needed) return { run: next, said: "Got the " + name + "." };
    next.mistakes.push({ step: next.step, kind: "pick", what: name });
    const reason = (sim.distractorWhy && sim.distractorWhy[name]) || "You won't need it for this job.";
    return { run: next, said: "Put the " + name + " back. " + reason };
  }

  /** Does one move. A wrong move explains why and the step stays until it's done right. */
  function act(sim, run, choice) {
    const next = copy(run);
    const step = current(sim, next);
    if (!step) return { run: next, right: false, said: "The job is already finished." };
    const missing = list(step.uses).filter(function (item) { return next.picked.indexOf(item) === -1; });
    const picked = text(choice, MAX_TEXT);
    if (picked === text(step.do)) {
      if (missing.length) {
        next.log.push({ step: next.step, act: picked, right: false, missing: missing });
        next.mistakes.push({ step: next.step, kind: "missing", what: missing.join(", ") });
        return { run: next, right: false, said: "Right idea, but you need the " + missing.join(" and ") + " first." };
      }
      next.log.push({ step: next.step, act: picked, right: true });
      next.step += 1;
      if (next.step >= sim.steps.length) next.done = true;
      return { run: next, right: true, said: text(step.why) + (next.done ? " Job done." : "") };
    }
    const wrong = step.wrong.find(function (option) { return text(option.do) === picked; });
    next.log.push({ step: next.step, act: picked, right: false });
    next.mistakes.push({ step: next.step, kind: "move", what: picked });
    return { run: next, right: false, said: wrong ? text(wrong.why) : "That isn't one of the choices." };
  }

  /** A hint costs a clean run. It names what to grab, then the first words of the move. */
  function hint(sim, run) {
    const next = copy(run);
    const step = current(sim, next);
    if (!step) return { run: next, said: "" };
    next.hints += 1;
    const missing = list(step.uses).filter(function (item) { return next.picked.indexOf(item) === -1; });
    if (missing.length) return { run: next, said: "Grab the " + missing.join(" and ") + "." };
    return { run: next, said: "Start with: \"" + text(step.do).split(" ").slice(0, 4).join(" ") + "...\"" };
  }

  /** Scores a finished run. Clean means no mistakes and no hints. */
  function score(sim, run) {
    const moves = run.log.filter(function (entry) { return entry.act; }).length;
    return {
      finished: run.done,
      clean: run.done && run.mistakes.length === 0 && run.hints === 0,
      mistakes: run.mistakes.length,
      hints: run.hints,
      accuracy: moves ? Math.round((sim.steps.length / Math.max(moves, sim.steps.length)) * 100) : 0,
      weakSteps: Array.from(new Set(run.mistakes.map(function (m) { return m.step + 1; }))).sort(function (a, b) { return a - b; })
    };
  }

  /**
   * Mastery needs two clean runs at least a day apart, so it shows you remember it and didn't just repeat it.
   * history: [{ clean: true, at: milliseconds }]
   */
  function mastery(history, gapMs) {
    const gap = gapMs == null ? 24 * 60 * 60 * 1000 : gapMs;
    const clean = (history || []).filter(function (h) { return h && h.clean && Number.isFinite(h.at); }).map(function (h) { return h.at; }).sort(function (a, b) { return a - b; });
    if (!clean.length) return (history || []).length ? "learning" : "new";
    if (clean[clean.length - 1] - clean[0] >= gap) return "mastered";
    return "practiced";
  }

  /** The robot player: finishes the job using only the rules, or says why it can't. */
  function playtest(sim) {
    let run = start(sim, "robot");
    const needed = list(sim.tools).concat(list(sim.parts));
    needed.forEach(function (item) { run = pick(sim, run, item).run; });
    let guard = 0;
    while (!run.done && guard < MAX_STEPS * 2) {
      guard += 1;
      const step = current(sim, run);
      const done = act(sim, run, step.do);
      if (!done.right) return { ok: false, step: run.step + 1, said: done.said };
      run = done.run;
    }
    return { ok: run.done && score(sim, run).clean, moves: run.log.length };
  }

  /**
   * A teacher or parent writes the job as numbered steps and Buddy turns it into a simulation draft.
   * Format:
   *   Title: Change a flat tire
   *   Tools: jack, lug wrench
   *   1. Loosen the lug nuts | Why: they're easier to turn with the wheel on the ground | Not: Jack the car up first - the wheel will spin
   * Lines starting with "Safety:" mark the next step as the safety step. A step with "Risky" in it is a hazard.
   */
  function fromSteps(written) {
    const raw = String(written || "").slice(0, 20000);
    const sim = { id: "", title: "", field: "", tools: [], parts: [], distractors: [], steps: [], status: "draft_needs_review" };
    let safetyNext = false;
    raw.split(/\r?\n/).forEach(function (line) {
      const clean = line.trim();
      let match;
      if ((match = clean.match(/^title:\s*(.+)$/i))) sim.title = text(match[1], 120);
      else if ((match = clean.match(/^field:\s*(.+)$/i))) sim.field = text(match[1], 60);
      else if ((match = clean.match(/^tools:\s*(.+)$/i))) sim.tools = list(match[1].split(","));
      else if ((match = clean.match(/^parts:\s*(.+)$/i))) sim.parts = list(match[1].split(","));
      else if ((match = clean.match(/^(?:wrong picks|distractors):\s*(.+)$/i))) sim.distractors = list(match[1].split(","));
      else if (/^safety:?\s*$/i.test(clean)) safetyNext = true;
      else if ((match = clean.match(/^\d+[.)]\s*(.+)$/))) {
        const parts = match[1].split("|").map(function (piece) { return piece.trim(); });
        const step = { do: text(parts[0]), why: "", wrong: [], uses: [] };
        parts.slice(1).forEach(function (piece) {
          let m;
          if ((m = piece.match(/^why:\s*(.+)$/i))) step.why = text(m[1]);
          else if ((m = piece.match(/^not:\s*(.+?)\s+-\s+(.+)$/i))) step.wrong.push({ do: text(m[1]), why: text(m[2]) });
          else if ((m = piece.match(/^uses:\s*(.+)$/i))) step.uses = list(m[1].split(","));
          else if (/^risky$/i.test(piece)) step.hazard = true;
        });
        if (safetyNext) { step.safety = true; safetyNext = false; }
        sim.steps.push(step);
      }
    });
    sim.id = text(sim.title, 60).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "untitled-job";
    if (sim.id.length < 3) sim.id = sim.id + "-job";
    return { sim: sim, problems: check(sim) };
  }

  /**
   * Turns a played run into lesson records Buddy can learn from later: what the step was, what was chosen, and why.
   * These come from DreamCo's own lessons, but they still wait for owner review before any training uses them.
   */
  function lessonRecords(sim, run) {
    return run.log.filter(function (entry) { return entry.act; }).map(function (entry) {
      const step = sim.steps[entry.step];
      const wrong = step.wrong.find(function (option) { return text(option.do) === entry.act; });
      let reason = "";
      if (entry.right) reason = text(step.why);
      else if (entry.missing && entry.missing.length) reason = "Right move, but it needs the " + entry.missing.join(" and ") + " first.";
      else if (wrong) reason = text(wrong.why);
      else reason = "That isn't one of the choices for this step.";
      return {
        schema: "dreamco.skill_sim_record.v1",
        sim: sim.id,
        step: entry.step + 1,
        situation: text(step.do),
        chosen: entry.act,
        correct: entry.right,
        reason: reason,
        kind: entry.right ? "right" : entry.missing && entry.missing.length ? "missing_tool" : wrong ? "wrong_move" : "unknown_choice",
        missing: entry.missing ? entry.missing.slice() : [],
        training_status: "REVIEW_PENDING_NOT_TRAINING_APPROVED"
      };
    });
  }

  root.DreamSkill = { check: check, start: start, current: current, toolbox: toolbox, choices: choices, pick: pick, act: act, hint: hint, score: score, mastery: mastery, playtest: playtest, fromSteps: fromSteps, lessonRecords: lessonRecords };
})(typeof globalThis !== "undefined" ? globalThis : this);
