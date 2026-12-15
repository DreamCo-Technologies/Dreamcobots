const tabs = ["Dashboard", "Data", "Docs", "Bootcamp", "Arena", "Buddy", "Bots", "Deals", "Capabilities", "Memory", "Schedule", "Vibe", "Legal"];
let current = "Dashboard";

async function api(path, opts) {
  try {
    const res = await fetch(path, opts);
    if (!res.ok) throw new Error("bad status");
    return await res.json();
  } catch {
    return localApi(path, opts);
  }
}

let localBots = null;
async function getLocalBots() {
  if (localBots) return localBots;
  const res = await fetch("command-center/bots.json");
  localBots = await res.json();
  return localBots;
}

async function localApi(path, opts) {
  const bots = await getLocalBots();
  if (path === "/api/health") return { status: "ok", host: 'pages', bots: bots.length, mode: "local" };
  if (path.startsWith("/api/bots")) return { total: bots.length, bots: bots.slice(0, 200) };
  if (path === "/api/export/investor") return { dealsScored: 0, memoryItems: 0, revenue: "not connected" };
  if (path === "/api/capabilities") return { capabilities: [{ name: "Buddy router", status: "live" }, { name: "Voice", status: "needs_key" }] };
  if (path === "/api/memory") return { memory: [] };
  if (path === "/api/schedule") return { schedules: [] };
  if (path === "/api/legal/terms") return { title: "Terms", text: "Pages mode. No guaranteed revenue." };
  if (path === "/api/legal/privacy") return { title: "Privacy", text: "Local mode keeps data in this browser." };
  if (path === "/api/buddy/chat") {
    const message = JSON.parse(opts.body).message.toLowerCase();
    const target = message.includes("deal") ? "DealAnalyzer" : message.includes("build") ? "BuildBot" : "BuddyAI";
    return { reply: `Local mode. Matched ${target}.`, engine: "local-router" };
  }
  return { ok: true, mode: "local" };
}

function setTab(name) {
  current = name;
  render();
}

async function render() {
  document.getElementById("tabs").innerHTML = tabs.map((t) => `<button class="tab ${t===current?"active":""}" onclick="setTab('${t}')">${t}</button>`).join("");
  const app = document.getElementById("app");
  if (current === "Dashboard") {
    const health = await api("/api/health");
    const exportData = await api("/api/export/investor");
    app.innerHTML = `<div class="grid">
      <div class="card"><h2>Health</h2><p class="ok">${health.status}</p><p>${health.bots} bots cataloged</p></div>
      <div class="card"><h2>Live Buddy</h2><p><a href="https://dreamco-technologies.github.io/Dreamcobots/" target="_blank">Official Pages</a></p><p><a href="train.html">Train Hub</a></p><p><a href="https://dreamco-technologies.github.io/Dreamcobots/buddy.html">Buddy home</a></p></div>
      <div class="card"><h2>Investor export</h2><p>Deals scored: ${exportData.dealsScored}</p><p>Memory: ${exportData.memoryItems}</p><p class="warn">Revenue: ${exportData.revenue}</p></div>
    </div>`;
  }
  if (current === "Data") {
    let data;
    try {
      let response;
      for (const path of ["data/command-center/data-observability.json", "command-center/data/data-observability.json"]) {
        response = await fetch(path, { cache: "no-store" });
        if (response.ok) break;
      }
      if (!response || !response.ok) throw new Error("Data snapshot unavailable");
      data = await response.json();
    } catch {
      app.innerHTML = '<div class="card"><h2>Data observability</h2><p class="warn">No current snapshot. Run the command-center generator and publish its artifacts.</p></div>';
      return;
    }
    const s = data.summary || {};
    const safe = (value) => String(value ?? "").replace(/[&<>"\']/g, (char) => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","\'":"&#39;"}[char]));
    app.innerHTML = `<div class="grid">
      <div class="card"><h2>Dataset files</h2><p class="ok">${s.repository_dataset_files ?? 0}</p></div>
      <div class="card"><h2>Dataset cards</h2><p>${s.dataset_cards_or_manifests ?? 0}</p></div>
      <div class="card"><h2>Training requests</h2><p>${s.training_job_manifests ?? 0}</p><p class="warn">Requests are not completed training</p></div>
      <div class="card"><h2>Model artifacts</h2><p>${s.model_artifact_files ?? 0}</p></div>
      <div class="card"><h2>Unknown problem routes</h2><p>${s.unknown_problem_route_artifacts ?? 0}</p></div>
      <div class="card"><h2>Runtime catalog</h2><p>${s.runtime_catalog_available ? "Available to generator" : "Not present in snapshot environment"}</p></div>
    </div>
    <div class="card"><h2>Data sources</h2><p>Adapter presence is not proof of a live connection.</p><div class="grid">${(data.sources || []).map(x => `<div class="card"><strong>${safe(x.kind)}</strong><p>${safe(x.files)} repository files</p><p>${safe(x.status)}</p></div>`).join("")}</div></div>
    <div class="card"><h2>Governance and coverage</h2><p>Raw dataset rows, credentials and private cards are excluded from this public snapshot.</p><p>Training requests, model artifacts and benchmark outcomes are reported separately.</p><ul>${(data.observability_gaps || []).map(x => `<li>${safe(x)}</li>`).join("")}</ul></div>`;
  }
  if (current === "Docs") {
    try {
      const response = await fetch("data/command-center/documentation-catalog.json", { cache: "no-store" });
      if (!response.ok) throw new Error("Documentation catalog unavailable");
      const data = await response.json();
      const safe = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[char]));
      const categories = ["plan_only", "needs_work", "tested", "needs_testing", "catalogued"];
      const cards = categories.map((key) => {
        const count = data.summary?.counts?.[key] ?? 0;
        const percent = data.summary?.percentages?.[key] ?? 0;
        return `<div class="card"><h3>${safe(key.replaceAll("_", " "))}</h3><strong>${count}</strong><p>${percent}% of Markdown files</p></div>`;
      }).join("");
      const files = (data.files || []).filter((row) => row.status === "needs_work" || row.status === "needs_testing" || row.status === "plan_only").slice(0, 60);
      app.innerHTML = `<div class="card"><h2>Repository documentation lifecycle</h2><p>${safe(data.summary?.markdown_files || 0)} tracked Markdown files catalogued. Every file receives a lifecycle category; unverified claims are never counted as tested.</p><p>Tested status requires a matching document SHA-256, exact test commit SHA, successful CI result, HTTPS run URL, and evidence references.</p></div><div class="grid">${cards}</div><div class="card"><h2>Work queue · first 60 items</h2><p>Plan-only and needs-work documents remain visible; no files are moved or deleted by this catalog.</p><div class="log">${files.map((row) => `<p><strong>${safe(row.status.replaceAll("_", " "))}</strong> · <code>${safe(row.path)}</code><br>${safe(row.reason)}</p>`).join("")}</div></div>`;
    } catch (error) {
      app.innerHTML = `<div class="card"><h2>Documentation lifecycle</h2><p class="warn">${String(error.message || error)}</p><p>Run the canonical Command Center data generator to publish the repository-wide Markdown catalog.</p></div>`;
    }
  }
  if (current === "Bootcamp") {
    try {
      const response = await fetch("data/command-center/bootcamp-readiness.json", { cache: "no-store" });
      if (!response.ok) throw new Error("Bootcamp readiness snapshot unavailable");
      const data = await response.json();
      const s = data.summary || {};
      const p = data.percentages || {};
      const safe = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[char]));
      const metrics = [
        ["120 independent targets", s.independent_training_targets, p.division_catalog_coverage],
        ["65 MasterBots", s.masterbot_targets, null],
        ["55 domain models", s.domain_model_targets, null],
        ["Seven colleges", s.colleges, p.college_blueprint_coverage],
        ["G0-G6 levels", s.levels, p.G0_G6_blueprint_coverage],
        ["Course blueprints", s.course_blueprints, p.course_blueprint_coverage],
        ["Original lesson drafts", s.original_lesson_drafts, null],
        ["Full-weight models trained", s.trained_full_weight_models, p.full_weight_model_training],
        ["Courses published", s.published_courses, p.published_course_approval],
        ["Division map suggestions", s.division_learning_map_suggestions, p.division_map_owner_approval],
        ["Rights-approved assets", s.rights_approved_course_assets, p.curriculum_rights_approval],
        ["Originality review", s.originality_reviewed_course_assets, p.originality_review_completion],
        ["Course test execution", 0, p.course_test_execution]
      ];
      app.innerHTML = `<div class="card"><h2>Buddy Bootcamp · live evidence snapshot</h2><p>Structural coverage is separate from approved course publication, actual model training, and production verification. Drafts never count as mastery or trained weights.</p></div><div class="grid">${metrics.map(([label, value, percent]) => `<div class="card"><h3>${safe(label)}</h3><strong>${safe(value ?? 0)}</strong>${percent === null ? "" : `<p>${safe(percent)}% structural or verified progress</p>`}</div>`).join("")}</div><div class="card"><h2>Image and multimodal training</h2><p>Rights-governed image intake module: ${s.vision_ingestion_module_present ? "present" : "missing"}</p><p>Vision training runtime: ${s.vision_training_module_present ? "present" : "not implemented"}</p><p>Vision evaluator: ${s.vision_evaluator_module_present ? "present" : "not implemented"}</p><p>Verified image-model training: ${safe(p.vision_model_training ?? 0)}%</p></div><div class="card"><h2>Model status counts</h2><pre>${safe(JSON.stringify(s.model_status_counts || {}, null, 2))}</pre><p class="warn">Model specs and checkpoint paths are not proof of actual weight files. No production-ready claim is made by this snapshot.</p></div><div class="card"><h2>Training gate integration</h2><p>${safe(s.five_prerequisite_gate_integration || "Not reported")}</p><p>Division map suggestions are not owner-approved mappings. Rights and originality percentages remain zero until signed review evidence is available.</p></div><div class="card"><h2>Remaining approval gates</h2><ul>${(data.blockers || []).map(x => `<li>${safe(x)}</li>`).join("")}</ul></div>`;
    } catch (error) {
      app.innerHTML = `<div class="card"><h2>Buddy Bootcamp</h2><p class="warn">${String(error.message || error)}</p></div>`;
    }
  }
  if (current === "Arena") {
    let data;
    try {
      const response = await fetch("data/command-center/benchmarks.json", { cache: "no-store" });
      if (!response.ok) throw new Error("Command Center benchmark snapshot unavailable");
      const benchmarkBundle = await response.json();
      data = benchmarkBundle.language_arena;
      if (!data || data.schema !== "dreamco.language_arena_leaderboard.v1") {
        throw new Error("Arena evidence projection is not present in the benchmark bundle");
      }
    } catch {
      app.innerHTML = '<div class="card"><h2>Four-Language Arena</h2><p class="warn">No published evidence snapshot is available. Generate the leaderboard from artifacts/telemetry/buddy_evidence.db after a verified arena run.</p><p>Python, C, Rust and Swift are not ranked until their same-challenge results are recorded.</p></div>';
      return;
    }
    const safe = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[char]));
    if (data.status !== "evidence_available") {
      app.innerHTML = `<div class="card"><h2>Four-Language Arena</h2><p class="warn">${safe(data.message || "Evidence unavailable")}</p></div>`;
      return;
    }
    const groups = (data.challenges || []).map((challenge) => `
      <section class="card">
        <h2>${safe(challenge.challenge_id)}</h2>
        <p>${safe(challenge.environment)} · ${safe(challenge.comparison_scope)}</p>
        <div class="grid">${(challenge.contenders || []).map((item) => `
          <div class="card">
            <strong>${safe(item.language.toUpperCase())}</strong>
            <p class="${item.status === "pass" ? "ok" : "warn"}">${safe(item.status)}</p>
            <p>Score: ${item.score == null ? "Unavailable" : safe(item.score)}</p>
            <p>Challenge Elo: ${item.elo_rating == null ? "Not rated" : safe(item.elo_rating)}</p>
            <p>Execution: ${safe(item.exec_ms)} ms</p>
            <p>Peak RSS: ${item.peak_rss_bytes == null ? "Unavailable" : safe(item.peak_rss_bytes) + " bytes"}</p>
            <p>Artifact: ${safe(item.artifact_bytes)} bytes</p>
            <p>Source: ${safe(item.owner_repo)}</p>
            <p>Commit: <code>${safe(item.source_commit)}</code></p>
          </div>`).join("")}</div>
      </section>`).join("");
    app.innerHTML = `<div class="card"><h2>Four-Language Arena</h2><p>Latest recorded results only. Elo is scoped to the same challenge and environment; it is not a universal language ranking.</p><p>${safe(data.summary?.passing_submissions || 0)} passing submissions across ${safe(data.summary?.challenge_count || 0)} challenge/environment groups.</p></div>${groups}`;
  }
  if (current === "Buddy") {
    app.innerHTML = `<form id="chat"><textarea id="msg" rows="4" placeholder="Ask Buddy to route a task"></textarea><button class="primary">Send</button></form><div class="log" id="log"></div>`;
    document.getElementById("chat").onsubmit = async (e) => {
      e.preventDefault();
      const message = document.getElementById("msg").value;
      const data = await api("/api/buddy/chat", { method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify({ message }) });
      document.getElementById("log").innerHTML = `<p>${data.reply}</p><p>Engine: ${data.engine}</p>`;
    };
  }
  if (current === "Bots") {
    const data = await api("/api/bots?q=");
    app.innerHTML = `<input id="q" placeholder="Search bots" /><div class="grid" id="bots"></div>`;
    const draw = async () => {
      const q = document.getElementById("q").value;
      const found = await api("/api/bots?q=" + encodeURIComponent(q));
      document.getElementById("bots").innerHTML = found.bots.slice(0, 60).map((b) => `<div class="card"><strong>${b.name}</strong><p>${b.category} · ${b.status}</p><button onclick="runBot('${b.slug}')">Heartbeat</button></div>`).join("");
    };
    document.getElementById("q").oninput = draw;
    draw();
  }
  if (current === "Deals") {
    app.innerHTML = `<form id="deal"><input name="name" placeholder="Deal name" /><input name="upside" type="number" placeholder="Upside 0-100" /><input name="risk" type="number" placeholder="Risk 0-100" /><input name="urgency" type="number" placeholder="Urgency 0-100" /><input name="fit" type="number" placeholder="Fit 0-100" /><input name="owner" placeholder="Owner" /><button class="primary">Score</button></form><div class="log" id="dealOut"></div>`;
    document.getElementById("deal").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const body = Object.fromEntries(fd.entries());
      const data = await api("/api/deals/score", { method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify(body) });
      document.getElementById("dealOut").innerHTML = `<p>Score ${data.score}</p><p>${data.next}</p><p>${(data.flags||[]).join(", ")}</p>`;
    };
  }
  if (current === "Capabilities") {
    const data = await api("/api/capabilities");
    app.innerHTML = `<div class="grid">${data.capabilities.map((c) => `<div class="card"><strong>${c.name}</strong><p class="${c.status==="live"?"ok":"warn"}">${c.status}</p></div>`).join("")}</div>`;
  }
  if (current === "Memory") {
    const data = await api("/api/memory");
    app.innerHTML = `<form id="mem"><input id="text" placeholder="Save a note" /><button class="primary">Save</button></form><div class="log">${data.memory.map((m) => `<p>${m.at}: ${m.message} → ${m.routedTo}</p>`).join("") || "<p>No memory yet.</p>"}</div>`;
    document.getElementById("mem").onsubmit = async (e) => { e.preventDefault(); await api("/api/memory", { method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify({ text: document.getElementById("text").value }) }); render(); };
  }
  if (current === "Schedule") {
    const data = await api("/api/schedule");
    app.innerHTML = `<form id="sch"><input id="slug" placeholder="bot slug" /><input id="mins" type="number" value="60" /><button class="primary">Schedule heartbeat</button></form><div class="log">${data.schedules.map((s) => `<p>${s.slug} every ${s.everyMinutes} min</p>`).join("") || "<p>No schedules.</p>"}</div>`;
    document.getElementById("sch").onsubmit = async (e) => { e.preventDefault(); await api("/api/schedule", { method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify({ slug: document.getElementById("slug").value, everyMinutes: document.getElementById("mins").value }) }); render(); };
  }
  if (current === "Vibe") {
    app.innerHTML = `<form id="vibe"><select id="mode"><option>code</option><option>game</option><option>lesson</option><option>simulation</option></select><input id="prompt" placeholder="What should Buddy build?" /><button class="primary">Build</button></form><pre class="log" id="art"></pre>`;
    document.getElementById("vibe").onsubmit = async (e) => { e.preventDefault(); const data = await api("/api/vibe/build", { method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify({ mode: document.getElementById("mode").value, prompt: document.getElementById("prompt").value }) }); document.getElementById("art").textContent = data.artifact; };
  }
  if (current === "Legal") {
    const terms = await api("/api/legal/terms");
    const privacy = await api("/api/legal/privacy");
    app.innerHTML = `<div class="card"><h2>${terms.title}</h2><p>${terms.text}</p></div><div class="card"><h2>${privacy.title}</h2><p>${privacy.text}</p></div><button class="primary" onclick="consent()">Record adult consent for media</button>`;
  }
}

async function runBot(slug) {
  const data = await api(`/api/bots/${slug}/run`, { method: "POST" });
  alert(`${data.slug}: ${data.note} (${data.invocations})`);
}
async function consent() {
  await api("/api/consent", { method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify({ kind: "media", adult: true }) });
  alert("Consent recorded locally.");
}
window.setTab = setTab;
window.runBot = runBot;
window.consent = consent;
render();
