from __future__ import annotations

import json
from email.message import Message
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError

import pytest

from tools.buddy_pr_triage import (
    GitHubApiError,
    api_get,
    build_report,
    classify_pull_request,
    redact_label,
    render_markdown,
    summarize_check_runs,
    uninspected_record,
    write_report,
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
    synthetic_token = "".join(chr(code) for code in (103, 104, 112, 95)) + "A" * 36
    assert "token=[[REDACTED]]" in redact_label("token=" + synthetic_token)


def test_rate_limit_marks_remaining_prs_incomplete_without_passing_them():
    rows = [_pr(number=42), _pr(number=43)]
    record = uninspected_record(rows[1], "d" * 40, "rate_limit_budget_exhausted")
    report = build_report(
        rows,
        [{"number": 42, "status": "INSPECTION_INCOMPLETE"}, record],
        repository="DreamCo-Technologies/Dreamcobots",
        main_sha="d" * 40,
    )
    assert report["status_counts"] == {"INSPECTION_INCOMPLETE": 2}
    assert report["pull_requests_inspected"] == 2
    assert record["rate_limited"] is True
    assert record["inspection_error"] == "rate_limit_budget_exhausted"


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

def test_api_get_retries_short_github_rate_limit_with_bounded_delay():
    calls = []
    delays = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b'[{"number": 7}]'

    def opener(request, timeout):
        calls.append((request.full_url, timeout))
        if len(calls) == 1:
            headers = Message()
            headers["X-RateLimit-Remaining"] = "0"
            headers["Retry-After"] = "1"
            raise HTTPError(
                request.full_url,
                403,
                "rate limited",
                headers,
                BytesIO(b'{"message":"API rate limit exceeded"}'),
            )
        return Response()

    result = api_get(
        "DreamCo-Technologies/Dreamcobots",
        "/pulls",
        "test-token",
        opener=opener,
        sleep=delays.append,
    )

    assert result == [{"number": 7}]
    assert len(calls) == 2
    assert delays == [1.0]


def test_api_get_fails_closed_when_rate_limit_retry_window_is_too_long():
    calls = []

    def opener(request, timeout):
        calls.append(request.full_url)
        headers = Message()
        headers["X-RateLimit-Remaining"] = "0"
        headers["Retry-After"] = "120"
        raise HTTPError(
            request.full_url,
            403,
            "rate limited",
            headers,
            BytesIO(b'{"message":"API rate limit exceeded"}'),
        )

    with pytest.raises(GitHubApiError, match="2-second bounded budget") as caught:
        api_get(
            "DreamCo-Technologies/Dreamcobots",
            "/pulls",
            "test-token",
            opener=opener,
            sleep=lambda _delay: pytest.fail("long retry must not sleep"),
        )

    assert caught.value.rate_limited is True
    assert len(calls) == 1


def test_api_get_does_not_retry_ordinary_permission_denial():
    calls = []

    def opener(request, timeout):
        calls.append(request.full_url)
        headers = Message()
        raise HTTPError(
            request.full_url,
            403,
            "forbidden",
            headers,
            BytesIO(b'{"message":"Resource not accessible by integration"}'),
        )

    with pytest.raises(GitHubApiError) as caught:
        api_get(
            "DreamCo-Technologies/Dreamcobots",
            "/pulls",
            "test-token",
            opener=opener,
            sleep=lambda _delay: pytest.fail("permission errors must not retry"),
        )

    assert caught.value.rate_limited is False
    assert len(calls) == 1

