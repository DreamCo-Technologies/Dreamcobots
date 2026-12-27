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


def test_incident_triage_subscribes_only_to_high_signal_mainline_gates():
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
    assert "Training Strategy College Contract" not in trigger
    assert "DreamCo Four-Language Arena" not in trigger


def test_incident_deduplication_avoids_paginating_unbounded_issue_comments():
    workflow_path = ROOT / ".github" / "workflows" / "dreamco-ci-incident-triage.yml"
    workflow = workflow_path.read_text(encoding="utf-8")
    assert "github.paginate(github.rest.issues.listComments" not in workflow
    assert "github.rest.issues.listComments" not in workflow
    assert "Recorded run IDs (dedupe index)" in workflow
    assert "github.rest.issues.update" in workflow
    assert "slice(-1000)" in workflow
