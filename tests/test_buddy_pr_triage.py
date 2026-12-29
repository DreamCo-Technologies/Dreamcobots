from __future__ import annotations

import json
from pathlib import Path

from tools.buddy_pr_triage import (
    build_report, classify_pull_request, redact_label, render_markdown,
    summarize_check_runs, write_report,
)


def _pr(**overrides):
    row = {
        "number": 42, "title": "Fix failing repository tests",
        "html_url": "https://github.com/DreamCo-Technologies/Dreamcobots/pull/42",
        "head": {"ref": "fix/tests", "sha": "a" * 40},
        "base": {"ref": "main", "sha": "b" * 40},
        "mergeable": True, "mergeable_state": "clean",
        "updated_at": "2026-12-17T00:00:00Z",
    }
    row.update(overrides)
    return row


def test_check_summary_distinguishes_failed_pending_skipped_and_success():
    summary = summarize_check_runs([
        {"name": "unit", "status": "completed", "conclusion": "success"},
        {"name": "lint", "status": "completed", "conclusion": "failure"},
        {"name": "integration", "status": "in_progress", "conclusion": None},
        {"name": "docs", "status": "completed", "conclusion": "skipped"},
    ])
    assert summary["successful_count"] == 1
    assert summary["failed_count"] == 1
    assert summary["pending_count"] == 1
    assert summary["skipped_or_neutral_count"] == 1


def test_truncated_check_run_page_is_incomplete():
    summary = summarize_check_runs([{"name": "unit", "status": "completed", "conclusion": "success"}], 101)
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert classify_pull_request(_pr(), summary, comparison) == "INSPECTION_INCOMPLETE"


def test_legacy_commit_status_failures_and_pending_are_included():
    failed = summarize_check_runs([], 0, {"state": "failure", "total_count": 1,
        "statuses": [{"context": "legacy-integration", "state": "failure"}]})
    pending = summarize_check_runs([], 0, {"state": "pending", "total_count": 1,
        "statuses": [{"context": "legacy-deploy", "state": "pending"}]})
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert classify_pull_request(_pr(), failed, comparison) == "FAILED_CHECKS"
    assert classify_pull_request(_pr(), pending, comparison) == "PENDING_CHECKS"


def test_unknown_mergeability_is_not_treated_as_review_complete():
    summary = summarize_check_runs([{"name": "unit", "status": "completed", "conclusion": "success"}])
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert classify_pull_request(_pr(mergeable_state="blocked"), summary, comparison) == "MERGEABILITY_NOT_CONFIRMED"


def test_pending_checks_are_never_classified_as_ready():
    summary = summarize_check_runs([
        {"name": "unit", "status": "completed", "conclusion": "success"},
        {"name": "integration", "status": "queued", "conclusion": None},
    ])
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert classify_pull_request(_pr(), summary, comparison) == "PENDING_CHECKS"


def test_behind_main_is_reported_even_when_checks_pass():
    summary = summarize_check_runs([{"name": "unit", "status": "completed", "conclusion": "success"}])
    comparison = {"behind_by": 4, "ahead_by": 2, "status": "diverged"}
    assert classify_pull_request(_pr(), summary, comparison) == "BEHIND_MAIN"


def test_failed_checks_are_distinct_from_pending_and_never_called_root_cause():
    summary = summarize_check_runs([{"name": "unit", "status": "completed", "conclusion": "failure"}])
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert classify_pull_request(_pr(), summary, comparison) == "FAILED_CHECKS"


def test_skipped_and_neutral_checks_are_not_passes():
    summary = summarize_check_runs([
        {"name": "unit", "status": "completed", "conclusion": "success"},
        {"name": "optional", "status": "completed", "conclusion": "neutral"},
    ])
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert classify_pull_request(_pr(), summary, comparison) == "SKIPPED_OR_NEUTRAL_CHECKS"


def test_non_main_base_and_missing_checks_remain_blocked():
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    empty = summarize_check_runs([])
    assert classify_pull_request(_pr(base={"ref": "release", "sha": "c" * 40}), empty, comparison) == "NON_MAIN_BASE"
    assert classify_pull_request(_pr(), empty, comparison) == "NO_CHECK_RUNS"


def test_dirty_merge_state_and_incomplete_inspection_are_not_ready():
    summary = summarize_check_runs([{"name": "unit", "status": "completed", "conclusion": "success"}])
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert classify_pull_request(_pr(mergeable_state="dirty"), summary, comparison) == "MERGE_CONFLICT"
    assert classify_pull_request(_pr(), summary, None) == "INSPECTION_INCOMPLETE"
    assert classify_pull_request(_pr(), summary, comparison, inspection_error="API unavailable") == "INSPECTION_INCOMPLETE"


def test_redaction_and_report_truth_boundary():
    report = build_report(
        [_pr()],
        [{
            "number": 42, "status": "FAILED_CHECKS", "base_ref": "main",
            "check_summary": summarize_check_runs([{"name": "test", "status": "completed", "conclusion": "failure"}]),
            "comparison": {"behind_by": 0},
        }],
        repository="DreamCo-Technologies/Dreamcobots", main_sha="d" * 40,
        generated_at="2026-12-17T00:00:00Z",
    )
    markdown = render_markdown(report)
    assert report["read_only"] is True
    assert report["pr_code_executed"] is False
    assert report["merges_performed"] is False
    assert "failed check is not a diagnosed root cause" in report["truth_boundary"]
    assert "FAILED_CHECKS" in markdown
    assert "token=[REDACTED]" in redact_label("token=ghp_123456789012345678901234567890")


def test_reports_are_written_as_json_and_markdown(tmp_path):
    report = build_report(
        [_pr()], [{"number": 42, "status": "NO_CHECK_RUNS", "base_ref": "main"}],
        repository="DreamCo-Technologies/Dreamcobots", main_sha="d" * 40,
        generated_at="2026-12-17T00:00:00Z",
    )
    json_path, markdown_path = write_report(report, tmp_path)
    assert json.loads(json_path.read_text(encoding="utf-8"))["pull_requests_inspected"] == 1
    assert "Buddy Read-Only Pull Request Triage" in markdown_path.read_text(encoding="utf-8")


def test_successful_legacy_commit_status_counts_as_a_check():
    summary = summarize_check_runs([], 0, {"state": "success", "total_count": 1,
        "statuses": [{"context": "legacy-integration", "state": "success"}]})
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert summary["total"] == 1
    assert summary["successful_count"] == 1
    assert classify_pull_request(_pr(), summary, comparison) == "CHECKS_COMPLETE_REVIEW_REQUIRED"


def test_missing_or_unconfirmed_mergeability_is_blocked():
    summary = summarize_check_runs([{"name": "unit", "status": "completed", "conclusion": "success"}])
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert classify_pull_request(_pr(mergeable=None), summary, comparison) == "MERGEABILITY_NOT_CONFIRMED"
    assert classify_pull_request(_pr(mergeable=True, mergeable_state=None), summary, comparison) == "MERGEABILITY_NOT_CONFIRMED"


def test_workflow_run_successes_do_not_leave_the_workflow_with_zero_jobs():
    workflow = Path(".github/workflows/buddy-pr-read-only-triage.yml").read_text(encoding="utf-8")
    triage_start = workflow.index("  triage:")
    steps_start = workflow.index("    steps:", triage_start)
    job_header = workflow[triage_start:steps_start]
    assert "if: github.repository == 'DreamCo-Technologies/Dreamcobots'" in job_header
    assert "workflow_run.conclusion" not in job_header
    assert "Skip successful or self-triggered workflow completion" in workflow
    assert "github.event.workflow_run.conclusion != 'failure'" in workflow
    assert "Buddy Read-Only Pull Request Triage" in workflow
    assert "DreamCo PR Review and MR Issue Gate" in workflow


def test_rate_limit_retry_is_bounded_and_ignores_other_403s():
    from tools.buddy_pr_triage import is_primary_rate_limit, rate_limit_wait_seconds
    assert is_primary_rate_limit(403, "API rate limit exceeded for installation")
    assert is_primary_rate_limit(429, "too many requests")
    assert is_primary_rate_limit(403, "You have exceeded a secondary rate limit")
    assert not is_primary_rate_limit(403, "Resource not accessible by integration")
    assert not is_primary_rate_limit(404, "API rate limit exceeded")
    assert rate_limit_wait_seconds({"Retry-After": "12"}, now=1000.0) == 12
    assert rate_limit_wait_seconds({"Retry-After": "120"}, now=1000.0) is None
    assert rate_limit_wait_seconds({"X-RateLimit-Reset": "1030"}, now=1000.0) == 30
    assert rate_limit_wait_seconds({"X-RateLimit-Reset": "5000"}, now=1000.0) is None
    assert rate_limit_wait_seconds(None, now=1000.0) is None


def test_upstream_failure_fanout_shares_one_open_pr_triage_group():
    workflow = Path(".github/workflows/buddy-pr-read-only-triage.yml").read_text(encoding="utf-8")
    concurrency = workflow.split("concurrency:", 1)[1].split("permissions:", 1)[0]
    assert "buddy-pr-read-only-triage-open-prs" in concurrency
    assert "github.event.workflow_run.id" not in concurrency
    assert "buddy-pr-read-only-triage-pr-{0}" in concurrency
    assert "cancel-in-progress: true" in concurrency


def test_incident_triage_does_not_page_every_comment_or_fan_out_per_run():
    workflow = Path(".github/workflows/dreamco-ci-incident-triage.yml").read_text(encoding="utf-8")
    assert "github.paginate" not in workflow
    assert "dreamco-ci-incident-${{ github.event.workflow_run.name || inputs.run_id || github.run_id }}" in workflow
    assert "github.event.workflow_run.id ||" not in workflow
    assert "per_page: 100, page: 1" in workflow
    assert 'rel="last"' in workflow


def test_healer_does_not_fail_automatic_runs_when_repair_token_is_absent():
    workflow = Path(".github/workflows/buddy-autonomous-pr-healer.yml").read_text(encoding="utf-8")
    assert "secrets.BUDDY_HEALER_TOKEN != ''" in workflow
    assert "github.event.check_suite.head_branch &&" in workflow
    assert "github.event_name == 'workflow_dispatch' ||" in workflow
    assert "Configure BUDDY_HEALER_TOKEN" in workflow
    assert "head_branch != 'main'" in workflow
