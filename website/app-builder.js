(function () {
  const by = function (id) { return document.getElementById(id); };
  const KEEP = 30;
  let link = null;
  let project = null;
  let stopper = null;
  let token = "";
  let page = "index.html";
  let errors = [];
  let fixesLeft = 0;

  // ---- small storage helpers. Private browsing can refuse storage, so nothing here may break the page.
  const slot = function (box, key) {
    return {
      get: function () { try { return JSON.parse(window[box].getItem(key)); } catch (error) { return null; } },
      set: function (value) { try { if (value === null) window[box].removeItem(key); else window[box].setItem(key, JSON.stringify(value)); return true; } catch (error) { return false; } }
    };
  };
  const tabLink = slot("sessionStorage", "dreamco-app-model");
  const keptLink = slot("localStorage", "dreamco-app-model");
  const pending = slot("sessionStorage", "dreamco-app-signin");
  const running = slot("localStorage", "dreamco-app-running");

  let database = null;
  function shelf(mode, use) {
    database = database || new Promise(function (done, fail) {
      const open = indexedDB.open("dreamco-app-builder", 1);
      open.onupgradeneeded = function () { open.result.createObjectStore("projects", { keyPath: "id" }); };
      open.onsuccess = function () { done(open.result); };
      open.onerror = function () { fail(open.error); };
    });
    return database.then(function (db) {
      return new Promise(function (done, fail) {
        const job = db.transaction("projects", mode);
        const request = use(job.objectStore("projects"));
        job.oncomplete = function () { done(request.result); };
        job.onerror = job.onabort = function () { fail(job.error); };
      });
    });
  }

  function say(text) { by("message").textContent = text; }

  function save() {
    project.updated = Date.now();
    const copy = JSON.parse(JSON.stringify(project));
    return shelf("readwrite", function (store) { return store.put(copy); }).then(list).catch(function () { say("This browser won't save projects. Download it before you leave."); });
  }

  function element(kind, text, more) {
    const node = document.createElement(kind);
    if (text) node.textContent = text;
    return Object.assign(node, more);
  }

  async function list() {
    let rows = [];
    try { rows = await shelf("readonly", function (store) { return store.getAll(); }); } catch (error) { rows = []; }
    by("saved").hidden = !rows.length;
    by("projects").replaceChildren.apply(by("projects"), rows.sort(function (a, b) { return b.updated - a.updated; }).map(function (row) {
      const box = element("div", "", { className: "maker-row" });
      box.append(
        element("button", row.name, { type: "button", className: "btn btn-outline", onclick: function () { open(row); } }),
        element("button", "Delete", { type: "button", className: "btn btn-outline", ariaLabel: "Delete " + row.name, onclick: async function () {
          if (!confirm("Delete " + row.name + "? This can't be undone.")) return;
          await shelf("readwrite", function (store) { return store.delete(row.id); });
          if (project && project.id === row.id) fresh();
          list();
        } })
      );
      return box;
    }));
  }

  // ---- the project
  const now = function () { return project.versions[project.at]; };

  function addVersion(files, request, by) {
    project.versions = project.versions.slice(0, project.at + 1).concat({ files: files, request: request, by: by, time: Date.now() }).slice(-KEEP);
    project.at = project.versions.length - 1;
  }

  function create(name, files, request, by) {
    project = { id: crypto.randomUUID(), name: name.replace(/\s+/g, " ").trim().slice(0, 60) || "My app", saved: {}, internet: false, versions: [], at: -1 };
    addVersion(files, request, by);
  }

  function open(row) {
    if (stopper) return;
    project = row;
    page = "index.html";
    fixesLeft = 0;
    render();
    // If the app froze the page last time, show it without running it.
    if (running.get() === row.id) { running.set(null); frame(""); say("This app did not finish loading last time, so it is paused. Press Undo, or Restart app to try again."); }
    else run();
    by("name").scrollIntoView({ block: "start" });
  }

  function fresh() {
    project = null;
    by("project").hidden = true;
    by("start").hidden = false;
    by("fresh").hidden = true;
    frame("");
    by("idea-label").textContent = "What should Buddy build?";
    by("build").textContent = link ? "Build it" : "Connect free model & build";
    by("idea").value = "";
    say("");
  }

  // A new frame each time. A reused one can stay blank after it has been hidden, and could keep old code alive.
  function frame(html) {
    const next = by("preview").cloneNode(false);
    next.srcdoc = html;
    by("preview").replaceWith(next);
  }

  function run() {
    errors = [];
    showErrors();
    token = crypto.randomUUID();
    const files = now().files;
    if (!files[page]) page = "index.html";
    running.set(project.id);
    frame(DreamApp.preview(files, page, { saved: project.saved, token: token, internet: project.internet }));
  }

  function render() {
    const files = now().files;
    by("project").hidden = false;
    by("start").hidden = true;
    by("fresh").hidden = false;
    by("name").textContent = project.name;
    by("about").textContent = now().by === "starter" ? "Ready-made starter. No model wrote this." : now().by === "you" ? "You edited this version." : "Written by " + now().by + ". Test it before you rely on it.";
    by("undo").disabled = project.at === 0;
    by("redo").disabled = project.at === project.versions.length - 1;
    by("internet").checked = project.internet;
    by("idea-label").textContent = "What should change?";
    by("build").textContent = "Change it";
    const chosen = files[by("file").value] === undefined ? "index.html" : by("file").value;
    by("file").replaceChildren.apply(by("file"), Object.keys(files).map(function (name) { return element("option", name, { value: name }); }));
    by("file").value = chosen;
    by("code").value = files[chosen];
    by("versions").replaceChildren.apply(by("versions"), project.versions.map(function (version, index) {
      return element("button", (index === project.at ? "✓ " : "") + version.request.slice(0, 80), { type: "button", className: "btn btn-outline", style: "display:block;margin:8px 0;text-align:left;min-height:44px;max-width:100%;white-space:normal", onclick: function () { go(index); } });
    }).reverse());
  }

  function go(index) {
    if (stopper || !project.versions[index]) return;
    project.at = index;
    fixesLeft = 0;
    render();
    run();
    save();
    say("Showing: " + now().request.slice(0, 100));
  }

  function showErrors() {
    by("problems").hidden = !errors.length;
    by("problem-list").replaceChildren.apply(by("problem-list"), errors.map(function (text) { return element("li", text); }));
  }

  addEventListener("message", function (event) {
    const data = event.data;
    // Only the preview that is showing now may speak, and it can only do these four things.
    if (event.source !== by("preview").contentWindow || !data || data.buddyApp !== token || !project) return;
    if (data.type === "error" && typeof data.value === "string") {
      if (errors.indexOf(data.value) === -1 && errors.length < 8) errors.push(data.value.slice(0, 600));
      showErrors();
    } else if (data.type === "ready") {
      running.set(null);
      if (errors.length && fixesLeft > 0 && by("auto").checked && link && !stopper) { fixesLeft -= 1; fix(); }
    } else if (data.type === "store" && data.value && typeof data.value === "object") {
      if (JSON.stringify(data.value).length < 500000) { project.saved = data.value; save(); }
    } else if (data.type === "open") {
      const next = DreamApp.localName(data.value, page);
      if (next && now().files[next]) { page = next; run(); } else say("That link goes outside the app: " + String(data.value).slice(0, 100));
    }
  });

  // ---- asking the model
  async function work(request, label) {
    if (stopper) return;
    if (!link) {
      // One tap: go straight to the free-model sign-in. The request is kept
      // and the build starts by itself when the user comes back connected.
      say("Connecting a free model first — your request is saved and will build when you return.");
      await connect();
      return;
    }
    stopper = new AbortController();
    by("build").disabled = by("fix").disabled = true;
    by("stop").hidden = by("writing").hidden = false;
    by("writing").textContent = "";
    let done = false;
    try {
      const made = await DreamApp.build(link, request, project ? now().files : null, {
        signal: stopper.signal,
        internet: project ? project.internet : false,
        history: project ? project.versions.slice(0, project.at + 1).filter(function (row) { return row.by !== "starter" && row.by !== "you"; }).map(function (row) { return row.request; }) : [],
        onStep: say,
        onText: function (text) { by("writing").textContent = text.slice(-1500); by("writing").scrollTop = 1e6; }
      });
      if (project) addVersion(made.files, label || request, made.model); else create(request.split(/[.\n]/)[0], made.files, request, made.model);
      page = "index.html";
      render();
      run();
      save();
      say((made.said || "Done.") + " (" + made.requests + (made.requests === 1 ? " request" : " requests") + " used)");
      done = true;
      by("name").scrollIntoView({ block: "start" });
    } catch (error) {
      say(error.message + (project ? " Your project has not changed." : ""));
      if (error.kind === "signin") { setLink(null); by("model").open = true; }
      if (error.kind === "offline" || error.kind === "blocked" || error.kind === "model" || error.kind === "limit") by("model").open = true;
    } finally {
      stopper = null;
      by("build").disabled = by("fix").disabled = false;
      by("stop").hidden = by("writing").hidden = true;
    }
    return done;
  }

  function fix() { return work(DreamApp.fixRequest(errors), "Fix: " + errors[0].slice(0, 60)); }

  // ---- the model connection
  function setLink(next, remember) {
    link = next;
    tabLink.set(next);
    keptLink.set(next && remember ? next : null);
    by("model-state").textContent = "Model: " + (!next ? "not connected" : next.kind === "openrouter" ? "connected to OpenRouter (free)" : next.kind === "ollama" ? next.model + " on this computer" : next.model + " at " + new URL(next.address).host);
    by("disconnect").hidden = !next;
    by("connect").hidden = Boolean(next && next.kind === "openrouter");
    by("pick-row").hidden = !next || next.kind !== "openrouter";
    if (!project) by("build").textContent = next ? "Build it" : "Connect free model & build";
    if (next && next.kind === "openrouter") loadModels();
  }

  async function loadModels() {
    let rows = [];
    try { const response = await fetch("https://openrouter.ai/api/v1/models", { credentials: "omit", referrerPolicy: "no-referrer" }); if (response.ok) rows = DreamApp.freeModels(await response.json()); } catch (error) { rows = []; }
    if (!link || link.kind !== "openrouter") return;
    by("pick").replaceChildren.apply(by("pick"), [element("option", "Automatic (any free model)", { value: "openrouter/free" })].concat(rows.map(function (row) { return element("option", row.name, { value: row.id }); })));
    // A named coding model gives steadier results than a random one, and the automatic pick is its backup.
    if (!link.chosen && rows.length) link.model = rows[0].id;
    by("pick").value = link.model;
    if (by("pick").selectedIndex === -1) by("pick").value = link.model = "openrouter/free";
    remember();
  }

  function remember() { tabLink.set(link); if (keptLink.get()) keptLink.set(link); }

  async function connect() {
    const flow = await DreamApp.signIn(location.origin + location.pathname);
    if (!pending.set({ secret: flow.secret, state: flow.state, idea: by("idea").value, project: project ? project.id : null, keep: by("remember").checked })) { say("This browser is blocking storage, so sign-in can't finish. Turn off private browsing and try again."); return; }
    location.assign(flow.address);
  }

  async function comeBack() {
    const query = new URLSearchParams(location.search);
    const code = query.get("code");
    const wait = pending.get();
    if (!code && !wait) return null;
    pending.set(null);
    history.replaceState(null, "", location.pathname);
    if (wait) by("idea").value = wait.idea || "";
    if (!code) { say("You came back without connecting. Nothing was changed."); return wait; }
    if (!wait || (query.get("state") && query.get("state") !== wait.state)) { say("That sign-in didn't start in this tab. Press Connect free model again."); by("model").open = true; return wait; }
    try {
      setLink({ kind: "openrouter", key: await DreamApp.finishSignIn(code, wait.secret), model: "openrouter/free" }, wait.keep);
      if (!wait.project && wait.idea && wait.idea.trim()) { say("Connected. Building your request now."); fixesLeft = 1; if (await work(wait.idea.trim())) by("idea").value = ""; }
      else say("Connected. Press " + (wait.project ? "Change it" : "Build it") + " when you're ready.");
    } catch (error) { say(error.message || "Sign-in didn't finish. Try again."); by("model").open = true; }
    return wait;
  }

  function download(blob, name) {
    const node = element("a", "", { href: URL.createObjectURL(blob), download: name });
    node.click();
    setTimeout(function () { URL.revokeObjectURL(node.href); }, 10000);
  }
  const fileName = function () { return project.name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40) || "app"; };

  by("origin").textContent = location.origin;
  by("build").addEventListener("click", async function () {
    const request = by("idea").value.trim();
    if (!request) { say("Type what you want first."); return; }
    fixesLeft = 1;
    if (await work(request)) by("idea").value = "";
  });
  by("fix").addEventListener("click", fix);
  by("stop").addEventListener("click", function () { if (stopper) stopper.abort(); });
  by("fresh").addEventListener("click", function () { if (!stopper) fresh(); });
  by("run").addEventListener("click", function () { run(); });
  by("undo").addEventListener("click", function () { go(project.at - 1); });
  by("redo").addEventListener("click", function () { go(project.at + 1); });
  by("internet").addEventListener("change", function () { project.internet = by("internet").checked; save(); run(); });
  by("file").addEventListener("change", function () { by("code").value = now().files[by("file").value]; });
  by("save-code").addEventListener("click", function () {
    if (stopper) return;
    const name = by("file").value;
    const files = Object.assign({}, now().files);
    files[name] = by("code").value;
    addVersion(files, "You edited " + name, "you");
    render();
    run();
    save();
  });
  by("save-page").addEventListener("click", function () {
    const files = now().files;
    if (Object.keys(files).filter(function (name) { return /\.html$/.test(name); }).length > 1) { say("This project has several pages. Use Download all files."); return; }
    download(new Blob([DreamApp.join(files)], { type: "text/html" }), fileName() + ".html");
  });
  by("save-zip").addEventListener("click", function () { download(DreamApp.zip(now().files), fileName() + ".zip"); });
  by("save-publish").addEventListener("click", function () {
    download(DreamApp.zip(DreamApp.publishPack(now().files, project.name)), fileName() + "-publish.zip");
    say("Publish pack downloaded. Its README shows how to put this app online free with GitHub Pages.");
  });
  by("connect").addEventListener("click", connect);
  by("disconnect").addEventListener("click", function () { setLink(null); say("Disconnected. The key was removed from this device."); });
  by("pick").addEventListener("change", function () { link.model = by("pick").value; link.chosen = true; remember(); });
  by("use-ollama").addEventListener("click", function () { setLink({ kind: "ollama", address: "http://127.0.0.1:11434", model: by("ollama-model").value.trim() }, by("remember").checked); say("Buddy will use Ollama on this computer."); });
  by("use-other").addEventListener("click", function () {
    try {
      if (!by("other-model").value.trim()) throw new Error("Type the model name.");
      setLink({ kind: "other", address: DreamApp.safeAddress(by("other-address").value.trim()), model: by("other-model").value.trim(), key: by("other-key").value.trim() });
      by("other-key").value = "";
      say("Buddy will use " + link.model + ".");
    } catch (error) { say(error.message); }
  });
  DreamStarters.forEach(function (starter) {
    by("starters").append(element("button", starter.name, { type: "button", className: "btn btn-outline", onclick: function () {
      if (stopper) return;
      create(starter.name, Object.assign({}, starter.files), "Starter: " + starter.name, "starter");
      page = "index.html";
      render();
      run();
      save();
      by("name").scrollIntoView({ block: "start" });
    } }));
  });

  (async function () {
    const kept = tabLink.get() || keptLink.get();
    if (kept && kept.kind) setLink(kept, Boolean(keptLink.get()));
    const back = await comeBack();
    // Another page can hand over a request. It waits in the box until the person presses Build.
    if (location.hash.indexOf("#idea=") === 0) {
      try { by("idea").value = decodeURIComponent(location.hash.slice(6)).slice(0, 12000); say(link ? "Your request is ready. Press Build it." : "Your request is ready. One tap connects a free model and builds it."); } catch (error) { say("That link is broken. Type your request."); }
    }
    await list();
    if (back && back.project) {
      const row = await shelf("readonly", function (store) { return store.get(back.project); }).catch(function () { return null; });
      if (row) open(row);
    }
  })();
})();
