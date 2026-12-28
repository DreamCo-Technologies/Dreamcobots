from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_incident_triage_only_auto_records_main_branch_failures():
    workflow_path = ROOT / ".github" / "workflows" / "dreamco-ci-incident-triage.yml"
    workflow = workflow_path.read_text(encoding="utf-8")
    trigger_start = workflow.index("  workflow_run:")
    trigger_end = workflow.index("  workflow_dispatch:")
    trigger = workflow[trigger_start:trigger_end]
    job_start = workflow.index("  create-or-update-incident:")
    job_end = workflow.index("    runs-on:", job_start)
    job = workflow[job_start:job_end]
    assert "branches: [main]" in trigger
    assert "github.event.workflow_run.head_branch == 'main'" in job
    assert "workflow_dispatch" in job
    assert "issues: write" in workflow
    assert "contents: write" not in workflow
    assert "pull-requests: write" not in workflow


def test_incident_triage_never_checks_out_or_executes_pull_request_code():
    workflow_path = ROOT / ".github" / "workflows" / "dreamco-ci-incident-triage.yml"
    workflow = workflow_path.read_text(encoding="utf-8")
    assert "actions/checkout" not in workflow
    assert "workflow_run.head_sha" in workflow
    assert "No PR code" in workflow


def test_incident_triage_preserves_mainline_subscriptions_until_bounded_sweep_exists():
    workflow_path = ROOT / ".github" / "workflows" / "dreamco-ci-incident-triage.yml"
    workflow = workflow_path.read_text(encoding="utf-8")
    trigger_start = workflow.index("  workflow_run:")
    trigger_end = workflow.index("  workflow_dispatch:")
    trigger = workflow[trigger_start:trigger_end]
    expected = (
        "Repository Test Matrix",
        "Code Trust Gate",
        "DreamCo Core Health",
        "Actions Health",
        "Release Supply Chain Evidence",
        "Fleet runtime truth",
        "Full System Certification",
        "Deploy Buddy Website",
        "Buddy 24h Sandbox Soak",
    )
    for name in expected:
        assert f"- {name}" in trigger
    # The current catch-all sweep can itself exhaust quota, and does not persist a
    # bounded cursor. Preserve previously subscribed main failures, rather than
    # trading fewer alerts for silently omitted runs.
    for name in (
        "Training Strategy College Contract",
        "DreamCo Four-Language Arena",
        "DreamCo PR Review and MR Issue Gate",
        "Master Preflight and Root Cause Gate",
        "Buddy Preventive Engineering",
        "Buddy Actions Test Lab",
        "Dependency Review",
        "Actions Failure Watch",
        "Issue Intelligence",
        "DreamCo Repository System Watch",
        "DreamCo Actions Command Center",
        "Parallel Benchmark Gap Builders",
        "Native Local Foundry Contract",
        "Buddy Pages Link Check",
        "Buddy Daily Capability Audit",
        "Media Studio Contract Tests",
    ):
        assert f"- {name}" in trigger


def test_incident_deduplication_avoids_paginating_unbounded_issue_comments():
    workflow_path = ROOT / ".github" / "workflows" / "dreamco-ci-incident-triage.yml"
    workflow = workflow_path.read_text(encoding="utf-8")
    assert "github.paginate(github.rest.issues.listComments" not in workflow
    assert "github.rest.issues.listComments" not in workflow
    assert "Recorded run IDs (dedupe index)" in workflow
    assert "github.rest.issues.update" in workflow
    assert "slice(-1000)" in workflow


def _run_incident_script(mode: str) -> dict:
    import json
    import shutil
    import subprocess
    import textwrap

    workflow = (ROOT / ".github/workflows/dreamco-ci-incident-triage.yml").read_text()
    script = textwrap.dedent(workflow.split("          script: |" + chr(10), 1)[1])
    node = shutil.which("node")
    assert node
    harness = """
const script = JSON.parse(process.argv[1]);
const mode = process.argv[2];
const calls = [], outputs = {}, summaries = [];
let failure = null;
const mkJob = (id, bad = false) => ({
  id, name: bad ? "failed" : "ok-" + id,
  conclusion: bad ? "failure" : "success",
  steps: bad ? [{name:"verify", conclusion:"failure"}] : []
});
const rateError = Object.assign(new Error("API rate limit exceeded"), {
  status: 403, response: { headers: {
    "X-RateLimit-Remaining": "0", "Retry-After": "120",
    "X-RateLimit-Reset": String(Math.floor(Date.now()/1000) + 240)
  }}
});
const github = {rest: {actions: {
  listJobsForWorkflowRun: async ({page}) => {
    calls.push(["jobs", page]);
    if (mode === "quota") throw rateError;
    if (mode === "permission") throw Object.assign(new Error("Forbidden"), {status:403});
    if (mode === "job_limit")
      return {data:{total_count:401,jobs:Array.from({length:100},(_,i)=>mkJob((page-1)*100+i+1))}};
    if (mode === "job_paginate")
      return {data:{total_count:101,jobs:page===1?Array.from({length:100},(_,i)=>mkJob(i+1)):[mkJob(101,true)]}};
    return {data:{total_count:1,jobs:[mkJob(1,true)]},headers:mode==="quota_after_jobs"?{
       "x-ratelimit-remaining":"0","x-ratelimit-reset":String(Math.floor(Date.now()/1000)+120)
    }:{}};
  }
},issues:{
  listForRepo: async ({page})=>{
    calls.push(["issues",page]);
    if(mode==="issue_limit") return {data:Array.from({length:100},()=>({title:"unrelated"})),headers:{link:'<next>; rel="next"'}};
    if(mode==="partial_write"){
      const fingerprint = require("crypto").createHash("sha256")
        .update("99|test|failed|verify|job_or_step_failure").digest("hex").slice(0,16);
      return {data:[{number:5,title:"existing ["+fingerprint+"]",body:"canonical incident"}],headers:{}};
    }
    return {data:[],headers:{}};
  },
  create: async ({body})=>{calls.push(["create"]);return {data:{number:55}};},
  createComment: async ()=>{calls.push(["comment"]);return {data:{id:1234}};},
  update: async ()=>{calls.push(["update"]);throw rateError;}
}},request: async()=>{throw Error("unexpected annotations request")}};
const run = {id:123,head_branch:"main",head_sha:"a".repeat(40),name:"Test",workflow_id:99,
  conclusion:"failure", html_url:"https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/123"};
const context = {eventName:"workflow_run",repo:{owner:"DreamCo-Technologies",repo:"Dreamcobots"},payload:{workflow_run:run}};
const summary={addHeading(v){summaries.push(v);return this;},addList(v){summaries.push(...v);return this;},
  addLink(){return this;},async write(){}};
const core={summary,setOutput(k,v){outputs[k]=v;},setFailed(v){failure=v;},info(){},warning(){}};
const AsyncFunction = Object.getPrototypeOf(async function(){}).constructor;
(new AsyncFunction("github","context","core","require",script))(github,context,core,require)
  .then(()=>console.log(JSON.stringify({calls,outputs,summaries,failure})))
  .catch(e=>{console.error(e);process.exit(1)});
"""
    result = subprocess.run(
        [node, "-e", harness, json.dumps(script), mode],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


def test_incident_quota_deferred_without_retry_or_issue_mutation():
    result = _run_incident_script("quota")
    assert result["calls"] == [["jobs", 1]]
    assert result["outputs"]["triage_status"] == "RATE_LIMIT_DEFERRED"
    assert result["outputs"]["inspection_complete"] == "false"
    assert result["outputs"]["retry_at"]
    assert result["failure"]
    assert any("Quota remaining: 0" in line for line in result["summaries"])


def test_incident_stops_before_additional_calls_if_quota_exhausted_in_success_response():
    result = _run_incident_script("quota_after_jobs")
    assert result["calls"] == [["jobs", 1]]
    assert result["outputs"]["triage_status"] == "RATE_LIMIT_DEFERRED"


def test_incident_paginates_jobs_and_finds_failure_beyond_first_page():
    result = _run_incident_script("job_paginate")
    assert result["calls"] == [["jobs", 1], ["jobs", 2], ["issues", 1], ["create"]]
    assert result["outputs"]["inspection_complete"] == "true"
    assert not result["failure"]


def test_incident_refuses_issue_creates_when_job_or_issue_inventory_is_truncated():
    jobs = _run_incident_script("job_limit")
    issues = _run_incident_script("issue_limit")
    assert jobs["calls"] == [["jobs", 1], ["jobs", 2], ["jobs", 3], ["jobs", 4]]
    assert issues["calls"] == [["jobs", 1], ["issues", 1], ["issues", 2], ["issues", 3]]
    for result in (jobs, issues):
        assert result["outputs"]["inspection_complete"] == "false"
        assert result["outputs"]["triage_status"] == "INSPECTION_INCOMPLETE"
        assert result["failure"]


def test_incident_does_not_misclassify_permission_failure_as_quota():
    result = _run_incident_script("permission")
    assert result["calls"] == [["jobs", 1]]
    assert result["outputs"]["triage_status"] == "INSPECTION_INCOMPLETE"
    assert "retry_at" not in result["outputs"]


def test_partial_incident_write_quota_failure_requires_manual_reconciliation():
    result = _run_incident_script("partial_write")
    assert result["calls"] == [["jobs", 1], ["issues", 1], ["comment"], ["update"]]
    assert result["outputs"]["inspection_complete"] == "false"
    assert result["outputs"]["triage_status"] == "RATE_LIMIT_DEFERRED"
    assert result["failure"]
    assert any(
        "Verify any issue mutation before retrying" in line
        for line in result["summaries"]
    )
