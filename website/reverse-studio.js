// DreamCo's own reverse-engineering method: study something you may study, write down how it
// behaves, add your own changes, build your own version, then prove it works and is not a copy.
(function (root) {
  const RIGHTS = { own: "It's mine", permission: "The owner said yes", open: "Its license allows it", public: "I'm only using it the normal way and writing down what I see" };
  const STEPS = ["right", "look", "rules", "yours", "build", "check"];

  function start(name, kind, right, note) {
    const title = String(name || "").trim().slice(0, 80);
    if (!title) throw new Error("Give it a name first.");
    if (!RIGHTS[right]) throw new Error("Choose why you may study it.");
    if (right === "permission" && String(note || "").trim().length < 5) throw new Error("Write who said yes.");
    if (right === "open" && !/[a-z]{2}/i.test(note || "")) throw new Error("Write the license name, such as MIT.");
    return { schema: "dreamco.reverse_project.v1", name: title, kind: String(kind || "other"), right: right, right_note: String(note || "").trim().slice(0, 200), files: [], facts: [], rules: [], changes: [], different: "", next: 1 };
  }

  const copy = function (project) { return JSON.parse(JSON.stringify(project)); };
  function id(project, letter) { const value = letter + project.next; project.next += 1; return value; }

  function addFile(project, report, facts) {
    if (project.right === "public" && ["code", "elf", "pe", "mach-o", "dex", "wasm", "zip"].indexOf(report.format) !== -1) throw new Error("You said you're only using it the normal way. To open its files, it must be yours, licensed, or allowed by the owner.");
    const next = copy(project);
    if (next.files.some(function (f) { return f.sha256 === report.sha256; })) return next;
    next.files.push({ name: report.name, sha256: report.sha256, bytes: report.bytes, format: report.format });
    facts.forEach(function (fact) { next.facts.push({ id: id(next, "F"), sure: "read from the file", kind: fact.kind, text: fact.text, items: fact.items.slice(0, 200), from: fact.from }); });
    return next;
  }

  function addNote(project, text, guess) {
    const clean = String(text || "").replace(/\s+/g, " ").trim().slice(0, 500);
    if (clean.length < 5) throw new Error("Write what you saw.");
    const next = copy(project);
    next.facts.push({ id: id(next, "F"), sure: guess ? "a guess" : "you saw it", kind: "note", text: clean, items: [], from: "your notes" });
    return next;
  }

  const words = function (list, most) { const n = most || 8; return list.slice(0, n).join(", ") + (list.length > n ? " and " + (list.length - n) + " more" : ""); };
  const human = function (name) { return String(name).replace(/([a-z])([A-Z])/g, "$1 $2").replace(/[_-]+/g, " ").toLowerCase(); };

  /** Draft rules for how it behaves. Every draft names the fact behind it, and a person must check it. */
  function draft(project) {
    const next = copy(project);
    const have = new Set(next.rules.map(function (r) { return r.when; }));
    const add = function (fact, when, then) { if (!have.has(when) && next.rules.length < 60) { have.add(when); next.rules.push({ id: id(next, "R"), when: when, then: then, from: [fact.id], agreed: false, result: null }); } };
    next.facts.forEach(function (fact) {
      const items = fact.items;
      if (fact.kind === "form") {
        add(fact, "someone fills in " + words(items.map(human)) + " and sends it", "it is accepted and they see that it worked");
        add(fact, "someone sends that form with " + human(items[0]) + " missing", "nothing is saved and they are told what is missing");
      }
      if (fact.kind === "table") add(fact, "a new record is added to " + human(items[0]), "it keeps " + words(items.slice(1).map(human)) + " and can be found again");
      if (fact.kind === "routes") items.slice(0, 20).forEach(function (route) {
        const parts = route.split(" ");
        const thing = human(parts[1].split("/").filter(function (p) { return p && !/^[:{<]/.test(p) && !/^(api|v\d+)$/i.test(p); }).join(" ")) || "the start page";
        const one = /[:{<]/.test(parts[1]);
        const said = { GET: ["someone asks for " + (one ? "one item from " : "") + thing, one ? "they get that item, or a clear message if it does not exist" : "they get the right information"], POST: ["someone sends new " + thing, "it is checked, saved once, and confirmed"], PUT: ["someone changes " + thing, "the change is saved and shown"], PATCH: ["someone changes " + thing, "the change is saved and shown"], DELETE: ["someone deletes " + thing, "it is gone, and only someone allowed to delete it could do it"] }[parts[0]];
        if (said) add(fact, said[0], said[1]);
      });
      if (fact.kind === "permissions") add(fact, "it needs " + words(items.map(human), 4), "it asks at the moment it is needed, says why, and still works if the person says no");
      if (fact.kind === "screens") items.slice(0, 10).forEach(function (screen) { add(fact, "someone opens " + human(screen), "they can finish what that screen is for and go back"); });
      if (fact.kind === "buttons") items.slice(0, 10).forEach(function (button) { add(fact, "someone presses \"" + button + "\"", "it does what the button says, or explains why it can't"); });
      if (fact.kind === "note" && fact.sure !== "a guess") {
        const said = fact.text.match(/^(?:when|if)\s+(.+?),\s*(?:then\s+)?(.+?)\.?$/i);
        if (said) add(fact, said[1], said[2]); else add(fact, fact.text.replace(/\.$/, "") + " (seen)", "describe what should happen");
      }
    });
    return next;
  }

  function setRule(project, ruleId, change) {
    const next = copy(project);
    const rule = next.rules.find(function (r) { return r.id === ruleId; });
    if (!rule) throw new Error("That rule is gone.");
    if (change.remove) next.rules = next.rules.filter(function (r) { return r !== rule; });
    ["when", "then"].forEach(function (key) { if (typeof change[key] === "string") { if (change[key].trim() !== rule[key]) rule.result = null; rule[key] = change[key].trim().slice(0, 300); } });
    if ("agreed" in change) {
      if (change.agreed && (rule.when.length < 3 || rule.then.length < 3 || rule.then === "describe what should happen")) throw new Error("Finish that rule first.");
      rule.agreed = Boolean(change.agreed);
    }
    if ("result" in change) rule.result = change.result;
    return next;
  }

  function setYours(project, changes, different) {
    const next = copy(project);
    next.changes = Array.from(new Set(changes.map(function (c) { return String(c).replace(/\s+/g, " ").trim().slice(0, 200); }).filter(function (c) { return c.length > 4; })));
    next.different = String(different || "").replace(/\s+/g, " ").trim().slice(0, 500);
    return next;
  }

  /** What is finished, and the one thing to do next. */
  function status(project) {
    const agreed = project.rules.filter(function (r) { return r.agreed; });
    const passed = agreed.filter(function (r) { return r.result === "pass"; });
    const done = {
      right: Boolean(RIGHTS[project.right]),
      look: project.facts.some(function (f) { return f.sure !== "a guess"; }),
      rules: agreed.length >= 3,
      yours: project.changes.length >= 2 && project.different.length >= 20,
      build: false,
      check: false
    };
    done.build = done.look && done.rules && done.yours;
    done.check = done.build && passed.length === agreed.length && Boolean(project.copy_check) && project.copy_check.ok;
    const say = { right: "Say why you may study it.", look: "Open a file, or write down one thing you saw.", rules: "Agree on " + Math.max(0, 3 - agreed.length) + " more rules for how it works.", yours: project.changes.length < 2 ? "Add " + (2 - project.changes.length) + " more changes of your own." : "Say what makes yours different, in a sentence.", build: "Build your version.", check: "Test your version against each rule, then check it isn't a copy." };
    const next = STEPS.find(function (step) { return !done[step]; });
    return { done: done, next: next ? say[next] : "Finished. Every rule passed and your version isn't a copy.", agreed: agreed.length, passed: passed.length, ready: done.build, finished: !next };
  }

  /** The build brief. It holds rules and your changes, never the studied code. */
  function brief(project) {
    const now = status(project);
    if (!now.ready) throw new Error(now.next);
    const rules = project.rules.filter(function (r) { return r.agreed; });
    return ["Build an original product. Do not copy the name, wording, look, pictures or code of anything else.", "", "What makes it different: " + project.different, "", "It must include:"]
      .concat(project.changes.map(function (c) { return "- " + c; }), ["", "It must follow these rules:"], rules.map(function (r, i) { return (i + 1) + ". When " + r.when + ", " + r.then + "."; }),
        ["", "It must work on a phone, be usable with a keyboard and screen reader, show clear error messages, and never collect more personal information than it needs."]).join("\n");
  }

  function document_(project) {
    const now = status(project);
    const rows = function (list, line) { return list.length ? list.map(line).join("\n") : "None yet."; };
    return ["# " + project.name + ": study and plan", "", "Made with DreamCo's reverse-engineering platform. Next step: " + now.next, "", "## Right to study it", "", RIGHTS[project.right] + (project.right_note ? " (" + project.right_note + ")" : ""), "", "## What we know", "",
      rows(project.facts, function (f) { return "- " + f.id + ": " + f.text + (f.items.length ? " " + words(f.items, 12) + "." : "") + " [" + f.sure + "; " + f.from + "]"; }), "", "## How it works", "",
      rows(project.rules, function (r) { return "- " + r.id + (r.agreed ? "" : " (draft)") + ": When " + r.when + ", " + r.then + ". From " + r.from.join(", ") + "." + (r.result ? " Test: " + r.result + "." : ""); }), "", "## What is ours", "", rows(project.changes, function (c) { return "- " + c; }), "", project.different || "", "", "## Copy check", "",
      project.copy_check ? project.copy_check.text : "Not done yet.", "", "This is not legal advice. Names, logos, patents and contracts can still matter.", ""].join("\n");
  }

  const pieces = function (text) { return (String(text).replace(/\/\*[\s\S]*?\*\/|^\s*(?:\/\/|#).*$/gm, "").match(/[A-Za-z_$][\w$]*|\d+(?:\.\d+)?|[^\s\w]/g) || []).filter(function (p) { return !/^[;,(){}[\]]$/.test(p); }); };

  /** How much of your version also appears, piece by piece, in the original. */
  function compare(original, mine) {
    const SIZE = 12;
    const first = pieces(original);
    const second = pieces(mine);
    if (first.length < 60 || second.length < 60) throw new Error("Both files need more in them for a fair check.");
    const known = new Set();
    for (let i = 0; i + SIZE <= first.length; i += 1) known.add(first.slice(i, i + SIZE).join(" "));
    const same = new Uint8Array(second.length);
    for (let i = 0; i + SIZE <= second.length; i += 1) if (known.has(second.slice(i, i + SIZE).join(" "))) same.fill(1, i, i + SIZE);
    let longest = 0;
    let run = 0;
    same.forEach(function (hit) { run = hit ? run + 1 : 0; longest = Math.max(longest, run); });
    const share = same.reduce(function (a, b) { return a + b; }, 0) / second.length;
    const ok = share < 0.05 && longest < 60;
    return { share: Math.round(share * 1000) / 10, longest: longest, ok: ok, text: Math.round(share * 1000) / 10 + "% of your version matches the original word for word. " + (ok ? "That's low. It looks like your own work." : "That's too much. Rewrite the matching parts from your rules, without looking at the original.") };
  }

  function load(raw) {
    if (!raw || raw.schema !== "dreamco.reverse_project.v1" || !RIGHTS[raw.right] || ["files", "facts", "rules", "changes"].some(function (k) { return !Array.isArray(raw[k]); })) throw new Error("That is not a DreamCo study.");
    const text = function (v, most) { return String(v === undefined || v === null ? "" : v).slice(0, most || 500); };
    const next = start(raw.name, raw.kind, raw.right, raw.right_note);
    next.files = raw.files.slice(0, 200).map(function (f) { return { name: text(f.name), sha256: text(f.sha256, 64), bytes: Number(f.bytes) || 0, format: text(f.format, 20) }; });
    next.facts = raw.facts.slice(0, 2000).map(function (f) { return { id: text(f.id, 12), sure: text(f.sure, 40), kind: text(f.kind, 20), text: text(f.text), items: (Array.isArray(f.items) ? f.items : []).slice(0, 200).map(function (i) { return text(i, 200); }), from: text(f.from) }; });
    next.rules = raw.rules.slice(0, 200).map(function (r) { return { id: text(r.id, 12), when: text(r.when), then: text(r.then), from: (Array.isArray(r.from) ? r.from : []).map(function (i) { return text(i, 12); }), agreed: r.agreed === true, result: r.result === "pass" || r.result === "fail" ? r.result : null }; });
    next.changes = raw.changes.slice(0, 50).map(function (c) { return text(c, 200); });
    next.different = text(raw.different);
    next.next = Math.max(1, Number(raw.next) || 1, ...next.facts.concat(next.rules).map(function (r) { return (parseInt(r.id.slice(1), 10) || 0) + 1; }));
    // A copy check is only believed when it was done here with both files, so it is never loaded.
    return next;
  }

  root.DreamStudy = { RIGHTS: RIGHTS, start: start, addFile: addFile, addNote: addNote, draft: draft, setRule: setRule, setYours: setYours, status: status, brief: brief, document: document_, compare: compare, load: load };
})(typeof globalThis !== "undefined" ? globalThis : this);
