from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/buddy-pr-read-only-triage.yml"

EXPECTED_WORKFLOWS = (
    "Repository Test Matrix",
    "CodeQL Security Scan",
    "Code Trust Gate",
    "Master Preflight and Root Cause Gate",
    "DreamCo Core Health",
    "Validate Buddy Master Bootcamp Dataset",
    "Buddy Authorized Repository Index",
    "DreamCo Mainline Health Watch",
    "Repository Documentation Catalog",
    "Release Supply Chain Evidence",
    "DreamCo PR Quality Gate",
    "Fleet runtime truth",
    "DreamCo PR Review and MR Issue Gate",
    "Full System Certification",
    "DreamCo Production Closure Audit",
    "Buddy Unified Autonomy Runtime",
    "Buddy Continuous Learning Runner and Four-Stream Evidence Check",
    "DreamCo 55-Division Curriculum",
    "Autonomous Revenue Bootcamp Offline Contract",
    "Buddy Bootcamp Curriculum",
    "DREAM-AI-401 Course Validation",
    "Google and freeCodeCamp Bootcamp Readiness",
    "DreamCo Auto-Ingest PR Validation",
    "DreamCo Fast Track Knowledge Index",
    "Buddy Continuous Study Policy",
)


def test_triage_workflow_has_bounded_non_recursive_failure_triggers():
    source = WORKFLOW.read_text(encoding="utf-8")
    assert "pull_request:" in source
    assert "pull_request_target:" not in source
    assert "types: [opened, synchronize, reopened]" in source
    assert "workflow_run:" in source
    assert "workflows:" in source
    assert r"\${{" not in source
    assert "check_suite:" not in source
    assert "github.event.workflow_run.conclusion == 'failure'" in source
    for name in EXPECTED_WORKFLOWS:
        assert f"- {name}" in source


def test_triage_workflow_uses_unique_latest_head_concurrency():
    source = WORKFLOW.read_text(encoding="utf-8")
    assert "github.event.pull_request.number" in source
    assert "github.event.workflow_run.id" in source
    assert "github.run_id" in source
    assert "cancel-in-progress: true" in source


def test_triage_workflow_is_read_only_and_checks_out_trusted_main():
    source = WORKFLOW.read_text(encoding="utf-8")
    for permission in (
        "contents: read",
        "pull-requests: read",
        "checks: read",
        "statuses: read",
        "actions: read",
    ):
        assert permission in source
    assert "contents: write" not in source
    assert "pull-requests: write" not in source
    assert "statuses: write" not in source
    assert "ref: main" in source
    assert "persist-credentials: false" in source
    assert r"\${{" not in source
    assert "secrets." not in source
    assert "github.event.pull_request.head.ref" not in source
    assert "github.event.pull_request.head.sha" not in source
    assert "pytest" not in source
    assert "pip install" not in source
