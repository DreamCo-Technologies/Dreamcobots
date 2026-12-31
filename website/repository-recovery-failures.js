(() => {
  "use strict";
  const mount = document.getElementById("repo-recovery-failure-panel");
  if (!mount) return;
  const snapshotPath = "data/recovery/repository-recovery-status.json";
  const schema = "dreamco.buddy.actions_failure_inventory.v1";
  const pageSize = 25;
  const allowedRepo = /^[A-Za-z0-9_.-]{1,100}\/[A-Za-z0-9_.-]{1,100}$/;
  const allowedSha = /^[a-f0-9]{40,64}$/i;
  const labels = {
    failed: "Failed / timed out", manual_action_required: "Manual action required",
    non_passing: "Other non-passing", pending: "Pending", unknown: "Unknown", passed: "Passed (run only)",
  };
  function number(value) { return Number.isSafeInteger(value) && value >= 0 ? value : null; }
  function id(value) { return number(value) > 0 ? value : null; }
  function repoName(value) {
    return typeof value === "string" && allowedRepo.test(value) &&
      value.split("/").every(part => part !== "." && part !== "..") ? value : null;
  }
  function text(tag, value, className) {
    const element = document.createElement(tag);
    element.textContent = String(value ?? "Unknown");
    if (className) element.className = className;
    return element;
  }
  function link(label, href, external = false) {
    const element = text("a", label, "btn btn-outline");
    element.href = href;
    if (external) { element.target = "_blank"; element.rel = "noopener noreferrer"; }
    return element;
  }
  function ghRun(repo, runId, jobId) {
    if (!repoName(repo) || !id(runId)) return null;
    const base = "https://github.com/" + repo + "/actions/runs/" + runId;
    return id(jobId) ? base + "/job/" + jobId : base;
  }
  function ghPr(repo, pr) {
    return repoName(repo) && id(pr) ? "https://github.com/" + repo + "/pull/" + pr : null;
  }
  function stateLabel(value) {
    return typeof value === "string" && Object.hasOwn(labels, value) ? labels[value] : labels.unknown;
  }
  function valueOrUnknown(value) { return number(value) === null ? "Unknown" : value.toLocaleString(); }
  function array(value) { return Array.isArray(value) ? value : []; }
  function option(value, label) { const e = text("option", label); e.value = value; return e; }
  function button(label) { const e = text("button", label, "btn btn-outline"); e.type = "button"; return e; }

  const title = text("h2", "Repository CI failure recovery");
  title.id = "repo-recovery-failure-title";
  mount.setAttribute("aria-labelledby", title.id);
  const description = text("p",
    "Read-only evidence across registered repositories. Review the exact run or existing pull request; no public button dispatches, approves or merges work.",
    "actions-boundary");
  const controls = document.createElement("div");
  controls.className = "actions-command-buttons";
  const reload = button("Refresh recovery snapshot");
  controls.append(
    reload,
    link("Run authorized Actions health audit", "buddy-control.html#job-actions_health"),
    link("Request authorized failure sweep (may open repair issues)", "buddy-control.html#job-actions_failure_sweep")
  );
  const status = text("p", "Loading recovery snapshot…", "actions-refresh-status");
  status.setAttribute("role", "status");
  const summary = document.createElement("p");
  const coordination = document.createElement("p");
  const controller = document.createElement("p");
  const lab = text("p", "Local lab: use python -m scripts.recovery_controller --lab-receipt with an authorized clone receipt, exact revision and independently pinned digest. Filter by component kind or status. Local static PASS is not execution, production readiness or training proof. Never upload private clone receipts.");
  const coverageDetails = document.createElement("details");
  coverageDetails.append(text("summary", "Repository evidence coverage"));
  const filters = document.createElement("div");
  filters.className = "actions-toolbar";
  const repoFilter = document.createElement("select");
  repoFilter.setAttribute("aria-label", "Filter recovery by repository");
  const stateFilter = document.createElement("select");
  stateFilter.setAttribute("aria-label", "Filter recovery by state");
  stateFilter.append(option("all", "All non-passing/pending runs"),
    ...Object.entries(labels).filter(([key]) => key !== "passed").map(([key, label]) => option(key, label)));
  const search = document.createElement("input");
  search.type = "search";
  const searchLabel = text("label", "Search workflow, run, job or root cause");
  search.setAttribute("aria-label", searchLabel.textContent);
  searchLabel.append(search);
  filters.append(repoFilter, stateFilter, searchLabel);
  const rows = document.createElement("div");
  rows.className = "workflow-list";
  const pagination = document.createElement("p");
  const more = button("Show more recorded runs");
  const historical = document.createElement("details");
  historical.append(text("summary", "Historical registered root-cause evidence (not automatically current)"));
  mount.replaceChildren(title, description, controls, status, summary, coordination, controller, lab, coverageDetails, filters, rows, pagination, more, historical);

  let inventory = null;
  let visible = pageSize;
  let requestId = 0;

  function appendCause(parent, cause, fallbackRepo) {
    if (!cause || typeof cause !== "object") return;
    const label = [cause.root_cause_id, cause.family, cause.registry_status].map(value =>
      typeof value === "string" && value ? value : "Unknown").join(" · ");
    const line = document.createElement("div");
    line.append(text("p", "Registered evidence: " + label));
    const owner = ghPr(repoName(cause.repository) || fallbackRepo, cause.remediation_owner_pr);
    if (owner) line.append(link("Review remediation PR #" + cause.remediation_owner_pr, owner, true));
    const evidence = ghRun(repoName(cause.repository) || fallbackRepo, cause.run_id, cause.job_id);
    if (evidence) line.append(link("Open registered evidence", evidence, true));
    parent.append(line);
  }

  function renderRun(run, repo) {
    const card = document.createElement("article");
    card.className = "actions-control-card";
    const label = typeof run.workflow_name === "string" && run.workflow_name ? run.workflow_name :
      id(run.workflow_id) ? "Workflow #" + run.workflow_id : "Unknown workflow";
    card.append(text("h3", label + " · run #" + valueOrUnknown(run.run_id)));
    card.append(text("p", repo + " · " + stateLabel(run.classification) +
      " · attempt " + valueOrUnknown(run.run_attempt) +
      " · head " + (typeof run.head_sha === "string" && allowedSha.test(run.head_sha) ? run.head_sha : "Unknown")));
    const actions = document.createElement("div");
    actions.className = "actions-command-buttons";
    const runUrl = ghRun(repo, run.run_id);
    if (runUrl) actions.append(link(run.classification === "manual_action_required" ?
      "Open GitHub run for manual action" : "Open exact GitHub run / authorized rerun", runUrl, true));
    const knownPrs = new Set();
    for (const pr of array(run.matching_open_prs)) {
      const href = ghPr(repo, pr);
      if (!href || knownPrs.has(pr)) continue;
      knownPrs.add(pr);
      actions.append(link("Review open PR #" + pr + " (head match)", href, true));
    }
    for (const pr of array(run.run_associated_prs)) {
      const href = ghPr(repo, pr);
      if (!href || knownPrs.has(pr)) continue;
      knownPrs.add(pr);
      actions.append(link("Review associated PR #" + pr + " (state unverified)", href, true));
    }
    if (!knownPrs.size && !array(run.root_cause_evidence).some(cause => cause && id(cause.remediation_owner_pr))) {
      card.append(text("p", "No existing remediation PR verified; owner triage required."));
    }
    card.append(actions);
    for (const cause of array(run.root_cause_evidence)) appendCause(card, cause, repo);
    const coverage = run.job_coverage || {};
    card.append(text("p", "Job evidence: " + (coverage.state || "unknown") +
      " · observed jobs " + valueOrUnknown(coverage.observed_count) +
      (coverage.reason ? " · " + String(coverage.reason) : "")));
    for (const job of array(run.jobs)) {
      if (!job || !id(job.job_id)) continue;
      const line = document.createElement("div");
      line.append(text("p", (typeof job.job_name === "string" && job.job_name ? job.job_name :
        "Job #" + job.job_id) + " · " + stateLabel(job.classification)));
      const href = ghRun(repo, run.run_id, job.job_id);
      if (href) line.append(link("Open job evidence", href, true));
      for (const cause of array(job.root_cause_evidence)) appendCause(line, cause, repo);
      card.append(line);
    }
    return card;
  }

  function searchText(run, repo) {
    return [repo, run.workflow_name, run.workflow_id, run.run_id, run.head_sha,
      ...array(run.jobs).flatMap(job => job && [job.job_name, job.job_id]),
      ...array(run.root_cause_evidence).flatMap(cause => cause && [cause.root_cause_id, cause.family])]
      .map(value => String(value ?? "")).join(" ").toLowerCase();
  }
  function render() {
    rows.replaceChildren();
    if (!inventory) {
      more.hidden = true;
      pagination.textContent = "No verified snapshot loaded.";
      return;
    }
    const selectedRepo = repoFilter.value || "all";
    const selectedState = stateFilter.value || "all";
    const query = String(search.value || "").trim().toLowerCase();
    const matched = [];
    for (const repo of array(inventory.repositories)) {
      if (!repo || !repoName(repo.repository) || (selectedRepo !== "all" && selectedRepo !== repo.repository)) continue;
      for (const run of array(repo.runs)) {
        if (!run || !id(run.run_id) || run.repository !== repo.repository) continue;
        if (selectedState !== "all" && run.classification !== selectedState) continue;
        if (query && !searchText(run, repo.repository).includes(query)) continue;
        matched.push({ repo: repo.repository, run });
      }
    }
    matched.sort((a, b) => b.run.run_id - a.run.run_id);
    for (const row of matched.slice(0, visible)) rows.append(renderRun(row.run, row.repo));
    if (!matched.length) rows.append(text("p", "No matching observed runs. Missing or partial evidence is never a pass."));
    pagination.textContent = "Showing " + Math.min(visible, matched.length) + " of " + matched.length + " observed matching runs.";
    more.hidden = matched.length <= visible;
  }
  function displayCoordination(snapshot, stale = false) {
    const data = snapshot && snapshot.coding_agent_coordination;
    const valid = !stale && data && data.schema === "dreamco.coding_agent_coordination_summary.v1" &&
      data.coverage === "local_ledger_valid" && data.source === "local_owner_reviewed_ledger_only" &&
      data.live_github_verified === false && data.execution_authorized === false &&
      number(data.assignment_count) !== null && number(data.active_count) !== null &&
      data.active_count <= data.assignment_count;
    coordination.textContent = valid
      ? "Coding-agent coordination (local owner-reviewed ledger only): " +
        valueOrUnknown(data.active_count) + " active recorded claims of " +
        valueOrUnknown(data.assignment_count) + " records. Provider activation and live GitHub coverage: unknown. No execution authorized."
      : "Coding-agent coordination: local ledger coverage unknown; provider activation and live GitHub coverage unknown.";
  }
  function displaySummary(snapshot, next) {
    inventory = next;
    visible = pageSize;
    const timestamp = typeof snapshot.generated_at === "string" ? Date.parse(snapshot.generated_at) : NaN;
    const stale = !Number.isFinite(timestamp) || Date.now() - timestamp > 2 * 60 * 60 * 1000 || timestamp > Date.now() + 5 * 60 * 1000;
    displayCoordination(snapshot, stale);
    const queue = snapshot.recovery_controller;
    const queueValid = !stale && queue && queue.schema === "dreamco.recovery_controller.v1" &&
      queue.mode === "local_queue_validation" && queue.execution_authorized === false &&
      queue.merge_authorized === false && number(queue.queued_tasks) !== null &&
      number(queue.deferred_tasks) !== null && Date.parse(queue.observed_at) === timestamp;
    controller.textContent = queueValid
      ? "Recovery controller: " + valueOrUnknown(queue.queued_tasks) + " queued observations; " +
        valueOrUnknown(queue.deferred_tasks) + " deferred by quota. Local evidence validation only; no execution or merge authorized."
      : "Recovery controller: current queue evidence unavailable.";
    status.textContent = (stale ? "Stale or unknown snapshot time" : "Snapshot " + new Date(timestamp).toLocaleString()) +
      " · " + (next.coverage_complete === true ? "listed scope covered" : "partial or unknown coverage") +
      " · latest listed attempts only; prior rerun history is not exhaustive.";
    const counts = next.observed_run_counts && typeof next.observed_run_counts === "object" ? next.observed_run_counts : {};
    summary.textContent = "Registry repositories: " + valueOrUnknown(next.repository_count) +
      " · Observed failed: " + valueOrUnknown(counts.failed) +
      " · Manual action: " + valueOrUnknown(counts.manual_action_required) +
      " · Other non-passing: " + valueOrUnknown(counts.non_passing) +
      " · Pending: " + valueOrUnknown(counts.pending) +
      " · Unknown: " + valueOrUnknown(counts.unknown) +
      ". These are observed run counts, not merge eligibility.";
    repoFilter.replaceChildren(option("all", "All registered repositories"));
    coverageDetails.replaceChildren(text("summary", "Repository evidence coverage"));
    for (const repo of array(next.repositories)) {
      if (!repo || !repoName(repo.repository)) continue;
      const coverage = repo.run_coverage || {};
      const states = repo.run_counts || {};
      repoFilter.append(option(repo.repository, repo.repository + " (" + (coverage.state || "unknown") + ")"));
      coverageDetails.append(text("p", repo.repository + " · " + (coverage.state || "unknown") +
        " · observed " + valueOrUnknown(coverage.observed_count) + " of reported " + valueOrUnknown(coverage.reported_total) +
        " · workflows " + (Array.isArray(repo.workflows) ? repo.workflows.length : "Unknown") +
        " · failed " + valueOrUnknown(states.failed) + " · manual action " + valueOrUnknown(states.manual_action_required) +
        (coverage.reason ? " · " + coverage.reason : "")));
    }
    repoFilter.value = "all";
    historical.replaceChildren(text("summary", "Historical registered root-cause evidence (not automatically current)"));
    if (next.root_cause_registry_state !== "available") historical.append(text("p", "Root-cause registry partial or unavailable; unlinked runs remain untriaged."));
    for (const cause of array(next.registered_root_causes)) appendCause(historical, cause, repoName(cause && cause.repository));
    render();
  }
  async function load() {
    const current = ++requestId;
    status.textContent = "Loading read-only recovery snapshot…";
    try {
      const response = await fetch(snapshotPath, { cache: "no-store", method: "GET" });
      if (!response.ok) throw new Error("snapshot unavailable");
      const data = await response.json();
      const next = data && data.failure_inventory;
      if (!data || data.schema !== "dreamco.buddy.repository_recovery.v1" ||
          !next || next.schema !== schema || next.mode !== "read_only_sanitized_metadata" ||
          !Array.isArray(next.repositories) || !next.safety || next.safety.mutations_performed !== false) {
        throw new Error("failure inventory unknown");
      }
      if (current === requestId) displaySummary(data, next);
    } catch {
      if (current !== requestId) return;
      inventory = null;
      status.textContent = "Failure inventory unavailable or older schema. Coverage is unknown; no zero or passing claim.";
      summary.textContent = "Use the authorized owner controls to refresh the inventory.";
      displayCoordination(null);
      repoFilter.replaceChildren(option("all", "Unknown repositories"));
      coverageDetails.replaceChildren(text("summary", "Repository evidence coverage (unknown)"));
      historical.replaceChildren(text("summary", "Historical registered root-cause evidence (unavailable)"));
      render();
    }
  }
  reload.addEventListener("click", load);
  repoFilter.addEventListener("change", () => { visible = pageSize; render(); });
  stateFilter.addEventListener("change", () => { visible = pageSize; render(); });
  search.addEventListener("input", () => { visible = pageSize; render(); });
  more.addEventListener("click", () => { visible += pageSize; render(); });
  load();
})();
