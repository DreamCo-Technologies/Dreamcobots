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
    assert "github.event.workflow_run.head_sha" in source
    assert "github.event.workflow_run.conclusion || github.event_name" in source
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


def test_non_pr_workflow_runs_do_not_start_api_inspection():
    source = WORKFLOW.read_text(encoding="utf-8")
    positive = (
        "(github.event.workflow_run.event == 'pull_request' || "
        "github.event.workflow_run.event == 'pull_request_target')"
    )
    negative = (
        "(github.event.workflow_run.event != 'pull_request' && "
        "github.event.workflow_run.event != 'pull_request_target')"
    )
    steps = source.split("      - name: ")
    skip = next(step for step in steps if step.startswith("Skip successful"))
    assert negative in skip
    assert "not applicable" in skip
    for name in (
        "Check out trusted main",
        "Set up Python",
        "Inspect open PR heads without executing their code",
        "Upload read-only triage report",
    ):
        step = next(item for item in steps if item.startswith(name))
        assert positive in step, name
        assert "github.event_name != 'workflow_run'" in step, name
        assert "github.event.workflow_run.conclusion == 'failure'" in step, name
