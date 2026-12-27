from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_incident_triage_only_auto_records_main_branch_failures():
    workflow = (ROOT / ".github/workflows/dreamco-ci-incident-triage.yml").read_text(encoding="utf-8")
    trigger = workflow[workflow.index("  workflow_run:"):workflow.index("  workflow_dispatch:")]
    job_start = workflow.index("  create-or-update-incident:")
    job = workflow[job_start:workflow.index("    runs-on:", job_start)]
    assert "branches: [main]" in trigger
    assert "github.event.workflow_run.head_branch == 'main'" in job
    assert "workflow_dispatch" in job
    assert "issues: write" in workflow
    assert "contents: write" not in workflow
    assert "pull-requests: write" not in workflow


def test_incident_triage_never_checks_out_or_executes_pull_request_code():
    workflow = (ROOT / ".github/workflows/dreamco-ci-incident-triage.yml").read_text(encoding="utf-8")
    assert "actions/checkout" not in workflow
    assert "workflow_run.head_sha" in workflow
    assert "No PR code" in workflow
