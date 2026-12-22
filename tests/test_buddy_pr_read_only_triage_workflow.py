from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "buddy-pr-read-only-triage.yml"


def test_read_only_pr_triage_uses_pr_schedule_and_manual_triggers_only():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "  pull_request:" in text
    assert "  schedule:" in text
    assert "  workflow_dispatch:" in text
    assert "workflow_run:" not in text


def test_read_only_pr_triage_remains_read_only():
    text = WORKFLOW.read_text(encoding="utf-8")
    permissions = text.split("permissions:", 1)[1].split("jobs:", 1)[0]
    assert "contents: read" in permissions
    assert "pull-requests: read" in permissions
    assert "checks: read" in permissions
    assert "statuses: read" in permissions
    assert "issues: write" not in permissions


def test_read_only_triage_keeps_bounded_pr_inspection():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "LIMIT=25" in text
    assert "buddy_pr_triage.py --limit" in text
    assert "persist-credentials: false" in text
