(() => {
  const $ = (id) => document.getElementById(id);
  const task = $('cc-task');
  const log = $('cc-log');
  const status = $('cc-status');
  const caps = $('cc-capabilities');
  const contract = $('cc-contract');
  const historyKey = 'dreamco.buddy.command-center.history.v1';
  let catalog = [
    ['Task Understanding','Turns natural language into a definition of done.'],
    ['Software Engineering','Design, code, tests, debugging and refactoring.'],
    ['Research','Find, compare and ground information with provenance.'],
    ['Data Analysis','Transform, analyze, visualize and validate data.'],
    ['Automation','Convert repeatable work into bounded workflows.'],
    ['Benchmarking','Measure quality against explicit baselines and criteria.'],
    ['Sandboxing','Isolate experiments from stable state.'],
    ['Recovery','Checkpoint failures and choose a new strategy.'],
    ['Open Model Engineering','Evaluate and improve locally available open models.'],
    ['Professional Training','Map tasks to skills, subjects and evidence.']
  ];

  async function loadCommandCenterData() {
    const dataStatus = $('cc-data-status');
    const metrics = $('cc-metrics');
    try {
      const [indexResponse, capabilityResponse] = await Promise.all([
        fetch('data/command-center/index.json', { cache: 'no-store' }),
        fetch('data/command-center/capabilities.json', { cache: 'no-store' })
      ]);
      if (!indexResponse.ok || !capabilityResponse.ok) throw new Error(`HTTP ${indexResponse.status}/${capabilityResponse.status}`);
      const index = await indexResponse.json();
      const capabilityData = await capabilityResponse.json();
      const summary = index.summary;
      metrics.innerHTML = [
        ['Bots', summary.bots], ['Divisions', summary.divisions], ['Capabilities', summary.capabilities],
        ['Benchmarks', summary.benchmark_programs], ['Workflows', summary.workflows]
      ].map(([label, value]) => `<article class="cc-metric"><strong>${Number(value).toLocaleString()}</strong><span>${label}</span></article>`).join('');
      const generatedCapabilities = capabilityData.items.slice(0, 40).map(item => [item.name, `${item.bot_ids.length.toLocaleString()} registered bot route${item.bot_ids.length === 1 ? '' : 's'} · ${item.status.replaceAll('_', ' ')}`]);
      if (generatedCapabilities.length) catalog = generatedCapabilities;
      const buyerStatus = $("re-buyer-status");
  const buyerList = $("re-buyer-list");
  const matchStatus = $("re-match-status");
  const matchResults = $("re-match-results");

  function commaList(value) {
    return value.split(",").map((item) => item.trim()).filter(Boolean);
  }

  function localDateToIso(id) {
    const value = $(id).value;
    if (!value) throw new Error("Both proof review and expiry dates are required.");
    const date = new Date(value);
    if (!Number.isFinite(date.getTime())) throw new Error("Enter valid proof timestamps.");
    return date.toISOString();
  }

  async function buyerApi(path, options = {}) {
    const response = await fetch(path, {
      cache: "no-store",
      credentials: "same-origin",
      ...options,
      headers: { ...(options.headers || {}), ...(options.body ? { "Content-Type": "application/json" } : {}) },
    });
    const result = await response.json().catch(() => ({}));
    if (response.status === 401) throw new Error("Sign in with your verified account to use private buyer records.");
    if (!response.ok) throw new Error(result.error || result.message || ("HTTP " + response.status));
    return result;
  }

  async function loadBuyerBuyboxes() {
    buyerStatus.textContent = "Loading your private buyer buy boxes…";
    buyerStatus.className = "cc-status";
    try {
      const result = await buyerApi("/api/buddy/real-estate/buyers");
      const rows = Array.isArray(result.buyers) ? result.buyers : [];
      buyerList.textContent = rows.length
        ? rows.map((row) => [
            "Buyer ID: " + row.buyerId,
            "Markets: " + (row.states || []).join(", "),
            "ZIP prefixes: " + ((row.zipPrefixes || []).join(", ") || "Any"),
            "Property types: " + (row.propertyTypes || []).join(", "),
            "Purchase range: $" + Number(row.minPurchasePrice).toLocaleString() + "–$" + Number(row.maxPurchasePrice).toLocaleString(),
            "Max repairs: $" + Number(row.maxRepairBudget).toLocaleString(),
            "Max combined LTV: " + Number(row.maxLtvRatio).toFixed(2),
            "Cash proof operator-reviewed: " + Boolean(row.cashProofReviewed),
            "Terms reviewed: " + Boolean(row.termsReviewed),
            "Deal-summary consent: " + Boolean(row.consentToDealSummaries),
            "Active: " + Boolean(row.active),
            "Proof expires: " + new Date(row.proofExpiresAt).toLocaleString(),
          ].join("\n")).join("\n\n") : "No buy boxes saved yet.";
      buyerStatus.textContent = "Loaded " + rows.length + " owner-scoped buy box record(s). Contact details are not stored or returned.";
      buyerStatus.className = "cc-status good";
    } catch (error) {
      buyerStatus.textContent = error.message;
      buyerStatus.className = "cc-status warn";
      buyerList.textContent = "Private buyer records are unavailable.";
    }
  }

  $('re-buyer-save').addEventListener("click", async () => {
    buyerStatus.textContent = "Validating and saving your buy box…";
    buyerStatus.className = "cc-status";
    try {
      const payload = {
        buyerId: $("re-buyer-id").value.trim(),
        states: commaList($("re-buyer-states").value),
        zipPrefixes: commaList($("re-buyer-zips").value),
        propertyTypes: commaList($("re-buyer-types").value),
        minPurchasePrice: Number($("re-buyer-min").value),
        maxPurchasePrice: Number($("re-buyer-max").value),
        maxRepairBudget: Number($("re-buyer-repairs").value),
        maxLtvRatio: Number($("re-buyer-ltv").value),
        proofReference: $("re-buyer-proof").value.trim(),
        proofVerifiedAt: localDateToIso("re-buyer-verified"),
        proofExpiresAt: localDateToIso("re-buyer-expires"),
        cashProofReviewed: $("re-buyer-cash-reviewed").checked,
        termsReviewed: $("re-buyer-terms").checked,
        consentToDealSummaries: $("re-buyer-consent").checked,
        active: $("re-buyer-active").checked,
      };
      const result = await buyerApi("/api/buddy/real-estate/buyers", {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      buyerStatus.textContent = "Saved buy box for " + result.buyer.buyerId + ". Human approval remains required; no buyer was contacted.";
      buyerStatus.className = "cc-status good";
      await loadBuyerBuyboxes();
    } catch (error) {
      buyerStatus.textContent = "Buy box not saved: " + error.message;
      buyerStatus.className = "cc-status warn";
    }
  });

  $('re-buyer-load').addEventListener("click", loadBuyerBuyboxes);

  $('re-buyer-match').addEventListener("click", async () => {
    matchStatus.textContent = "Matching against your active, consented buy boxes…";
    matchStatus.className = "cc-status";
    matchResults.textContent = "Working…";
    try {
      const payload = {
        state: $("re-match-state").value.trim().toUpperCase(),
        zipCode: $("re-match-zip").value.trim(),
        propertyType: $("re-match-type").value,
        purchasePrice: Number($("re-match-price").value),
        repairEstimate: Number($("re-match-repairs").value),
        afterRepairValue: Number($("re-match-arv").value),
      };
      const result = await buyerApi("/api/buddy/real-estate/buyers/match", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      matchResults.textContent = JSON.stringify(result, null, 2);
      matchStatus.textContent = result.matchCount + " matching buyer(s); " + result.heldUnverifiedOrExpiredCount + " buyer record(s) held for proof, terms, or consent.";
      matchStatus.className = "cc-status good";
    } catch (error) {
      matchResults.textContent = "No match result returned.";
      matchStatus.textContent = "Matching unavailable: " + error.message;
      matchStatus.className = "cc-status warn";
    }
  });

  renderCaps();
      dataStatus.textContent = `Loaded ${index.artifacts.length} hashed artifacts. Production readiness remains evidence-gated.`;
      dataStatus.className = 'cc-status good';
    } catch (error) {
      dataStatus.textContent = `Generated command-center data is unavailable: ${error.message}`;
      dataStatus.className = 'cc-status warn';
    }
  }

  const catalogSources = {
    bots: { path: "bots.json" },
    divisions: { path: "divisions.json" },
    capabilities: { path: "capabilities.json" },
    benchmarks: { path: "benchmarks.json" },
    workflows: { path: "workflows.json" },
    repositories: { path: "repository-browser.json" },
    "legacy-bots": { path: "legacy-bots.json" },
    "project-coverage": { path: "project-coverage.json" },
    "system-health": { path: "system-health.json" },
    "release-readiness": { path: "release-readiness.json" },
    "data-observability": { path: "data-observability.json" },
    "repository-inventory": { path: "repository-inventory.json" },
    github_status: { livePath: "/api/github/status", snapshotName: "github-status" },
    github_pulls: { livePath: "/api/github/pulls", snapshotName: "github-pulls" },
    github_workflows: { livePath: "/api/github/workflows", snapshotName: "github-workflows" },
    github_dashboard_run: { livePath: "/api/github/last-dashboard-run", snapshotName: "github-dashboard-run" },
    model_progress: { livePath: "/api/buddy/models/progress", snapshotName: "model-progress", recordType: "model_snapshot" },
    model_encyclopedia: { livePath: "/api/buddy/models/encyclopedia", snapshotName: "model-encyclopedia", recordType: "model_snapshot" },
    model_connections: { livePath: "/api/buddy/models/connections", snapshotName: "model-connections", recordType: "model_snapshot" },
    model_benchmark_audit: { livePath: "/api/buddy/model-benchmarks/catalog-audit", snapshotName: "model-benchmark-audit", recordType: "model_snapshot" },
    all_private_records: { privateRecords: true },
    masterbots: { privateType: "masterbots" },
    masterbot_missions: { privateType: "masterbot_missions" },
    domain_crosswalk: { privateType: "domain_crosswalk" },
    task_plan: { privateType: "task_plan" },
    benchmark_contract: { privateType: "benchmark_contract" },
    activity_event: { privateType: "activity_event" },
    catalog_sync: { privateType: "catalog_sync" },
    github_snapshot: { privateType: "github_snapshot" },
    model_snapshot: { privateType: "model_snapshot" },
    buddy_memory: { privateType: "buddy_memory" },
  };
  let catalogRows = [];
  let catalogNextCursor = null;
  let catalogPrivateType = null;
  let catalogPrivateRecords = false;
  let catalogPrivateQuery = "";
  let currentLiveSnapshot = null;

  function flattenCatalogDocument(documentData) {
    const rows = [];
    for (const [section, value] of Object.entries(documentData || {})) {
      if (section === "schema" || section === "source_sha256") continue;
      if (Array.isArray(value)) {
        value.forEach((item, index) => {
          const key = item && typeof item === "object"
            ? item.id ?? item.slug ?? item.path ?? item.name ?? item.key ?? index
            : index;
          rows.push({ section, key: String(key), value: item });
        });
      } else if (value && typeof value === "object") {
        for (const [key, item] of Object.entries(value)) rows.push({ section, key, value: item });
      } else {
        rows.push({ section, key: section, value });
      }
    }
    return rows;
  }

  function renderCatalogRows() {
    const target = $("cc-catalog-results");
    const statusLine = $("cc-catalog-status");
    const query = $("cc-catalog-query").value.trim().toLowerCase();
    const matches = catalogRows.filter(row => JSON.stringify(row).toLowerCase().includes(query));
    target.replaceChildren();
    if (!matches.length) {
      target.textContent = "No matching entries in this catalog.";
    } else {
      matches.slice(0, 100).forEach(row => {
        const details = document.createElement("details");
        const heading = document.createElement("summary");
        const statusText = row.status || (row.value && typeof row.value === "object" ? row.value.status : "");
        heading.textContent = `${row.section} · ${row.key}${statusText ? ` · ${statusText}` : ""}`;
        const body = document.createElement("pre");
        body.textContent = JSON.stringify(row.value, null, 2);
        details.append(heading, body);
        target.append(details);
      });
    }
    const provenance = catalogPrivateRecords ? "your private PostgreSQL records" : currentLiveSnapshot ? "a live GitHub API response" : "a generated repository snapshot";
    statusLine.textContent = `${catalogRows.length.toLocaleString()} entries loaded from ${provenance}; ${matches.length.toLocaleString()} match(es).${catalogNextCursor !== null ? " More private records are available." : ""}${matches.length > 100 ? " Showing the first 100 matches; filter to narrow results." : ""}`;
    $("cc-catalog-more").hidden = catalogNextCursor === null;
    statusLine.className = "cc-status good";
  }

  async function loadSelectedCatalog() {
    const selector = $("cc-catalog-type");
    const statusLine = $("cc-catalog-status");
    const source = catalogSources[selector.value];
    if (!source) return;
    statusLine.textContent = "Loading selected data catalog…";
    statusLine.className = "cc-status";
    $("cc-catalog-results").textContent = "Loading…";
    try {
      catalogNextCursor = null;
      catalogPrivateType = source.privateType || null;
      catalogPrivateRecords = source.privateRecords === true || Boolean(source.privateType);
      catalogPrivateQuery = $("cc-catalog-query").value.trim();
      currentLiveSnapshot = null;
      $("cc-catalog-save").hidden = true;
      if (catalogPrivateRecords) {
        const params = new URLSearchParams({ limit: "100" });
        if (catalogPrivateType) params.set("type", catalogPrivateType);
        if (catalogPrivateQuery) params.set("q", catalogPrivateQuery);
        const response = await fetch(`/api/command-center/records?${params.toString()}`, { cache: "no-store", credentials: "same-origin" });
        if (response.status === 401) throw new Error("Sign in and synchronize the repository catalog to view private records.");
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const result = await response.json();
        catalogNextCursor = result.nextCursor ?? null;
        catalogRows = (result.records || []).map(record => ({
          section: record.recordType,
          key: record.recordKey,
          status: record.status,
          source: record.source,
          updatedAt: record.updatedAt,
          value: record.payload,
        }));
      } else if (source.livePath) {
        const response = await fetch(source.livePath, { cache: "no-store", credentials: "same-origin" });
        if (response.status === 401) throw new Error("Sign in to view live model data. Open sign-in.html and retry.");
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const liveData = await response.json();
        currentLiveSnapshot = {
          source: source.snapshotName,
          recordType: source.recordType || "github_snapshot",
          endpoint: source.livePath,
          capturedAt: new Date().toISOString(),
          data: liveData,
        };
        catalogRows = flattenCatalogDocument(liveData);
        $("cc-catalog-save").hidden = false;
      } else {
        const response = await fetch(`data/command-center/${source.path}`, { cache: "no-store" });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        catalogRows = flattenCatalogDocument(await response.json());
      }
      renderCatalogRows();
    } catch (error) {
      catalogRows = [];
      $("cc-catalog-results").textContent = error.message;
      statusLine.textContent = `Catalog unavailable: ${error.message}`;
      statusLine.className = "cc-status warn";
    }
  }

  let eventSequence = 0;

  function renderSavedRecords(records) {
    const target = $("cc-search-results");
    target.replaceChildren();
    if (!records.length) {
      target.textContent = "No matching saved records.";
      return;
    }
    records.forEach(record => {
      const row = document.createElement("div");
      const heading = document.createElement("strong");
      heading.textContent = `${record.recordType} · ${record.status}`;
      const detail = document.createElement("span");
      detail.textContent = `${record.recordKey} · ${record.source} · ${new Date(record.updatedAt).toLocaleString()}`;
      const payload = document.createElement("pre");
      payload.textContent = JSON.stringify(record.payload, null, 2);
      row.append(heading, detail, payload);
      target.append(row);
    });
  }

  async function loadPersistentRecords() {
    const indicator = $("cc-persistence-status");
    try {
      const response = await fetch("/api/command-center/records?limit=20", { cache: "no-store", credentials: "same-origin" });
      if (response.status === 401) {
        indicator.textContent = "Private storage requires sign-in. Static repository data is still available.";
        indicator.className = "cc-status warn";
        return;
      }
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const result = await response.json();
      renderSavedRecords(Array.isArray(result.records) ? result.records : []);
      indicator.textContent = "Connected to authenticated, owner-scoped persistent storage.";
      indicator.className = "cc-status good";
    } catch (error) {
      indicator.textContent = `Persistent storage unavailable: ${error.message}. New records are not confirmed saved.`;
      indicator.className = "cc-status warn";
    }
  }

  async function saveRecord(recordType, recordKey, statusValue, payload) {
    const indicator = $("cc-persistence-status");
    try {
      const response = await fetch("/api/command-center/records", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ recordType, recordKey, source: "buddy-command-center", status: statusValue, payload }),
      });
      if (!response.ok) {
        const detail = await response.json().catch(() => ({}));
        throw new Error(detail.error || `HTTP ${response.status}`);
      }
      const result = await response.json();
      if (result.persisted !== true) throw new Error("The server did not confirm persistence.");
      indicator.textContent = "Record saved to your private Command Center workspace.";
      indicator.className = "cc-status good";
      return true;
    } catch (error) {
      indicator.textContent = `Record not confirmed saved: ${error.message}`;
      indicator.className = "cc-status warn";
      return false;
    }
  }

  function readLocalHistory() {
    try {
      const history = JSON.parse(localStorage.getItem(historyKey) || "[]");
      return Array.isArray(history) ? history : [];
    } catch {
      return [];
    }
  }

  function persistLocalHistory(history) {
    try {
      localStorage.setItem(historyKey, JSON.stringify(history.slice(-200)));
    } catch {
      // Browser storage is only a convenience cache; PostgreSQL remains authoritative.
    }
  }

  function write(line) {
    const stamp = new Date().toLocaleTimeString();
    log.textContent += `[${stamp}] ${line}\n`;
    log.scrollTop = log.scrollHeight;
    const history = readLocalHistory();
    history.push({ stamp, line });
    persistLocalHistory(history);
    void saveRecord("activity_event", `event-${Date.now()}-${++eventSequence}`, "planned", { message: line, occurredAt: new Date().toISOString() });
  }

  function renderCaps(selected = []) {
    caps.replaceChildren();
    catalog.forEach(([name, desc]) => {
      const card = document.createElement('button'); card.type = 'button'; card.className = 'cc-card';
      const title = document.createElement('strong'); title.textContent = `${selected.includes(name) ? '✓ ' : ''}${name}`;
      const detail = document.createElement('span'); detail.textContent = desc;
      card.append(title, detail); card.addEventListener('click', () => {
        task.value = `Help me understand ${name} and build one small working example. Explain the files, prepare a change, and list how to test it.`;
        task.focus(); status.textContent = 'Capability selected. Review the task, then choose Plan Task.';
      }); caps.append(card);
    });
  }

  function infer(text) {
    const s = text.toLowerCase();
    const selected = new Set(['Task Understanding']);
    if (/code|app|software|website|api|program|debug|script/.test(s)) selected.add('Software Engineering');
    if (/research|look up|study|learn|source|compare/.test(s)) selected.add('Research');
    if (/data|csv|excel|sql|chart|analy/.test(s)) selected.add('Data Analysis');
    if (/automat|repeat|workflow|schedule|monitor/.test(s)) selected.add('Automation');
    if (/benchmark|measure|score|compare/.test(s)) selected.add('Benchmarking');
    selected.add('Sandboxing');
    selected.add('Recovery');
    return [...selected];
  }

  $('cc-catalog-load').addEventListener("click", () => { void loadSelectedCatalog(); });
  $('cc-catalog-save').addEventListener("click", async () => {
    if (!currentLiveSnapshot) return;
    const statusLine = $("cc-catalog-status");
    const bytes = new TextEncoder().encode(JSON.stringify(currentLiveSnapshot)).length;
    if (bytes > 64 * 1024) {
      statusLine.textContent = "Snapshot exceeds the 64 KiB record limit; it was not saved.";
      statusLine.className = "cc-status warn";
      return;
    }
    const saved = await saveRecord(
      currentLiveSnapshot.recordType,
      `${currentLiveSnapshot.source}-${Date.now()}`,
      "catalogued",
      currentLiveSnapshot,
    );
    statusLine.textContent = saved ? "Live source snapshot saved to your private PostgreSQL workspace." : "Snapshot was not confirmed saved; sign in and try again.";
    statusLine.className = saved ? "cc-status good" : "cc-status warn";
  });

  $("cc-catalog-type").addEventListener("change", () => { void loadSelectedCatalog(); });
  $('cc-catalog-more').addEventListener("click", async () => {
    if (catalogNextCursor === null || !catalogPrivateRecords) return;
    const button = $("cc-catalog-more");
    const statusLine = $("cc-catalog-status");
    button.disabled = true;
    statusLine.textContent = "Loading more private records…";
    try {
      const params = new URLSearchParams({ limit: "100", beforeId: String(catalogNextCursor) });
      if (catalogPrivateType) params.set("type", catalogPrivateType);
      if (catalogPrivateQuery) params.set("q", catalogPrivateQuery);
      const response = await fetch(`/api/command-center/records?${params.toString()}`, { cache: "no-store", credentials: "same-origin" });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const result = await response.json();
      catalogRows.push(...(result.records || []).map(record => ({
        section: record.recordType,
        key: record.recordKey,
        status: record.status,
        source: record.source,
        updatedAt: record.updatedAt,
        value: record.payload,
      })));
      catalogNextCursor = result.nextCursor ?? null;
      renderCatalogRows();
    } catch (error) {
      statusLine.textContent = `Could not load more records: ${error.message}`;
      statusLine.className = "cc-status warn";
    } finally {
      button.disabled = false;
    }
  });

  $("cc-catalog-query").addEventListener("input", renderCatalogRows);

  $('cc-plan').addEventListener('click', () => {
    const text = task.value.trim();
    if (!text) { status.textContent = 'Enter a job or task first.'; status.className = 'cc-status warn'; return; }
    const selected = infer(text);
    renderCaps(selected);
    const criteria = [
      'Clear definition of done',
      'Inputs and constraints documented',
      'Selected capabilities mapped',
      'Evidence required before completion',
      'Failure checkpoint and recovery path'
    ];
    contract.value = JSON.stringify({ task: text, acceptance_criteria: criteria, capabilities: selected, benchmark_id: `local-${Date.now()}`, runner: 'local', network: 'off-by-default', evidence_required: true }, null, 2);
    status.textContent = `Planned locally: ${selected.length} capabilities. No external model call was made.`;
    status.className = 'cc-status good';
    void saveRecord("task_plan", JSON.parse(contract.value).benchmark_id, "planned", JSON.parse(contract.value));
    write(`PLANNED task with capabilities: ${selected.join(', ')}`);
  });

  $('cc-benchmark').addEventListener('click', () => {
    const text = task.value.trim();
    if (!text) { status.textContent = 'Enter a job before creating a benchmark.'; status.className = 'cc-status warn'; return; }
    const id = `local-benchmark-${Date.now()}`;
    contract.value = JSON.stringify({ benchmark_id: id, task: text, baseline: 'required', acceptance_criteria: ['defined before execution'], before_after: true, failure_cases: true, reproduction_metadata: true }, null, 2);
    status.textContent = `Benchmark contract created locally: ${id}`;
    status.className = 'cc-status good';
    void saveRecord("benchmark_contract", id, "planned", JSON.parse(contract.value));
    write(`CREATED benchmark contract ${id}; execution not claimed.`);
  });

  $('cc-clear').addEventListener('click', () => { task.value = ''; renderCaps(); status.textContent = 'Ready — local planning mode.'; status.className = 'cc-status'; write('CLEARED current task.'); });

  $('cc-copy').addEventListener('click', async () => { await navigator.clipboard.writeText(contract.value); status.textContent = 'Contract copied to clipboard.'; status.className = 'cc-status good'; write('COPIED contract.'); });

  $('cc-download').addEventListener('click', () => {
    const blob = new Blob([contract.value], { type: 'application/json' });
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'buddy-task-contract.json'; a.click(); URL.revokeObjectURL(a.href);
    write('SAVED local task contract.');
  });

  $('cc-sync').addEventListener("click", async () => {
    const indicator = $('cc-persistence-status');
    indicator.textContent = "Verifying generated repository catalogs and synchronizing records…";
    indicator.className = "cc-status";
    try {
      const response = await fetch("/api/command-center/sync", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok || result.persisted !== true) throw new Error(result.error || `HTTP ${response.status}`);
      const inventory = result.inventories || {};
      indicator.textContent = `Saved ${result.recordsPersisted} catalog records across ${Object.keys(result.artifacts || {}).length} verified artifacts. Inventory: ${inventory.masterbots || 0} MasterBots, ${inventory.domainProfiles || 0} domain profiles, including ${inventory.sharedPlatformMasterbots || 0} shared-platform MasterBots. ${result.recordsSkipped ? `${result.recordsSkipped} oversized records were skipped.` : "No records were skipped."}`;
      indicator.className = result.complete ? "cc-status good" : "cc-status warn";
      await loadPersistentRecords();
    } catch (error) {
      indicator.textContent = `Repository sync not confirmed: ${error.message}`;
      indicator.className = "cc-status warn";
    }
  });

  $('cc-export').addEventListener("click", async () => {
    const indicator = $("cc-persistence-status");
    indicator.textContent = "Preparing your private Command Center backup…";
    indicator.className = "cc-status";
    try {
      const response = await fetch("/api/command-center/export", { cache: "no-store", credentials: "same-origin" });
      const backup = await response.json().catch(() => ({}));
      if (!response.ok || backup.schema !== "dreamco.command_center.backup.v1" || !Array.isArray(backup.records)) {
        throw new Error(backup.error || `HTTP ${response.status}`);
      }
      if (backup.recordCount !== backup.records.length) throw new Error("Backup record count does not match its contents.");
      const blob = new Blob([JSON.stringify(backup)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `dreamco-command-center-backup-${new Date().toISOString().slice(0, 10)}.json`;
      link.click();
      URL.revokeObjectURL(url);
      indicator.textContent = `Exported ${backup.records.length.toLocaleString()} private records. Keep this file somewhere secure.`;
      indicator.className = "cc-status good";
    } catch (error) {
      indicator.textContent = `Backup not created: ${error.message}`;
      indicator.className = "cc-status warn";
    }
  });

  $('cc-restore').addEventListener("click", () => $("cc-restore-file").click());

  $("cc-restore-file").addEventListener("change", async (event) => {
    const file = event.target.files?.[0];
    const indicator = $("cc-persistence-status");
    if (!file) return;
    indicator.textContent = "Validating backup before restoring…";
    indicator.className = "cc-status";
    try {
      if (file.size > 25 * 1024 * 1024) throw new Error("Backup file exceeds the 25 MiB limit.");
      const backup = JSON.parse(await file.text());
      if (backup.schema !== "dreamco.command_center.backup.v1" || !Array.isArray(backup.records) ||
          backup.recordCount !== backup.records.length || backup.records.length > 5000) {
        throw new Error("File is not a supported, complete Command Center backup.");
      }
      const seenKeys = new Set();
      for (const record of backup.records) {
        const key = `${record.recordType}\0${record.recordKey}`;
        if (seenKeys.has(key)) throw new Error("Backup contains duplicate record identities.");
        seenKeys.add(key);
      }
      if (!window.confirm(`Restore ${backup.records.length.toLocaleString()} records? Matching records will be updated; no existing records will be deleted.`)) {
        indicator.textContent = "Restore cancelled; no records were changed.";
        return;
      }
      const chunks = [];
      let batch = [];
      for (const record of backup.records) {
        const candidate = [...batch, record];
        const bytes = new TextEncoder().encode(JSON.stringify({ schema: backup.schema, records: candidate })).length;
        if (candidate.length > 20 || bytes > 64 * 1024) {
          if (!batch.length) throw new Error("A backup record is too large to restore safely.");
          chunks.push(batch);
          batch = [record];
        } else {
          batch = candidate;
        }
      }
      if (batch.length) chunks.push(batch);
      let restored = 0;
      for (const chunk of chunks) {
        const response = await fetch("/api/command-center/restore", {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ schema: backup.schema, records: chunk }),
        });
        const result = await response.json().catch(() => ({}));
        if (!response.ok || result.persisted !== true) throw new Error(result.error || `HTTP ${response.status}; ${restored} records restored before the failure`);
        restored += result.restored;
        indicator.textContent = `Restoring backup: ${restored.toLocaleString()} of ${backup.records.length.toLocaleString()} records…`;
      }
      indicator.textContent = `Restored ${restored.toLocaleString()} records using merge-only recovery. Existing records were not deleted.`;
      indicator.className = "cc-status good";
      await loadPersistentRecords();
    } catch (error) {
      indicator.textContent = `Restore incomplete or rejected: ${error.message}. Re-running the same backup is safe.`;
      indicator.className = "cc-status warn";
    } finally {
      event.target.value = "";
    }
  });

  $('cc-search').addEventListener("click", async () => {
    const query = $("cc-search-query").value.trim();
    const target = $("cc-search-results");
    target.textContent = "Searching private records…";
    try {
      const params = new URLSearchParams({ limit: "50" });
      if (query) params.set("q", query);
      const response = await fetch(`/api/command-center/records?${params.toString()}`, { cache: "no-store", credentials: "same-origin" });
      if (response.status === 401) throw new Error("Sign in to search private records.");
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const result = await response.json();
      renderSavedRecords(Array.isArray(result.records) ? result.records : []);
      $("cc-persistence-status").textContent = `Found ${result.count || 0} matching saved records.`;
      $("cc-persistence-status").className = "cc-status good";
    } catch (error) {
      target.textContent = error.message;
      $("cc-persistence-status").textContent = "Private search is unavailable.";
      $("cc-persistence-status").className = "cc-status warn";
    }
  });


  async function refreshGmailConnection() {
    const status = $("gmail-connection-status");
    const disconnect = $("gmail-disconnect");
    status.textContent = "Checking Gmail connection…";
    status.className = "cc-status";
    try {
      const response = await fetch("/api/integrations/gmail/connection", { credentials: "same-origin", cache: "no-store" });
      const result = await response.json().catch(() => ({}));
      if (response.status === 401) throw new Error("Sign in with your Buddy account before connecting Gmail.");
      if (!response.ok) throw new Error(result.error || "Gmail status is unavailable.");
      const connection = result.connection;
      if (!connection) {
        status.textContent = "No Gmail mailbox is connected. Explicit content consent is required.";
        status.className = "cc-status";
        disconnect.disabled = true;
      } else if (!result.connected) {
        status.textContent = "Gmail reauthorization required for " + connection.email + ". Connect again to restore read-only access.";
        status.className = "cc-status warn";
        disconnect.disabled = false;
      } else {
        status.textContent = "Connected: " + connection.email +
          " · content consent: " + Boolean(connection.contentConsent) +
          " · draft permission: " + Boolean(connection.draftConsent) +
          " · label permission: " + Boolean(connection.labelsConsent) +
          " · provider send-capable scope: " + Boolean(result.providerScopeCanSend) +
          " · read-only mode: " + !Boolean(result.providerScopeCanSend) + ".";
        status.className = "cc-status good";
        disconnect.disabled = false;
        $("gmail-content-consent").checked = Boolean(connection.contentConsent);
        // The live integration is intentionally read-only until the approval-gated write path ships.
      }
    } catch (error) {
      status.textContent = error.message;
      status.className = "cc-status warn";
      disconnect.disabled = true;
    }
  }

  $("gmail-connect").addEventListener("click", async () => {
    const status = $("gmail-connection-status");
    status.className = "cc-status";
    if (!$("gmail-content-consent").checked) {
      status.textContent = "Check the explicit content-consent box before connecting.";
      status.className = "cc-status warn";
      return;
    }
    status.textContent = "Preparing secure Google authorization…";
    try {
      const response = await fetch("/api/integrations/gmail/oauth/start", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          contentConsent: true,
          draftConsent: false,
          labelsConsent: false
        })
      });
      const result = await response.json().catch(() => ({}));
      if (response.status === 401) throw new Error("Sign in before connecting Gmail.");
      if (!response.ok || typeof result.authorizationUrl !== "string") throw new Error(result.error || "Gmail authorization could not be started.");
      status.textContent = "Redirecting to Google. Review the exact permissions on Google's consent screen.";
      window.location.assign(result.authorizationUrl);
    } catch (error) {
      status.textContent = error.message;
      status.className = "cc-status warn";
    }
  });

  $("gmail-disconnect").addEventListener("click", async () => {
    const status = $("gmail-connection-status");
    if (!window.confirm("Disconnect Gmail and delete Buddy's stored refresh token and pending notifications?")) return;
    status.textContent = "Disconnecting Gmail…";
    try {
      const response = await fetch("/api/integrations/gmail/connection", {
        method: "DELETE", credentials: "same-origin"
      });
      if (!response.ok && response.status !== 204) throw new Error("Gmail disconnection failed.");
      status.textContent = "Gmail disconnected. Stored credentials and queued notifications were deleted.";
      status.className = "cc-status good";
      $("gmail-content-consent").checked = false;

      $("gmail-disconnect").disabled = true;
    } catch (error) {
      status.textContent = error.message;
      status.className = "cc-status warn";
    }
  });


  async function loadGmailTriageResults() {
    const status = $("gmail-triage-status");
    const target = $("gmail-triage-results");
    status.textContent = "Loading minimized Gmail summaries…";
    status.className = "cc-status";
    target.textContent = "Loading…";
    try {
      const response = await fetch("/api/integrations/gmail/triage", { credentials: "same-origin", cache: "no-store" });
      const result = await response.json().catch(() => ({}));
      if (response.status === 401) throw new Error("Sign in to view private Gmail triage results.");
      if (!response.ok) throw new Error(result.error || "Gmail triage results are unavailable.");
      const rows = Array.isArray(result.results) ? result.results : [];
      target.textContent = rows.length ? rows.map((row) => [
        "[" + new Date(row.created_at).toLocaleString() + "] " + row.intent,
        "Thread: " + row.thread_id,
        row.executive_summary,
        "Action items: " + JSON.stringify(row.action_items || [])
      ].join("\n")).join("\n\n--------------------\n\n") : "No triage results yet. The background Gmail worker may not be configured or may be waiting for a new message.";
      status.textContent = "Loaded " + rows.length + " minimized triage result(s).";
      status.className = "cc-status good";
    } catch (error) {
      target.textContent = "Private Gmail triage results are unavailable.";
      status.textContent = error.message;
      status.className = "cc-status warn";
    }
  }

  $("gmail-triage-refresh").addEventListener("click", loadGmailTriageResults);

  $("gmail-refresh").addEventListener("click", refreshGmailConnection);
  if (new URLSearchParams(window.location.search).has("gmail")) {
    const outcome = new URLSearchParams(window.location.search).get("gmail");
    $("gmail-connection-status").textContent = outcome === "connected" ? "Google authorization completed. Checking saved mailbox state…" : "Gmail connection did not complete. Review backend configuration and retry.";
    if (outcome === "connected") $("gmail-connection-status").className = "cc-status good";
  }
  refreshGmailConnection();
  loadGmailTriageResults();

  renderCaps();
  loadCommandCenterData();
  loadSelectedCatalog();
  loadPersistentRecords();
  const prior = readLocalHistory();
  if (prior.length) log.textContent += prior.slice(-20).map(x => `[${x.stamp}] ${x.line}`).join('\n') + '\n';
})();
