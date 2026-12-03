(() => {
  "use strict";
  const REPO = "DreamCo-Technologies/Dreamcobots";
  const API = "https://api.github.com/repos/DreamCo-Technologies/Dreamcobots";
  const PAGE_SIZE = 100;
  const REFRESH_MS = 120000;
  const state = { runs: [], page: 0, loading: false, exhausted: false, remaining: null, reset: null, jobs: new Map(), expanded: new Set() };
  const $ = (id) => document.getElementById(id);
  const el = (tag, text, cls) => { const n = document.createElement(tag); if (text !== undefined && text !== null) n.textContent = String(text); if (cls) n.className = cls; return n; };
  const date = (value) => { if (!value) return "time unavailable"; const d = new Date(value); return Number.isNaN(d.getTime()) ? "time unavailable" : d.toLocaleString(); };
  const statusKey = (r) => r.status === "completed" ? (r.conclusion || "unknown") : (r.status || "unknown");
  const isActive = (r) => ["queued","in_progress","waiting","pending","requested"].includes(r.status);
  const isFailed = (r) => ["failure","timed_out","action_required","startup_failure","stale"].includes(r.conclusion);
  const isOther = (r) => ["cancelled","skipped","neutral"].includes(r.conclusion);
  const label = (v) => String(v || "unknown").replaceAll("_"," ");
  function updateRate(response) {
    const remaining = response.headers.get("x-ratelimit-remaining");
    const reset = response.headers.get("x-ratelimit-reset");
    if (remaining !== null) state.remaining = remaining;
    if (reset !== null) state.reset = Number(reset);
    $("runs-rate").textContent = state.remaining ?? "unknown";
  }
  async function getJson(url) {
    const response = await fetch(url, { headers: { Accept: "application/vnd.github+json" }, cache: "no-store" });
    updateRate(response);
    if (!response.ok) {
      let detail = "HTTP " + response.status;
      try { const body = await response.json(); detail += ": " + (body.message || "GitHub API request failed"); } catch {}
      if (response.status === 403 || response.status === 429) detail += ". Rate limit may have been reached; wait for reset.";
      throw new Error(detail);
    }
    return response.json();
  }
  function filteredRuns() {
    const q = $("runs-search").value.trim().toLowerCase();
    const workflow = $("runs-workflow").value, status = $("runs-status").value, event = $("runs-event").value;
    return state.runs.filter(r => {
      const haystack = [r.name,r.display_title,r.head_branch,r.head_sha,r.event,r.actor?.login].join(" ").toLowerCase();
      if (q && !haystack.includes(q)) return false;
      if (workflow && String(r.workflow_id) !== workflow) return false;
      if (event && r.event !== event) return false;
      if (status === "active" && !isActive(r)) return false;
      if (status === "success" && r.conclusion !== "success") return false;
      if (status === "failure" && !isFailed(r)) return false;
      if (status === "other" && !(isOther(r) || (!isActive(r) && !isFailed(r) && r.conclusion !== "success"))) return false;
      return true;
    });
  }
  function summary() {
    $("runs-total").textContent = state.runs.length;
    $("runs-active").textContent = state.runs.filter(isActive).length;
    $("runs-success").textContent = state.runs.filter(r => r.conclusion === "success").length;
    $("runs-failed").textContent = state.runs.filter(isFailed).length;
    $("runs-other").textContent = state.runs.filter(isOther).length;
    $("runs-rate").textContent = state.remaining ?? "unknown";
  }
  function refreshFilters() {
    const workflowSelect = $("runs-workflow"), eventSelect = $("runs-event");
    const selectedWorkflow = workflowSelect.value, selectedEvent = eventSelect.value;
    const workflows = new Map(), events = new Set();
    state.runs.forEach(r => { if (r.workflow_id) workflows.set(String(r.workflow_id), r.name || ("Workflow " + r.workflow_id)); if (r.event) events.add(r.event); });
    workflowSelect.replaceChildren(el("option","All workflows")); workflowSelect.options[0].value = "";
    [...workflows].sort((a,b) => a[1].localeCompare(b[1])).forEach(([id,name]) => { const o=el("option",name); o.value=id; workflowSelect.append(o); });
    eventSelect.replaceChildren(el("option","All events")); eventSelect.options[0].value = "";
    [...events].sort().forEach(event => { const o=el("option",event); o.value=event; eventSelect.append(o); });
    workflowSelect.value = selectedWorkflow; eventSelect.value = selectedEvent;
  }
  function render() {
    summary();
    const host = $("runs-list"); host.replaceChildren();
    const rows = filteredRuns();
    $("runs-message").textContent = rows.length + " matching runs shown · " + state.runs.length + " loaded across " + (state.page || 0) + " page(s) · latest refresh " + new Date().toLocaleTimeString();
    if (!rows.length) { host.append(el("article","No runs match the current filters.","run-card run-muted")); return; }
    rows.forEach(run => {
      const key = statusKey(run), card = el("article",undefined,"run-card");
      const head = el("div",undefined,"runs-card-head");
      const left = el("div"); left.append(el("h3",run.name || run.display_title || "Unnamed workflow"));
      left.append(el("p",run.display_title || "Run #" + run.run_number));
      const badge = el("span",label(key),"run-status run-" + (key || "unknown").replace(/[^a-z0-9_-]/gi,""));
      head.append(left,badge); card.append(head);
      const meta = el("div",undefined,"runs-meta");
      const details = [
        "Run #" + (run.run_number ?? run.id), "Event: " + label(run.event),
        "Branch: " + (run.head_branch || "unknown"), "Commit: " + String(run.head_sha || "").slice(0,12),
        "Started: " + date(run.run_started_at || run.created_at), "Updated: " + date(run.updated_at),
        "Actor: " + (run.actor?.login || "unknown"), "Attempt: " + (run.run_attempt || 1)
      ];
      details.forEach(v => meta.append(el("span",v,"run-muted"))); card.append(meta);
      const actions = el("div",undefined,"run-actions");
      const jobButton = el("button",state.expanded.has(run.id) ? "Hide jobs" : "Show jobs"); jobButton.type="button";
      jobButton.addEventListener("click",() => { if(state.expanded.has(run.id)){state.expanded.delete(run.id);render();}else{state.expanded.add(run.id);render();} });
      const open = el("a","Open run on GitHub","run-link"); open.href=run.html_url || ("https://github.com/"+REPO+"/actions"); open.target="_blank"; open.rel="noopener noreferrer";
      actions.append(jobButton,open); card.append(actions);
      if(state.expanded.has(run.id)){const panel=el("div",undefined,"run-jobs");const cached=state.jobs.get(run.id);if(cached){renderJobs(panel,cached);}else{panel.append(el("p","Loading jobs…","run-muted"));loadJobs(run.id,card);}card.append(panel);}
      host.append(card);
    });
  }
  function renderJobs(panel,data) {
    panel.replaceChildren();
    const jobs=data.jobs || [];
    panel.append(el("strong",jobs.length + " jobs"));
    if(!jobs.length) panel.append(el("p","No job records returned for this run.","run-muted"));
    jobs.forEach(job => {
      const row=el("div",undefined,"run-job");
      const name=el("span",(job.name || "Unnamed job") + (job.runner_name ? " · " + job.runner_name : ""));
      const conclusion=job.conclusion || job.status || "unknown";
      row.append(name,el("span",label(conclusion),"run-status run-"+String(conclusion).replace(/[^a-z0-9_-]/gi,"")));
      panel.append(row);
      const failed=(job.steps || []).filter(s => s.conclusion && !["success","skipped"].includes(s.conclusion));
      failed.forEach(step => panel.append(el("p","Failed step: " + step.name + " · " + label(step.conclusion),"run-error")));
    });
  }
  async function loadJobs(runId,card) {
    try {
      const data=await getJson(API+"/actions/runs/"+runId+"/jobs?per_page=100");
      state.jobs.set(runId,data);
      if(state.expanded.has(runId)) {
        const panel=card.querySelector(".run-jobs");
        if(panel) renderJobs(panel,data);
      }
    } catch(error) {
      const panel=card.querySelector(".run-jobs");
      if(panel) {panel.replaceChildren(el("p","Could not load jobs: "+error.message,"run-error"));}
    }
  }
  async function loadPage(page,append) {
    if(state.loading || (append && state.exhausted)) return;
    state.loading=true; $("runs-older").disabled=true; $("runs-refresh").disabled=true;
    $("runs-message").textContent="Loading GitHub Actions run page "+page+"…";
    try {
      const data=await getJson(API+"/actions/runs?per_page="+PAGE_SIZE+"&page="+page);
      const batch=data.workflow_runs || [];
      if(append) {
        const seen=new Set(state.runs.map(r=>r.id));
        batch.forEach(r=>{if(!seen.has(r.id)) state.runs.push(r);});
      } else {state.runs=batch;state.jobs.clear();state.expanded.clear();}
      state.page=page; state.exhausted=batch.length<PAGE_SIZE || state.runs.length >= (data.total_count || 0);
      refreshFilters(); render();
      $("runs-older").textContent=state.exhausted ? "No older runs in API result" : "Load older runs";
    } catch(error) {
      $("runs-message").textContent="GitHub Actions feed unavailable: "+error.message;
    } finally {
      state.loading=false; $("runs-older").disabled=state.exhausted; $("runs-refresh").disabled=false;
    }
  }
  async function refreshLatest() {
    if (state.loading) return;
    if (!state.runs.length) return loadPage(1,false);
    state.loading=true; $("runs-refresh").disabled=true;
    $("runs-message").textContent="Refreshing the newest GitHub Actions runs…";
    try {
      const data=await getJson(API+"/actions/runs?per_page="+PAGE_SIZE+"&page=1");
      const byId=new Map(state.runs.map(r=>[r.id,r]));
      (data.workflow_runs || []).forEach(r=>byId.set(r.id,r));
      state.runs=[...byId.values()].sort((a,b)=>String(b.created_at||"").localeCompare(String(a.created_at||"")));
      state.exhausted=state.runs.length >= (data.total_count || 0);
      refreshFilters(); render();
    } catch(error) {
      $("runs-message").textContent="Latest-run refresh failed: "+error.message+" · Previously loaded rows remain visible.";
    } finally {
      state.loading=false; $("runs-refresh").disabled=false;
      $("runs-older").disabled=state.exhausted;
    }
  }
  $("runs-refresh").addEventListener("click",refreshLatest);
  $("runs-older").addEventListener("click",()=>loadPage(state.page+1,true));
  ["runs-search","runs-workflow","runs-status","runs-event"].forEach(id => $(id).addEventListener(id==="runs-search"?"input":"change",render));
  loadPage(1,false);
  window.setInterval(()=>{if(!state.loading) refreshLatest();},REFRESH_MS);
})();