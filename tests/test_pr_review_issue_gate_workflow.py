from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "dreamco-pr-review-issue-gate.yml"


def test_pr_review_job_only_runs_for_pull_request_target_events():
    text = WORKFLOW.read_text(encoding="utf-8")
    job = text.split("  review-and-triage:", 1)[1].split("\n  manual-auditor-health:", 1)[0]
    assert "if: github.event_name == 'pull_request_target'" in job


def test_manual_auditor_health_job_only_runs_for_workflow_dispatch():
    text = WORKFLOW.read_text(encoding="utf-8")
    job = text.split("  manual-auditor-health:", 1)[1]
    assert "if: github.event_name == 'workflow_dispatch'" in job


def test_concurrency_group_is_unique_for_manual_dispatch():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "github.event.pull_request.number || github.run_id" in text


def test_unconditional_trigger_diagnostic_prevents_zero_job_runs():
    text = WORKFLOW.read_text(encoding="utf-8")
    job = text.split("  workflow-trigger-diagnostic:", 1)[1]
    assert "runs-on: ubuntu-latest" in job
    assert "Record the event that started this workflow" in job
