from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/buddy-pr-read-only-triage.yml"


def test_triage_workflow_uses_read_only_permissions_and_no_check_suite_loop():
    source = WORKFLOW.read_text(encoding="utf-8")
    assert "workflow_run:" in source
    assert "pull_request_target:" not in source
    assert "pull_request:" not in source
    assert "github.event.workflow_run.name != 'Buddy Read-Only Pull Request Triage'" in source
    assert "workflows:" not in source
    assert r"\${{" not in source
    assert "${{ github.token }}" in source
    assert "${{ github.repository }}" in source
    assert "${{ github.run_id }}" in source
    assert "cancel-in-progress: true" in source
    assert "github.event.workflow_run.head_branch" in source
    assert "workflow_run:" in source
    assert "types: [completed]" in source
    assert "check_suite:" not in source
    assert "github.event.workflow_run.conclusion == 'failure'" in source
    assert "contents: read" in source
    assert "pull-requests: read" in source
    assert "checks: read" in source
    assert "statuses: read" in source
    assert "actions: read" in source
    assert "contents: write" not in source
    assert "pull-requests: write" not in source
    assert "persist-credentials: false" in source
    assert "ref: main" in source


def test_triage_workflow_only_checks_out_trusted_main():
    source = WORKFLOW.read_text(encoding="utf-8")
    assert "ref: main" in source
    assert "github.event.pull_request.head.ref" not in source
    assert "github.event.pull_request.head.sha" not in source
    assert "github.event.workflow_run.head_branch" in source
    assert "pytest" not in source
    assert "pip install" not in source
