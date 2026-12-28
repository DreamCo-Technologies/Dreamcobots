const tabs = ["Dashboard", "Data", "Docs", "Bootcamp", "Arena", "Buddy", "Bots", "Deals", "Capabilities", "Memory", "Schedule", "Complaints", "Vibe", "Governance", "Legal"];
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
  if (path === "/api/vibe/build") return { status: "API_UNAVAILABLE", detail: "The project build API is unavailable in this static fallback. Connect the Buddy OS build service to create a project." };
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

async function renderGovernance(app) {
  let report;
  try {
    const response = await fetch("/api/governed-receipts", { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    report = await response.json();
  } catch {
    app.innerHTML = `<div class="card"><h2>Governed execution evidence</h2><p class="warn">UNKNOWN — live evidence API unavailable. Cached repository data cannot certify runtime health.</p><p>No green status is available until Buddy OS returns a fresh, signed receipt for the current main commit.</p></div>`;
    return;
  }

  const receipts = Array.isArray(report?.receipts) ? report.receipts.filter((item) => item && typeof item === "object") : [];
  const hasCertifiedReceipt = receipts.some((item) =>
    item?.status === "VERIFIED"
    && item?.signature_valid === true
    && item?.fresh === true
    && item?.current_main_match === true
    && item?.certified_for_current_main === true
  );
  const hasEvidence = Array.isArray(report?.evidence) && report.evidence.length > 0;
  const commitIsPinned = typeof report?.commit_sha === "string" && /^[0-9a-f]{40}$/.test(report.commit_sha);
  const green = report?.status === "HEALTHY"
    && report?.green_badge_allowed === true
    && hasCertifiedReceipt && hasEvidence && commitIsPinned;
  const label = green ? "HEALTHY" : String(report?.status || "UNKNOWN").toUpperCase();
  const safe = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;"
  }[char]));
  const rows = receipts.map((item) => `<div class="card">
    <strong>${safe(item.capability_id || "Unidentified capability")}</strong>
    <p class="${item.certified_for_current_main === true ? "ok" : "warn"}">${safe(item.status || "UNKNOWN")} · signature ${item.signature_valid === true ? "valid" : "unverified"} · ${item.fresh === true ? "fresh" : "stale/unknown"}</p>
    <p>Commit: <code>${safe(item.commit_sha || "unavailable")}</code></p>
    <p>Receipt: <code>${safe(item.receipt_sha256 || "unavailable")}</code></p>
  </div>`).join("");

  app.innerHTML = `<div class="grid">
    <div class="card"><h2>Governed evidence channel</h2><p class="${green ? "ok" : "warn"}">${safe(label)}</p><p>${green ? "A fresh signed receipt is pinned to the configured current main commit. This verifies the evidence channel only, not every capability or deployment." : "Not certified. Missing or stale evidence must never appear green."}</p></div>
    <div class="card"><h2>Current main</h2><p><code>${safe(report.commit_sha || "not configured")}</code></p><p>Evidence TTL: ${safe(report.freshness_ttl_seconds ?? "unknown")} seconds</p></div>
    <div class="card"><h2>Receipt evidence</h2><p>${safe(report.receipt_count ?? receipts.length)} receipts returned</p><p>HMAC key configured: ${report.checks?.receipt_hmac_key_configured === true ? "yes" : "no"}</p><p>Evidence database: ${report.checks?.receipt_table_available === true ? "available" : "unavailable"}</p></div>
  </div>
  <section><h2>Recent execution receipts</h2>${rows || '<div class="card"><p class="warn">No governed execution receipts are available.</p></div>'}</section>`;
}

function renderBootcampReadinessSnapshot(data) {
  if (!data || data.schema !== "dreamco.command_center.bootcamp_readiness.v1") {
    return '<div class="card"><h2>Buddy Bootcamp</h2><p class="warn">No current readiness evidence snapshot available.</p></div>';
  }
  const safe = (value) => String(value ?? "Unavailable").replace(/[&<>"']/g, (char) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
  const s = data.summary || {};
  const e = data.verified_evidence || {};
  const structural = [
    ["Independent target identities", s.independent_training_targets],
    ["MasterBots", s.masterbot_targets], ["Separate Domain Models", s.domain_model_targets],
    ["College blueprints", s.colleges], ["G0–G6 levels", s.levels],
    ["Course blueprints", s.course_blueprints], ["Original lesson drafts", s.original_lesson_drafts],
    ["Candidate ownership assets", s.candidate_ownership_assets],
    ["Owner-reviewed map candidates", s.owner_approved_division_map_candidates],
    ["Suggested division maps", s.division_learning_map_suggestions], ["Unmapped divisions", s.division_learning_map_unmapped]
  ];
  const evidence = [
    ["Verified published courses", e.published_courses],
    ["Verified rights-approved assets", e.rights_approved_assets],
    ["Verified originality-reviewed assets", e.originality_reviewed_assets],
    ["Verified course test execution", e.course_test_execution],
    ["Verified mastery awards", e.mastery_awards],
    ["Verified full-weight models trained", e.trained_full_weight_models],
    ["Verified vision training", e.vision_model_training],
    ["Verified production targets", e.production_verified_targets]
  ];
  const metricCards = (items) => items.map(([label, value]) => `<div class="card"><h3>${safe(label)}</h3><strong>${safe(value)}</strong></div>`).join("");
  return `<div class="card"><h2>Buddy Bootcamp · evidence snapshot</h2><p>Structural catalog coverage and candidate validation are not course execution, trained weights, mastery, or production certification.</p><p>Candidate contract: ${safe(data.validation?.candidate_release_contract)}</p><p>Source digest: <code>${safe(data.source_sha256)}</code></p></div>
    <h2>Catalog and curriculum structure</h2><div class="grid">${metricCards(structural)}</div>
    <h2>Web learning modules</h2><p>Targets only; original public practice is not private holdout or training evidence.</p><div class="grid">${(Array.isArray(data.web_learning_modules) ? data.web_learning_modules : []).map(m => `<div class="card"><h3>${safe(m.id)}: ${safe(m.title)}</h3><p>Target: ${safe(m.threshold_percent)}% ${safe(m.metric)}</p><p>Verified mastery: ${safe(m.verified_mastery)}</p></div>`).join("")}</div>
    <h2>Independently verified progress</h2><p class="warn">${safe(e.availability)}. Unavailable means no trusted public receipt is ingested, not zero.</p><div class="grid">${metricCards(evidence)}</div>
    <div class="card"><h2>Catalog-declared model status (not training proof)</h2><pre>${safe(JSON.stringify(s.catalog_model_status_counts || {}, null, 2))}</pre></div>
    <div class="card"><h2>Module presence, not execution</h2><ul>${Object.entries(data.module_presence || {}).map(([path, present]) => `<li>${safe(path)}: ${present === true ? "present" : "missing"}</li>`).join("")}</ul></div>
    <div class="card"><h2>Remaining approval gates</h2><ul>${(data.blockers || []).map(item => `<li>${safe(item)}</li>`).join("")}</ul><p class="warn">No production-ready claim is made.</p></div>`;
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
  if (current === "Bootcamp") {
    let data;
    for (const path of ["data/command-center/bootcamp-readiness.json", "command-center/data/bootcamp-readiness.json"]) {
      try {
        const response = await fetch(path, { cache: "no-store" });
        if (response.ok) {
          data = await response.json();
          if (data?.schema === "dreamco.command_center.bootcamp_readiness.v1") break;
        }
      } catch { /* try the other supported public path */ }
    }
    app.innerHTML = renderBootcampReadinessSnapshot(data);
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
            <p>Peak RSS: ${item.peak_rss_status === "MEASURED" && item.peak_rss_bytes != null ? safe(item.peak_rss_bytes) + " bytes" : "Unavailable"}</p>
            <p>Artifact: ${safe(item.artifact_bytes)} bytes</p>
            <p>Source: ${safe(item.owner_repo)}</p>
            <p>Commit: <code>${safe(item.source_commit)}</code></p>
          </div>`).join("")}</div>
      </section>`).join("");
    app.innerHTML = `<div class="card"><h2>Four-Language Arena</h2><p>Latest recorded results only. Elo is scoped to the same challenge and environment; it is not a universal language ranking.</p><p>${safe(data.summary?.passing_submissions || 0)} passing submissions across ${safe(data.summary?.challenge_count || 0)} challenge/environment groups.</p></div>${groups}`;
  }
  if (current === "Docs") {
    let data;
    try {
      let response;
      for (const path of ["data/command-center/documentation-status.json", "command-center/data/documentation-status.json"]) {
        response = await fetch(path, { cache: "no-store" });
        if (response.ok) break;
      }
      if (!response || !response.ok) throw new Error("Documentation catalog is not published yet.");
      data = await response.json();
    } catch (error) {
      app.innerHTML = '<div class="card"><h2>Repository documentation</h2><p class="warn">Documentation status snapshot unavailable. Run tools/build_documentation_catalog.py and publish its generated JSON.</p></div>';
      return;
    }
    const safe = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[char]));
    const summary = data.summary || {};
    const counts = summary.status_counts || {};
    const statuses = ["plan", "needs_work", "tested", "needs_testing"];
    app.innerHTML = `
      <div class="grid">
        <div class="card"><h2>Repository files</h2><p class="ok">${safe(summary.repository_file_count ?? 0)}</p></div>
        <div class="card"><h2>Markdown files</h2><p class="ok">${safe(summary.markdown_file_count ?? 0)}</p></div>
        <div class="card"><h2>Catalog coverage</h2><p>${safe(Number(summary.classification_coverage_percent_tenths ?? 0) / 10)}%</p></div>
        <div class="card"><h2>Top-level areas</h2><p>${safe(summary.top_level_areas ?? 0)}</p></div>
      </div>
      <div class="grid">${statuses.map(status => {
        const row = counts[status] || {count: 0, percent: 0};
        return `<div class="card"><h2>${safe(status.replaceAll("_", " "))}</h2><p class="ok">${safe(row.count)}</p><p>${safe(Number(row.percent_tenths ?? 0) / 10)}%</p></div>`;
      }).join("")}</div>
      <div class="card"><h2>Markdown status catalog</h2>
        <p>Path-based plan and needs-work labels are triage hints. "Tested" requires an exact current commit, a GitHub Actions run and tracked tests. Unknown documents default to needs testing.</p>
        <input id="docs-search" placeholder="Search document paths" />
        <select id="docs-filter"><option value="all">All statuses</option>${statuses.map(x => `<option value="${x}">${x.replaceAll("_", " ")}</option>`).join("")}</select>
        <p id="docs-result-count"></p><div id="docs-results"></div>
      </div>`;
    const draw = () => {
      const query = document.getElementById("docs-search").value.toLowerCase();
      const filter = document.getElementById("docs-filter").value;
      const rows = (data.items || []).filter(item =>
        (filter === "all" || item.status === filter) && item.path.toLowerCase().includes(query));
      document.getElementById("docs-result-count").textContent = `${rows.length} matching documents; showing first 100.`;
      document.getElementById("docs-results").innerHTML = rows.slice(0, 100).map(item =>
        `<div class="card"><strong>${safe(item.path)}</strong><p>${safe(item.status)} · ${safe(item.basis)}</p><p>${safe(item.reason)}</p></div>`).join("") || "<p>No documents match this filter.</p>";
    };
    document.getElementById("docs-search").oninput = draw;
    document.getElementById("docs-filter").onchange = draw;
    draw();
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
    app.innerHTML = `<div class="card"><h2>Build a project with Buddy</h2><p>Buddy prepares a starter workspace and ZIP. Running generated code, automated tests, previews and production deployment are separate verified stages.</p>
      <form id="vibe">
        <input id="project-name" maxlength="120" required placeholder="Project name" />
        <select id="domain">
          <option value="software">Software / Micro-SaaS</option>
          <option value="video_game">Video game</option>
          <option value="3d_prototype">3D prototype</option>
          <option value="hardware_invention">Hardware invention</option>
          <option value="robotics">Robotics</option>
        </select>
        <textarea id="prompt" maxlength="8000" required rows="5" placeholder="Describe what Buddy should build, who it helps, and what success looks like."></textarea>
        <button class="primary">Create starter project</button>
      </form>
      <div class="log" id="art" aria-live="polite"></div>
    </div>`;
    document.getElementById("vibe").onsubmit = async (e) => {
      e.preventDefault();
      const result = document.getElementById("art");
      result.textContent = "Preparing your project scaffold…";
      try {
        const data = await api("/api/vibe/build", {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({
            project_name: document.getElementById("project-name").value,
            domain: document.getElementById("domain").value,
            vibe_prompt: document.getElementById("prompt").value,
            constraints: []
          })
        });
        result.replaceChildren();
        const message = document.createElement("p");
        message.textContent = data.download_url
          ? `Starter scaffold created: ${data.files_created?.length ?? 0} files. Verification: ${data.verification_status || "not externally verified"}.`
          : data.detail || "The build service did not return a project artifact.";
        result.append(message);
        if (data.download_url) {
          const link = document.createElement("a");
          link.href = data.download_url;
          link.textContent = "Download project ZIP";
          link.rel = "noopener";
          result.append(link);
        }
        const note = document.createElement("p");
        note.textContent = "Scaffolding is not a passing test, running preview or production deployment. Those stages need separate evidence.";
        result.append(note);
      } catch (error) {
        result.textContent = `Project build failed: ${error.message || "unknown error"}`;
      }
    };
  }
  if (current === "Complaints") {
    app.innerHTML = '<div class="grid">' +
      '<div class="card"><h2>Report a Buddy problem</h2><p>Submit a complaint privately to your signed-in Buddy account. Common secrets and contact identifiers are redacted before storage.</p>' +
      '<form id="buddy-complaint-form">' +
      '<input id="complaint-title" maxlength="160" required minlength="5" placeholder="Short title" />' +
      '<textarea id="complaint-details" maxlength="4000" required minlength="10" rows="4" placeholder="What happened? Do not include passwords, API keys, payment details, or private customer data."></textarea>' +
      '<select id="complaint-area"><option value="buddy">Buddy</option><option value="bot_fleet">Bot fleet</option><option value="website">Website</option><option value="api">API / connector</option><option value="data">Data / model</option><option value="other">Other</option></select>' +
      '<select id="complaint-severity"><option value="normal">Normal</option><option value="low">Low</option><option value="high">High</option><option value="critical">Critical</option></select>' +
      '<textarea id="complaint-expected" maxlength="1500" rows="2" placeholder="What should have happened? (optional)"></textarea>' +
      '<textarea id="complaint-actual" maxlength="1500" rows="2" placeholder="What happened instead? (optional)"></textarea>' +
      '<textarea id="complaint-reproduction" maxlength="2000" rows="2" placeholder="Steps to reproduce (optional)"></textarea>' +
      '<label><input id="complaint-diagnostics-consent" type="checkbox" /> I agree Buddy may ask me for additional diagnostic details. This does not authorize access to my device or private files.</label>' +
      '<button class="primary" type="submit">Submit complaint</button></form><p id="complaint-submit-status" aria-live="polite"></p></div>' +
      '<div class="card"><h2>My complaint history</h2><p>Only complaints belonging to your authenticated account are shown here.</p><div id="buddy-complaint-list">Loading complaint history…</div></div>' +
      '<div class="card"><h2>Repository bug intake</h2><p>Open GitHub issues are inventoried by Buddy on issue changes and every four hours. This register is separate from private account complaints.</p>' +
      '<p><a href="https://github.com/DreamCo-Technologies/Dreamcobots/actions/workflows/buddy-complaint-intake.yml" target="_blank" rel="noopener">Open Buddy Complaint Intake runs</a></p>' +
      '<p><a href="https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/docs/BUDDY_COMPLAINT_SELF_HEALING.md" target="_blank" rel="noopener">Read the complaint-to-repair lifecycle</a></p></div></div>';
    const complaintStatus = document.getElementById("complaint-submit-status");
    const complaintList = document.getElementById("buddy-complaint-list");
    const escapeComplaint = (value) => String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&":"&amp;", "<":"&lt;", ">":"&gt;", "\"":"&quot;", "'":"&#39;" }[ch]));
    const loadComplaints = async () => {
      try {
        const response = await fetch("/api/buddy/complaints", { credentials: "same-origin", cache: "no-store" });
        if (response.status === 401) { complaintList.textContent = "Sign in to view your private complaint history."; return; }
        if (!response.ok) throw new Error("Complaint service unavailable.");
        const data = await response.json();
        const rows = Array.isArray(data.complaints) ? data.complaints : [];
        complaintList.innerHTML = rows.length ? rows.map((item) => '<div class="card"><strong>' + escapeComplaint(item.title) + '</strong><p>' + escapeComplaint(item.lifecycle) + " · " + escapeComplaint(item.severity) + '</p><p>Repair: ' + escapeComplaint(item.repairStatus) + " · Verification: " + escapeComplaint(item.verificationStatus) + '</p><p>' + escapeComplaint(item.details) + '</p></div>').join("") : "<p>No complaints submitted yet.</p>";
      } catch { complaintList.textContent = "Private complaint history is not connected on this host. Use the authenticated Buddy application backend."; }
    };
    document.getElementById("buddy-complaint-form").onsubmit = async (event) => {
      event.preventDefault();
      const form = event.currentTarget;
      const button = form.querySelector("button[type=submit]");
      button.disabled = true;
      complaintStatus.textContent = "Submitting securely…";
      try {
        const response = await fetch("/api/buddy/complaints", {
          method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            title: document.getElementById("complaint-title").value,
            details: document.getElementById("complaint-details").value,
            area: document.getElementById("complaint-area").value,
            severity: document.getElementById("complaint-severity").value,
            expectedBehavior: document.getElementById("complaint-expected").value,
            actualBehavior: document.getElementById("complaint-actual").value,
            reproductionSteps: document.getElementById("complaint-reproduction").value,
            consentToDiagnostics: document.getElementById("complaint-diagnostics-consent").checked
          })
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.error || "Complaint was not confirmed saved.");
        complaintStatus.textContent = "Complaint saved to your private Buddy account. Case: " + data.complaint.caseId;
        form.reset();
        await loadComplaints();
      } catch (error) { complaintStatus.textContent = error.message || "Complaint was not confirmed saved."; }
      finally { button.disabled = false; }
    };
    loadComplaints();
  }

  if (current === "Governance") {
    await renderGovernance(app);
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
