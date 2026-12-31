import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "dreamco-pr-review-issue-gate.yml"


def test_pr_review_job_runs_for_pull_request_events_not_pull_request_target():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "  pull_request:" in text
    assert "pull_request_target:" not in text
    job = text.split("  review-and-triage:", 1)[1].split(
        "\n  manual-auditor-health:", 1
    )[0]
    assert "if: github.event_name == 'pull_request'" in job


def test_pr_review_job_uses_trusted_default_branch_and_never_checks_out_pr_head():
    text = WORKFLOW.read_text(encoding="utf-8")
    job = text.split("  review-and-triage:", 1)[1].split(
        "\n  manual-auditor-health:", 1
    )[0]
    assert "ref: ${{ github.event.repository.default_branch }}" in job
    assert "persist-credentials: false" in job
    # The PR is fetched as a git object and compared as data; its files never reach the workspace.
    assert "refs/pull/${PR_NUMBER}/merge" in job
    assert "git diff --no-ext-diff --no-textconv" in job
    assert not re.search(r"git (checkout|switch|merge|reset|worktree|restore)", job)
    assert "EXPECTED_HEAD_SHA: ${{ github.event.pull_request.head.sha }}" in job
    assert "EXPECTED_MERGE_SHA: ${{ github.sha }}" in job
    assert "ref: ${{ github.event.pull_request.head.sha }}" not in job
    assert "ref: ${{ github.sha }}" not in job
    assert '[[ "${parents[2]}" == "$EXPECTED_HEAD_SHA" ]]' in job


def test_write_operations_are_limited_to_same_repository_prs():
    text = WORKFLOW.read_text(encoding="utf-8")
    step = text.split(
        "      - name: Update PR audit comment and deduplicated remediation issue", 1
    )[1]
    step = step.split("      - name: Enforce fail-closed result", 1)[0]
    assert (
        "if: github.event.pull_request.head.repo.full_name == github.repository" in step
    )


def test_all_external_actions_are_pinned_to_full_commit_shas():
    text = WORKFLOW.read_text(encoding="utf-8")
    uses = re.findall(r"^\s*uses:\s+([^\s#]+)", text, flags=re.MULTILINE)
    assert uses
    assert all(re.search(r"@[0-9a-f]{40}$", action) for action in uses)


def test_manual_auditor_health_job_only_runs_for_workflow_dispatch():
    text = WORKFLOW.read_text(encoding="utf-8")
    job = text.split("  manual-auditor-health:", 1)[1]
    assert "if: github.event_name == 'workflow_dispatch'" in job


def test_concurrency_group_is_unique_for_manual_dispatch():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "github.event.pull_request.number || github.run_id" in text


def test_reporting_sync_failure_is_visible_without_weakening_audit_gate():
    text = WORKFLOW.read_text(encoding="utf-8")
    report_step = text.split(
        "      - name: Update PR audit comment and deduplicated remediation issue", 1
    )[1].split("      - name: Summarize PR audit result", 1)[0]
    summary_step = text.split("      - name: Summarize PR audit result", 1)[1].split(
        "      - name: Enforce fail-closed result", 1
    )[0]
    assert "id: report_sync" in report_step
    assert "continue-on-error: true" not in report_step
    assert "REPORT_SYNC_OUTCOME: ${{ steps.report_sync.outcome }}" in summary_step
    assert "visible PR comment or remediation issue may be stale" in summary_step


def test_reporting_failure_does_not_bypass_fail_closed_audit_gate():
    text = WORKFLOW.read_text(encoding="utf-8")
    step = text.split(
        "      - name: Update PR audit comment and deduplicated remediation issue", 1
    )[1]
    step = step.split("      - name: Summarize PR audit result", 1)[0]
    assert "continue-on-error: true" not in step
    assert "      - name: Summarize PR audit result" in text
    assert "if: steps.audit.outputs.audit_exit_code != '0'" in text
