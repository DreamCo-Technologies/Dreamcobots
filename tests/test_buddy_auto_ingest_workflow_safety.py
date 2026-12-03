from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_auto_ingest_never_pushes_generated_changes_directly_to_main():
    workflow = (ROOT / ".github/workflows/dreamco_auto_ingest_and_mastery.yml").read_text(encoding="utf-8")
    assert "pull-requests: write" in workflow
    assert "persist-credentials: false" in workflow
    assert "Open an evidence update PR (never push generated evidence to main)" in workflow
    assert "gh pr create" in workflow
    assert 'git switch -c "$BRANCH"' in workflow
    assert "git push origin HEAD:" not in workflow
    assert "Router baseline is NOT_CERTIFIED" in workflow
    assert "neural_weights_updated" in workflow
    assert "BLOCKED_BRANCH_PUSH_PERMISSION" in workflow
    assert "BLOCKED_PULL_REQUEST_CREATION_PERMISSION" in workflow
    assert "pr-creation-status.json" in workflow
    assert "main_modified" in workflow


def test_auto_ingest_main_job_is_not_suppressed_by_repository_name_case():
    workflow = (ROOT / ".github/workflows/dreamco_auto_ingest_and_mastery.yml").read_text(encoding="utf-8")
    job = workflow.split("jobs:", 1)[1].split("steps:", 1)[0]
    assert "intake-plan-and-verify:" in job
    assert "runs-on: ubuntu-latest" in job
    assert "if: github.repository" not in job


def test_auto_ingest_pr_trigger_does_not_run_the_writeback_step():
    workflow = (ROOT / ".github/workflows/dreamco_auto_ingest_and_mastery.yml").read_text(encoding="utf-8")
    triggers = workflow.split("permissions:", 1)[0]
    assert "  pull_request:" not in triggers
    step = workflow.split("Open an evidence update PR (never push generated evidence to main)", 1)[1]
    condition = step.splitlines()[1].strip()
    assert "github.event_name == 'push'" in condition
    assert "workflow_dispatch" in condition
    assert "pull_request" not in condition
