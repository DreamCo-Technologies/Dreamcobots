(function () {
  const by = function (id) { return document.getElementById(id); };
  const S = DreamStudy;
  const KEY = "dreamco.reverse_project";
  let project = null;
  let report = null;
  let asking = null;

  Object.keys(S.RIGHTS).forEach(function (key) { const o = document.createElement("option"); o.value = key; o.textContent = S.RIGHTS[key]; by("right").append(o); });
  by("right").addEventListener("change", function () {
    const need = { permission: "Who said yes?", open: "Which license?" }[by("right").value];
    by("note-box").hidden = !need;
    by("note-label").textContent = need || "";
  });

  const make = function (tag, text, name) { const node = document.createElement(tag); if (text !== undefined) node.textContent = text; if (name) node.className = name; return node; };
  function save(name, text, type) { const link = make("a"); link.href = URL.createObjectURL(new Blob([text], { type: type })); link.download = name; link.click(); setTimeout(function () { URL.revokeObjectURL(link.href); }, 1000); }
  const slug = function () { return project.name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "study"; };

  /** Try a change; show the reason in place if it is refused. */
  function change(step, says) {
    try { project = step(); if (says) says.textContent = ""; show(); return true; } catch (error) { if (says) says.textContent = error.message; return false; }
  }

  function show() {
    try { if (project) localStorage.setItem(KEY, JSON.stringify(project)); } catch (error) { /* Saving on the device is a convenience. */ }
    by("work").hidden = !project;
    by("step-right").hidden = Boolean(project);
    if (!project) return;
    document.querySelector("h1").textContent = "Studying " + project.name;
    by("fact-count").textContent = String(project.facts.length);
    by("facts").replaceChildren.apply(by("facts"), project.facts.map(function (fact) {
      const row = make("li", fact.text);
      if (fact.items.length && ["form", "table"].indexOf(fact.kind) === -1) { const more = make("details"); more.append(make("summary", "See " + (fact.items.length === 200 ? "the first 200" : fact.items.length)), make("small", fact.items.join(", "))); row.append(more); }
      row.append(make("small", fact.sure + " · " + fact.from));
      return row;
    }));
    by("ask-box").hidden = !report;
    if (!by("rules").contains(document.activeElement)) rules();
    const now = S.status(project);
    by("next").textContent = now.finished ? now.next : "Next: " + now.next;
    by("build-app").setAttribute("aria-disabled", String(!now.ready));
    if (now.ready) { by("brief").textContent = S.brief(project); by("build-app").href = "app-builder.html#idea=" + encodeURIComponent(S.brief(project).slice(0, 12000)); }
    else { by("brief").textContent = now.next; by("build-app").removeAttribute("href"); }
    by("copy-says").textContent = by("copy-says").textContent || (project.copy_check ? project.copy_check.text : "");
  }

  function rules() {
    by("rules").replaceChildren.apply(by("rules"), project.rules.map(function (rule) {
      const box = make("div", undefined, "rule");
      const says = make("p");
      says.setAttribute("role", "status");
      [["when", "When"], ["then", "Then"]].forEach(function (part) {
        const label = make("label", part[1]);
        const field = make("textarea");
        field.rows = 2;
        field.value = rule[part[0]];
        field.maxLength = 300;
        field.addEventListener("change", function () { change(function () { return S.setRule(project, rule.id, { [part[0]]: field.value }); }, says); });
        label.append(field);
        box.append(label);
      });
      const agree = make("label", undefined, "agree");
      const tick = make("input");
      tick.type = "checkbox";
      tick.checked = rule.agreed;
      tick.addEventListener("change", function () { if (!change(function () { return S.setRule(project, rule.id, { agreed: tick.checked }); }, says)) tick.checked = false; });
      agree.append(tick, "This is right");
      const row = make("div", undefined, "study-row");
      [["pass", "My version does this"], ["fail", "Mine doesn't yet"]].forEach(function (choice) {
        const button = make("button", choice[1], "btn " + (rule.result === choice[0] ? "btn-primary" : "btn-outline"));
        button.type = "button";
        button.setAttribute("aria-pressed", String(rule.result === choice[0]));
        button.addEventListener("click", function () { change(function () { return S.setRule(project, rule.id, { result: rule.result === choice[0] ? null : choice[0] }); }); rules(); });
        if (rule.agreed) row.append(button);
      });
      const drop = make("button", "Remove", "btn btn-outline");
      drop.type = "button";
      drop.addEventListener("click", function () { change(function () { return S.setRule(project, rule.id, { remove: true }); }); rules(); });
      row.append(drop);
      box.append(agree, row, says);
      return box;
    }));
  }

  by("start").addEventListener("click", function () { change(function () { return S.start(by("name").value, by("kind").value, by("right").value, by("right-note").value); }, by("start-says")); });
  by("file").addEventListener("change", async function () {
    const says = by("file-says");
    for (const file of Array.from(by("file").files)) {
      says.textContent = "Reading " + file.name + "…";
      try {
        if (file.size > 256 * 1024 * 1024) throw new Error("That file is over 256 MB. Try a smaller one.");
        const found = await DreamReader.read(await file.arrayBuffer(), file.name);
        project = S.addFile(project, found, DreamReader.facts(found));
        report = found;
        says.textContent = ["Read " + file.name + "."].concat(found.warnings).join(" ");
        show();
      } catch (error) { says.textContent = file.name + ": " + error.message; }
    }
    by("file").value = "";
  });
  by("fetch-link").addEventListener("click", async function () {
    const says = by("file-says");
    const button = by("fetch-link");
    button.disabled = true;
    try {
      const got = await DreamFetch.fetchAndAnalyze(by("link").value, { onProgress: function (text) { says.textContent = text; } });
      let read = 0;
      for (const item of got.items) {
        try {
          project = S.addFile(project, item.report, item.facts);
          report = item.report;
          read += 1;
        } catch (error) { says.textContent = error.message; show(); return; }
      }
      says.textContent = ["Fetched and read " + read + (read === 1 ? " file." : " files.")].concat(got.notes).join(" ");
      by("link").value = "";
      show();
    } catch (error) { says.textContent = error.message; }
    finally { button.disabled = false; }
  });
  by("link").addEventListener("keydown", function (event) { if (event.key === "Enter") by("fetch-link").click(); });
  const note = function (guess) { if (change(function () { return S.addNote(project, by("note").value, guess); }, by("file-says"))) by("note").value = ""; };
  by("add-note").addEventListener("click", function () { note(false); });
  by("add-guess").addEventListener("click", function () { note(true); });
  by("ask").addEventListener("click", function () { by("answer").textContent = DreamReader.answer(report, by("question").value) || "I can't tell that from this file. Ask what's inside, what it needs, or what it stores."; });
  by("question").addEventListener("keydown", function (event) { if (event.key === "Enter") by("ask").click(); });
  by("draft").addEventListener("click", function () { change(function () { return S.draft(project); }); rules(); });
  ["changes", "different"].forEach(function (id) { by(id).addEventListener("input", function () { change(function () { return S.setYours(project, by("changes").value.split("\n"), by("different").value); }); }); });
  by("build-app").addEventListener("click", function (event) { if (by("build-app").getAttribute("aria-disabled") === "true") { event.preventDefault(); by("next").scrollIntoView({ block: "center" }); } });
  by("copy").addEventListener("click", async function () { try { await navigator.clipboard.writeText(S.brief(project)); by("copy").textContent = "Copied"; } catch (error) { by("next").textContent = S.status(project).ready ? "Open \"See the plan\" and copy it from there." : "Next: " + S.status(project).next; } });
  by("compare").addEventListener("click", async function () {
    try {
      const both = [by("original").files[0], by("mine").files[0]];
      if (!both[0] || !both[1]) throw new Error("Choose both files.");
      const texts = await Promise.all(both.map(function (f) { return f.text(); }));
      project = Object.assign({}, project, { copy_check: S.compare(texts[0], texts[1]) });
      by("copy-says").textContent = project.copy_check.text;
      show();
    } catch (error) { by("copy-says").textContent = error.message; }
  });
  by("no-code").addEventListener("click", function () {
    if (project.files.some(function (f) { return ["code", "zip", "dex"].indexOf(f.format) !== -1; })) { by("copy-says").textContent = "You opened its code in this study, so please compare the files."; return; }
    project = Object.assign({}, project, { copy_check: { ok: true, text: "You said you never had the original code, so there was nothing to compare." } });
    by("copy-says").textContent = project.copy_check.text;
    show();
  });
  by("save").addEventListener("click", function () { save(slug() + "-study.json", JSON.stringify(project, null, 2), "application/json"); });
  by("report").addEventListener("click", function () { save(slug() + "-report.md", S.document(project), "text/markdown"); });
  by("clear").addEventListener("click", function () {
    if (asking === null) { by("clear").textContent = "Tap again to erase this study"; asking = setTimeout(function () { asking = null; by("clear").textContent = "Start a new one"; }, 4000); return; }
    try { localStorage.removeItem(KEY); } catch (error) { /* Nothing was saved. */ }
    location.href = location.pathname;
  });
  function restore(raw) { project = S.load(raw); by("changes").value = project.changes.join("\n"); by("different").value = project.different; show(); rules(); }
  by("load").addEventListener("change", async function () { try { restore(JSON.parse(await by("load").files[0].text())); } catch (error) { by("start-says").textContent = "That is not a saved DreamCo study."; } });

  const wanted = /^#study=(.*)/.exec(location.hash);
  try { if (wanted) by("name").value = decodeURIComponent(wanted[1]).slice(0, 80); } catch (error) { /* A broken link just leaves the box empty. */ }
  if (!wanted) try { const kept = localStorage.getItem(KEY); if (kept) restore(JSON.parse(kept)); } catch (error) { /* Start fresh. */ }
})();
