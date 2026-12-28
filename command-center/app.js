const tabs = ["Dashboard", "Data", "Docs", "Buddy", "Bots", "Deals", "Opportunities", "Capabilities", "Memory", "Schedule", "Vibe", "Governance", "Legal"];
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

async function render() {
  document.getElementById("tabs").innerHTML = tabs.map((t) => `<button class="tab ${t===current?"active":""}" onclick="setTab('${t}')">${t}</button>`).join("");
  const app = document.getElementById("app");
  if (current === "Dashboard") {
    const health = await api("/api/health");
    const exportData = await api("/api/export/investor");
    app.innerHTML = `<div class="grid">
      <div class="card"><h2>Health</h2><p class="ok">${health.status}</p><p>${health.bots} bots cataloged</p></div>
      <div class="card"><h2>Live Buddy</h2><p><a href="https://dreamco-technologies.github.io/Dreamcobots/" target="_blank">Official Pages</a></p><p><a href="buddy.html">Buddy home</a></p><p><a href="https://github.com/DreamCo-Technologies/DreamCo-Command-Center"" >Command Center repo</a></p></div>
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

  if (current === "Opportunities") {
    app.innerHTML = '<div class="card"><h2>Opportunity Watchtower</h2><p>Read-only snapshot only. No live provider connection, purchases, wagers, job applications, payments, or redemptions are enabled.</p><p class="warn">Snapshot data may be absent or stale. Verify source, timestamp, price, terms and jurisdiction independently.</p></div>';
    try {
      const response = await fetch("command-center/data/opportunities.json", { cache: "no-store" });
      if (!response.ok) throw new Error("No generated snapshot is available.");
      const feed = await response.json();
      if (feed.schema !== "dreamco.opportunity_feed.v1" || feed.mode !== "read_only_snapshot") {
        throw new Error("Snapshot schema or mode is not recognized.");
      }
      const addText = (parent, tag, value, className) => {
        const node = document.createElement(tag);
        node.textContent = String(value ?? "—");
        if (className) node.className = className;
        parent.appendChild(node);
        return node;
      };
      const section = (heading, rows, kind) => {
        const wrapper = document.createElement("section");
        wrapper.className = "card";
        addText(wrapper, "h2", heading);
        if (!rows.length) addText(wrapper, "p", "No recorded opportunities in this snapshot.");
        rows.forEach((row) => {
          const item = row.opportunity || {};
          const card = document.createElement("article");
          card.className = "card";
          if (kind === "shopping") {
            addText(card, "h3", item.item_name || "Unnamed item");
            addText(card, "p", [item.retailer, item.sale_price, item.currency].filter(Boolean).join(" · "));
            addText(card, "p", item.verified_deal ? ("Historical discount: " + item.discount_pct + "%") : ("Verification: " + (item.verification_status || "unverified")));
            addText(card, "p", "Unit price: " + (item.unit_price ?? "—") + " per " + (item.base_unit || "unit") + " · History observations: " + (item.history_observations ?? 0));
            if (typeof item.source_url === "string" && item.source_url.startsWith("https://")) {
              const link = document.createElement("a");
              link.href = item.source_url; link.rel = "noopener noreferrer"; link.target = "_blank";
              link.textContent = "Open source listing"; card.appendChild(link);
            }
          } else if (kind === "civic") {
            addText(card, "h3", item.title || item.program_name || item.opportunity_name || "Public opportunity");
            addText(card, "p", item.description || item.purpose || item.status || "Review the official source for current details.");
            addText(card, "p", "Eligibility: " + (item.eligibility_status || "not determined") + " · Deadline: " + (item.deadline || "verify with agency"));
            if (typeof item.source_url === "string" && item.source_url.startsWith("https://")) {
              const link = document.createElement("a");
              link.href = item.source_url; link.rel = "noopener noreferrer"; link.target = "_blank";
              link.textContent = "Open official source"; card.appendChild(link);
            }
          } else if (kind === "hustles") {
            addText(card, "h3", item.title || "Side-hustle opportunity");
            addText(card, "p", "Risk level: " + (item.risk_level || "unverified") + " · Estimated net earnings: " + (item.estimated_net_earnings ?? "not enough data") + " · Net hourly: " + (item.estimated_net_hourly ?? "not enough data"));
            addText(card, "p", "Risk flags: " + ((item.risk_flags || []).join(", ") || "No flags recorded; this does not prove legitimacy"));
            addText(card, "p", "Human verification required · No job applications or payments");
          } else if (kind === "free_resources") {
            addText(card, "h3", item.title || "Free resource");
            addText(card, "p", "Genuinely free based on supplied inputs: " + (item.genuinely_free_based_on_inputs === true ? "yes" : "no / unverified") + " · Known costs: " + (item.total_known_cost ?? "unknown"));
            addText(card, "p", "Cost and eligibility flags: " + ((item.hidden_cost_flags || []).join(", ") || "None recorded; verify source terms"));
            addText(card, "p", "Eligibility verified: " + (item.eligibility_known === true ? "yes" : "no") + " · Expiration known: " + (item.expiration_known === true ? "yes" : "no"));
            addText(card, "p", "Human review required · No automatic redemption");
          } else if (item.opportunity_type === "arbitrage") {
            addText(card, "h3", "Theoretical arbitrage · " + (item.market_key || "market unavailable"));
            addText(card, "p", "Outcomes: " + (item.outcome_keys || []).join(", ") + " · Books: " + (item.sportsbooks || []).join(", "));
            addText(card, "p", "Theoretical edge after " + (item.commission_pct ?? 0) + "% commission: " + (item.theoretical_edge_pct ?? "—") + "%");
            addText(card, "p", "Illustrative stake allocation fractions: " + (item.stake_allocation_fractions || []).join(", "));
            addText(card, "p", "Human review required · Execution disabled · Market movement, void rules and settlement differences can eliminate the theoretical edge.");
          } else {
            addText(card, "h3", [item.sport_or_market, item.event_id].filter(Boolean).join(" · ") || "Sports odds analysis");
            addText(card, "p", [item.selection, item.sportsbook, item.offered_american_odds].filter(Boolean).join(" · "));
            addText(card, "p", "Estimated EV: " + (item.expected_value_pct ?? "—") + "% · Estimated devigged market probability: " + (item.sharp_fair_probability ?? "—"));
            addText(card, "p", "Analytical ceiling only: $" + (item.analytical_stake_ceiling_usd ?? "—") + " · Remaining daily loss headroom: $" + (item.daily_loss_headroom_usd ?? "—") + " · Human review required · No wager placement");
            addText(card, "p", "Sharp source: " + (item.sharp_source_id || "unknown") + " · Observed: " + (item.sharp_source_observed_at || "unknown") + " · Offered source: " + (item.offered_odds_source_id || "unknown") + " · Observed: " + (item.offered_odds_observed_at || "unknown"));
          }
          addText(card, "small", "Receipt " + (row.receipt_id || "unknown") + " · " + (row.created_at || "timestamp unavailable"));
          wrapper.appendChild(card);
        });
        app.appendChild(wrapper);
      };
      addText(app, "p", "Generated: " + (feed.generated_at || "unknown") + " · Provider connections verified: " + (feed.live_provider_connections_verified === true ? "yes" : "no"));
      section("Shopping deals", Array.isArray(feed.shopping) ? feed.shopping : [], "shopping");
      section("Sports odds analysis", Array.isArray(feed.sports_ev) ? feed.sports_ev : [], "sports");
      section("Side hustles · risk-reviewed", Array.isArray(feed.hustles) ? feed.hustles : [], "hustles");
      section("Free resources · hidden-cost checks", Array.isArray(feed.free_resources) ? feed.free_resources : [], "free_resources");
      section("Public benefits and community referrals", [...(feed.public_benefits || []), ...(feed.community_support || [])], "civic");
      section("Workforce and training support", Array.isArray(feed.workforce) ? feed.workforce : [], "civic");
      section("Government contracts", Array.isArray(feed.government_contracts) ? feed.government_contracts : [], "civic");
      section("Grants, loans and other funding", Array.isArray(feed.grants_and_funding) ? feed.grants_and_funding : [], "civic");
      section("Credit improvement resources", Array.isArray(feed.credit) ? feed.credit : [], "civic");
      section("Inventor and innovation resources", Array.isArray(feed.inventor_support) ? feed.inventor_support : [], "civic");
      (Array.isArray(feed.civic_guides) ? feed.civic_guides : []).forEach((guide) => {
        const card = document.createElement("section");
        card.className = "card";
        addText(card, "h2", guide.title || "Civic action guide");
        addText(card, "p", guide.audience || "Review eligibility with the responsible agency");
        (guide.steps || []).forEach((step) => {
          addText(card, "h3", step.title);
          addText(card, "p", step.description);
          if (typeof step.official_url === "string" && step.official_url.startsWith("https://")) {
            const link = document.createElement("a");
            link.href = step.official_url; link.rel = "noopener noreferrer"; link.target = "_blank";
            link.textContent = "Open official resource"; card.appendChild(link);
          }
        });
        (guide.cautions || []).forEach((caution) => addText(card, "p", caution, "warn"));
        addText(card, "p", "Eligibility not determined · Application not submitted");
        app.appendChild(card);
      });

    } catch (error) {
      const notice = document.createElement("p");
      notice.className = "warn";
      notice.textContent = "No read-only opportunity snapshot is available. Export one from the local Watchtower ledger to command-center/data/opportunities.json. " + error.message;
      app.appendChild(notice);
    }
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
