from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from tools.buddy_pr_triage import (
    GitHubApiError,
    GitHubRateLimitError,
    api_get,
    build_report,
    classify_pull_request,
    inspect_inventory,
    load_pull_requests,
    redact_label,
    render_markdown,
    summarize_check_runs,
    write_report,
)


def _pr(**overrides):
    row = {
        "number": 42,
        "title": "Fix failing repository tests",
        "html_url": "https://github.com/DreamCo-Technologies/Dreamcobots/pull/42",
        "head": {"ref": "fix/tests", "sha": "a" * 40},
        "base": {"ref": "main", "sha": "b" * 40},
        "mergeable": True,
        "mergeable_state": "clean",
        "updated_at": "2026-12-17T00:00:00Z",
    }
    row.update(overrides)
    return row


def test_check_summary_distinguishes_failed_pending_skipped_and_success():
    summary = summarize_check_runs(
        [
            {"name": "unit", "status": "completed", "conclusion": "success"},
            {"name": "lint", "status": "completed", "conclusion": "failure"},
            {"name": "integration", "status": "in_progress", "conclusion": None},
            {"name": "docs", "status": "completed", "conclusion": "skipped"},
        ]
    )
    assert summary["successful_count"] == 1
    assert summary["failed_count"] == 1
    assert summary["pending_count"] == 1
    assert summary["skipped_or_neutral_count"] == 1


def test_truncated_check_run_page_is_incomplete():
    summary = summarize_check_runs(
        [{"name": "unit", "status": "completed", "conclusion": "success"}], 101
    )
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert classify_pull_request(_pr(), summary, comparison) == "INSPECTION_INCOMPLETE"


def test_legacy_commit_status_failures_and_pending_are_included():
    failed = summarize_check_runs(
        [],
        0,
        {
            "state": "failure",
            "total_count": 1,
            "statuses": [{"context": "legacy-integration", "state": "failure"}],
        },
    )
    pending = summarize_check_runs(
        [],
        0,
        {
            "state": "pending",
            "total_count": 1,
            "statuses": [{"context": "legacy-deploy", "state": "pending"}],
        },
    )
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert classify_pull_request(_pr(), failed, comparison) == "FAILED_CHECKS"
    assert classify_pull_request(_pr(), pending, comparison) == "PENDING_CHECKS"


def test_unknown_mergeability_is_not_treated_as_review_complete():
    summary = summarize_check_runs(
        [{"name": "unit", "status": "completed", "conclusion": "success"}]
    )
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert (
        classify_pull_request(_pr(mergeable_state="blocked"), summary, comparison)
        == "MERGEABILITY_NOT_CONFIRMED"
    )


def test_pending_checks_are_never_classified_as_ready():
    summary = summarize_check_runs(
        [
            {"name": "unit", "status": "completed", "conclusion": "success"},
            {"name": "integration", "status": "queued", "conclusion": None},
        ]
    )
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert classify_pull_request(_pr(), summary, comparison) == "PENDING_CHECKS"


def test_behind_main_is_reported_even_when_checks_pass():
    summary = summarize_check_runs(
        [{"name": "unit", "status": "completed", "conclusion": "success"}]
    )
    comparison = {"behind_by": 4, "ahead_by": 2, "status": "diverged"}
    assert classify_pull_request(_pr(), summary, comparison) == "BEHIND_MAIN"


def test_failed_checks_are_distinct_from_pending_and_never_called_root_cause():
    summary = summarize_check_runs(
        [{"name": "unit", "status": "completed", "conclusion": "failure"}]
    )
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert classify_pull_request(_pr(), summary, comparison) == "FAILED_CHECKS"


def test_skipped_and_neutral_checks_are_not_passes():
    summary = summarize_check_runs(
        [
            {"name": "unit", "status": "completed", "conclusion": "success"},
            {"name": "optional", "status": "completed", "conclusion": "neutral"},
        ]
    )
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert (
        classify_pull_request(_pr(), summary, comparison) == "SKIPPED_OR_NEUTRAL_CHECKS"
    )


def test_non_main_base_and_missing_checks_remain_blocked():
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    empty = summarize_check_runs([])
    assert (
        classify_pull_request(
            _pr(base={"ref": "release", "sha": "c" * 40}), empty, comparison
        )
        == "NON_MAIN_BASE"
    )
    assert classify_pull_request(_pr(), empty, comparison) == "NO_CHECK_RUNS"


def test_dirty_merge_state_and_incomplete_inspection_are_not_ready():
    summary = summarize_check_runs(
        [{"name": "unit", "status": "completed", "conclusion": "success"}]
    )
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert (
        classify_pull_request(_pr(mergeable_state="dirty"), summary, comparison)
        == "MERGE_CONFLICT"
    )
    assert classify_pull_request(_pr(), summary, None) == "INSPECTION_INCOMPLETE"
    assert (
        classify_pull_request(
            _pr(), summary, comparison, inspection_error="API unavailable"
        )
        == "INSPECTION_INCOMPLETE"
    )


def test_redaction_and_report_truth_boundary():
    report = build_report(
        [_pr()],
        [
            {
                "number": 42,
                "status": "FAILED_CHECKS",
                "base_ref": "main",
                "check_summary": summarize_check_runs(
                    [{"name": "test", "status": "completed", "conclusion": "failure"}]
                ),
                "comparison": {"behind_by": 0},
            }
        ],
        repository="DreamCo-Technologies/Dreamcobots",
        main_sha="d" * 40,
        generated_at="2026-12-17T00:00:00Z",
    )
    markdown = render_markdown(report)
    assert report["read_only"] is True
    assert report["pr_code_executed"] is False
    assert report["merges_performed"] is False
    assert "failed check is not a diagnosed root cause" in report["truth_boundary"]
    assert "FAILED_CHECKS" in markdown
    fake_token = "ghp_" + ("1234567890" * 3)
    assert "token=[REDACTED]" in redact_label(f"token={fake_token}")


def test_reports_are_written_as_json_and_markdown(tmp_path):
    report = build_report(
        [_pr()],
        [{"number": 42, "status": "NO_CHECK_RUNS", "base_ref": "main"}],
        repository="DreamCo-Technologies/Dreamcobots",
        main_sha="d" * 40,
        generated_at="2026-12-17T00:00:00Z",
    )
    json_path, markdown_path = write_report(report, tmp_path)
    assert (
        json.loads(json_path.read_text(encoding="utf-8"))["pull_requests_inspected"]
        == 1
    )
    assert "Buddy Read-Only Pull Request Triage" in markdown_path.read_text(
        encoding="utf-8"
    )


def test_successful_legacy_commit_status_counts_as_a_check():
    summary = summarize_check_runs(
        [],
        0,
        {
            "state": "success",
            "total_count": 1,
            "statuses": [{"context": "legacy-integration", "state": "success"}],
        },
    )
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert summary["total"] == 1
    assert summary["successful_count"] == 1
    assert (
        classify_pull_request(_pr(), summary, comparison)
        == "CHECKS_COMPLETE_REVIEW_REQUIRED"
    )


def test_missing_or_unconfirmed_mergeability_is_blocked():
    summary = summarize_check_runs(
        [{"name": "unit", "status": "completed", "conclusion": "success"}]
    )
    comparison = {"behind_by": 0, "ahead_by": 1, "status": "ahead"}
    assert (
        classify_pull_request(_pr(mergeable=None), summary, comparison)
        == "MERGEABILITY_NOT_CONFIRMED"
    )
    assert (
        classify_pull_request(
            _pr(mergeable=True, mergeable_state=None), summary, comparison
        )
        == "MERGEABILITY_NOT_CONFIRMED"
    )


def test_unassociated_workflow_runs_skip_checkout_and_python_setup():
    workflow_path = Path(".github/workflows/buddy-pr-read-only-triage.yml")
    workflow = workflow_path.read_text(encoding="utf-8")
    checkout_start = workflow.index("      - name: Check out trusted main")
    setup_start = workflow.index("      - name: Set up Python", checkout_start)
    checkout_step = workflow[checkout_start:setup_start]
    assert "pull_requests[0].number != null" in checkout_step
    assert "cancel-in-progress: true" in workflow
    assert "branches-ignore: [main]" in workflow
    assert (
        "github.event.pull_request.number || github.event.workflow_run.pull_requests[0].number"
        in workflow
    )
    assert "github.event.workflow_run.conclusion || github.event_name" in workflow


def test_workflow_run_successes_do_not_leave_the_workflow_with_zero_jobs():
    workflow_path = Path(".github/workflows/buddy-pr-read-only-triage.yml")
    workflow = workflow_path.read_text(encoding="utf-8")
    triage_start = workflow.index("  triage:")
    steps_start = workflow.index("    steps:", triage_start)
    job_header = workflow[triage_start:steps_start]
    assert "if: github.repository == 'DreamCo-Technologies/Dreamcobots'" in job_header
    assert "workflow_run.conclusion" not in job_header
    assert (
        "Skip successful, self-triggered, or unassociated workflow completion"
        in workflow
    )
    assert "!github.event.workflow_run.pull_requests[0].number" in workflow
    assert "github.event.workflow_run.conclusion != 'failure'" in workflow
    assert "Buddy Read-Only Pull Request Triage" in workflow
    assert "DreamCo PR Review and MR Issue Gate" not in workflow


def test_event_associated_pr_mode_uses_one_exact_lookup_instead_of_full_inventory():
    expected = {"number": 73, "state": "open"}
    with patch("tools.buddy_pr_triage.api_get", return_value=expected) as api:
        result = load_pull_requests("DreamCo-Technologies/Dreamcobots", "token", 50, 73)
    assert result == [expected]
    api.assert_called_once_with(
        "DreamCo-Technologies/Dreamcobots", "/pulls/73", "token"
    )


def test_repository_inventory_mode_remains_bounded_for_scheduled_scans():
    rows = [{"number": number} for number in range(1, 6)]
    with patch("tools.buddy_pr_triage.api_get", return_value=rows) as api:
        result = load_pull_requests("DreamCo-Technologies/Dreamcobots", "token", 2)
    assert result == rows[:2]
    api.assert_called_once_with(
        "DreamCo-Technologies/Dreamcobots",
        "/pulls?state=open&per_page=100&sort=updated&direction=desc",
        "token",
    )


def test_api_get_retries_once_after_a_bounded_rate_limit_reset():
    rate_limit = HTTPError(
        "https://api.github.com",
        403,
        "Forbidden",
        {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "102"},
        BytesIO(b'{"message":"API rate limit exceeded"}'),
    )
    response = BytesIO(b'{"ok": true}')
    with (
        patch(
            "tools.buddy_pr_triage.urlopen", side_effect=[rate_limit, response]
        ) as request,
        patch("tools.buddy_pr_triage.time.time", return_value=100),
        patch("tools.buddy_pr_triage.time.sleep") as sleep,
    ):
        assert api_get(
            "DreamCo-Technologies/Dreamcobots", "/pulls/42", "test-token"
        ) == {"ok": True}
    sleep.assert_called_once_with(3)
    assert request.call_count == 2


def test_api_get_fails_closed_when_rate_limit_reset_exceeds_wait_budget():
    rate_limit = HTTPError(
        "https://api.github.com",
        403,
        "Forbidden",
        {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "5000"},
        BytesIO(b'{"message":"API rate limit exceeded"}'),
    )
    with (
        patch("tools.buddy_pr_triage.urlopen", side_effect=rate_limit),
        patch("tools.buddy_pr_triage.time.time", return_value=100),
        patch("tools.buddy_pr_triage.time.sleep") as sleep,
    ):
        try:
            api_get("DreamCo-Technologies/Dreamcobots", "/pulls/42", "test-token")
        except GitHubRateLimitError:
            pass
        else:
            raise AssertionError(
                "long rate-limit reset must remain an explicit inspection failure"
            )
    sleep.assert_not_called()


def test_inventory_stops_after_rate_limit_and_preserves_prior_observations():
    rows = [_pr(number=1), _pr(number=2), _pr(number=3)]
    first = {"number": 1, "status": "FAILED_CHECKS"}
    with patch(
        "tools.buddy_pr_triage.inspect_pull_request",
        side_effect=[first, GitHubRateLimitError("quota exhausted")],
    ) as inspect:
        records, reason = inspect_inventory(
            rows, "DreamCo-Technologies/Dreamcobots", "token", "a" * 40, "main"
        )
    assert records == [first]
    assert reason == "GITHUB_API_RATE_LIMIT"
    assert inspect.call_count == 2


def test_inventory_completes_without_rate_limit():
    rows = [_pr(number=1), _pr(number=2)]
    expected = [{"number": 1}, {"number": 2}]
    with patch("tools.buddy_pr_triage.inspect_pull_request", side_effect=expected):
        records, reason = inspect_inventory(
            rows, "DreamCo-Technologies/Dreamcobots", "token", "a" * 40, "main"
        )
    assert records == expected
    assert reason is None


def test_headerless_rate_limit_never_issues_a_blind_retry():
    error = HTTPError(
        "https://api.github.com",
        403,
        "Forbidden",
        {},
        BytesIO(b'{"message":"API rate limit exceeded"}'),
    )
    with (
        patch("tools.buddy_pr_triage.urlopen", side_effect=error) as request,
        patch("tools.buddy_pr_triage.time.time", return_value=100),
        patch("tools.buddy_pr_triage.time.sleep") as sleep,
    ):
        try:
            api_get("DreamCo-Technologies/Dreamcobots", "/pulls/42", "synthetic")
        except GitHubRateLimitError as exc:
            assert exc.evidence["retry_delay_seconds"] == 60
            assert exc.evidence["retry_schedule_source"] == "conservative_backoff"
        else:
            raise AssertionError("exhausted quota must fail closed")
    request.assert_called_once()
    sleep.assert_not_called()


def test_quota_report_exists_even_if_initial_main_lookup_failed(tmp_path, monkeypatch):
    from tools.buddy_pr_triage import main

    evidence = {"retry_at": "2026-12-28T05:00:00+00:00", "remaining": 0}
    monkeypatch.setenv("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots")
    monkeypatch.setenv("GH_TOKEN", "synthetic")
    monkeypatch.setattr("sys.argv", ["triage", "--output-dir", str(tmp_path)])
    with patch(
        "tools.buddy_pr_triage.api_get",
        side_effect=GitHubRateLimitError("quota", evidence),
    ) as api:
        assert main() == 2
    api.assert_called_once()
    report = json.loads((tmp_path / "buddy_pr_triage.json").read_text())
    assert report["main_sha"] is None
    assert report["inspection_complete"] is False
    assert report["repository_wide_complete"] is False
    assert report["quota_evidence"] == evidence
    assert report["inspection_stop_reason"] == "GITHUB_API_RATE_LIMIT"


def test_inventory_retains_retry_at_from_midscan_quota_error():
    rows = [_pr(number=1), _pr(number=2), _pr(number=3)]
    evidence = {"retry_at": "2026-12-28T05:00:00+00:00", "remaining": 0}
    quota = {}
    with patch(
        "tools.buddy_pr_triage.inspect_pull_request",
        side_effect=[
            {"number": 1, "status": "FAILED_CHECKS"},
            GitHubRateLimitError("quota", evidence),
        ],
    ) as inspect:
        records, reason = inspect_inventory(
            rows,
            "DreamCo-Technologies/Dreamcobots",
            "synthetic",
            "a" * 40,
            "main",
            quota_evidence=quota,
        )
    assert len(records) == 1 and inspect.call_count == 2
    assert reason == "GITHUB_API_RATE_LIMIT"
    assert quota == evidence


def test_pr_inspection_compares_pinned_main_sha_not_moving_branch():
    from tools.buddy_pr_triage import inspect_pull_request

    with patch(
        "tools.buddy_pr_triage.api_get",
        side_effect=[
            {
                "total_count": 1,
                "check_runs": [
                    {"name": "unit", "status": "completed", "conclusion": "success"}
                ],
            },
            {"total_count": 0, "statuses": []},
            {"behind_by": 0, "ahead_by": 1},
        ],
    ) as api:
        row = inspect_pull_request(
            _pr(), "DreamCo-Technologies/Dreamcobots", "synthetic", "b" * 40
        )
    assert "/compare/" + "b" * 40 + "..." + "a" * 40 in api.call_args_list[-1].args
    assert row["status"] == "CHECKS_COMPLETE_REVIEW_REQUIRED"


def test_ordinary_http_403_is_not_misclassified_as_rate_limited():
    error = HTTPError(
        "https://api.github.com",
        403,
        "Forbidden",
        {"X-RateLimit-Remaining": "20"},
        BytesIO(b'{"message":"forbidden"}'),
    )
    with patch("tools.buddy_pr_triage.urlopen", side_effect=error) as request:
        try:
            api_get("DreamCo-Technologies/Dreamcobots", "/pulls/42", "test-token")
        except GitHubApiError as exc:
            assert not isinstance(exc, GitHubRateLimitError)
        else:
            raise AssertionError("403 must fail closed")
    assert request.call_count == 1
