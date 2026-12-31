from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import pytest

from tools.buddy_pr_triage import (
    GitHubRateLimitError,
    api_get,
    build_report,
    classify_pull_request,
    event_targets,
    main,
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
    assert "token=[REDACTED]" in redact_label(
        "token=" + "".join(("gh", "p_", "1234567890" * 3))
    )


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


def test_workflow_run_successes_do_not_leave_the_workflow_with_zero_jobs():
    workflow = Path(".github/workflows/buddy-pr-read-only-triage.yml").read_text(
        encoding="utf-8"
    )
    triage_start = workflow.index("  triage:")
    steps_start = workflow.index("    steps:", triage_start)
    job_header = workflow[triage_start:steps_start]
    assert "if: github.repository == 'DreamCo-Technologies/Dreamcobots'" in job_header
    assert "workflow_run.conclusion" not in job_header
    assert "Skip successful or self-triggered workflow completion" in workflow
    assert "github.event.workflow_run.conclusion != 'failure'" in workflow
    assert "Buddy Read-Only Pull Request Triage" in workflow
    assert "DreamCo PR Review and MR Issue Gate" in workflow


def _invoke_main(tmp_path, monkeypatch, event_name, event, responder):
    event_path = tmp_path / "event.json"
    event_path.write_text(json.dumps(event), encoding="utf-8")
    monkeypatch.setenv("GITHUB_EVENT_NAME", event_name)
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event_path))
    monkeypatch.setenv("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots")
    monkeypatch.setenv("GH_TOKEN", "test-in-memory-authorization")
    monkeypatch.setattr(
        "sys.argv", ["triage", "--output-dir", str(tmp_path / "output")]
    )
    with patch("tools.buddy_pr_triage.api_get", side_effect=responder) as api:
        code = main()
    report = json.loads((tmp_path / "output/buddy_pr_triage.json").read_text())
    return code, report, [call.args[1] for call in api.call_args_list]


def test_pull_request_event_checks_only_associated_exact_head_and_pinned_main(
    tmp_path, monkeypatch
):
    pr = _pr(state="open")

    def respond(repo, path, token):
        paths = {
            "/branches/main": {"commit": {"sha": "d" * 40}},
            "/pulls/42": pr,
            f"/commits/{'a' * 40}/check-runs?per_page=100": {
                "total_count": 1,
                "check_runs": [
                    {"name": "test", "status": "completed", "conclusion": "success"}
                ],
            },
            f"/commits/{'a' * 40}/status?per_page=100": {
                "state": "success",
                "total_count": 0,
                "statuses": [],
            },
            f"/compare/{'d' * 40}...{'a' * 40}": {"ahead_by": 1, "behind_by": 0},
        }
        return paths[path]

    code, report, calls = _invoke_main(
        tmp_path, monkeypatch, "pull_request", {"pull_request": pr}, respond
    )
    assert code == 0
    assert len(calls) == 5
    assert "/pulls/42" in calls
    assert not any("/pulls?state=open" in p for p in calls)
    assert report["coverage_status"] == "COMPLETE_SELECTED_SCOPE"
    assert report["full_open_pr_inventory_claimed"] is False
    assert report["pull_requests"][0]["status"] == "CHECKS_COMPLETE_REVIEW_REQUIRED"


def test_workflow_failure_association_never_falls_back_to_a_repo_wide_scan(
    tmp_path, monkeypatch
):
    code, report, calls = _invoke_main(
        tmp_path,
        monkeypatch,
        "workflow_run",
        {
            "workflow_run": {
                "event": "pull_request",
                "head_branch": "feature",
                "pull_requests": [],
            }
        },
        lambda *args: pytest.fail(
            "must not query GitHub for an unassociated workflow failure"
        ),
    )
    assert code == 2
    assert calls == []
    assert report["coverage_status"] == "INCOMPLETE"
    assert "no confirmed PR association" in report["coverage_blocker"]


def test_main_push_failure_without_pr_association_is_explicitly_not_applicable(
    tmp_path, monkeypatch
):
    code, report, calls = _invoke_main(
        tmp_path,
        monkeypatch,
        "workflow_run",
        {"workflow_run": {"event": "push", "head_branch": "main", "pull_requests": []}},
        lambda *args: pytest.fail("mainline incident is not an associated PR"),
    )
    assert code == 0
    assert not calls
    assert report["coverage_status"] == "NOT_APPLICABLE"
    assert report["coverage_complete"] is False
    assert report["pull_requests_considered"] == 0


def test_stale_event_head_fails_closed_without_check_queries(tmp_path, monkeypatch):
    pr = _pr(state="open")
    newer = _pr(state="open", head={"sha": "e" * 40})

    def respond(repo, path, token):
        return {"/branches/main": {"commit": {"sha": "d" * 40}}, "/pulls/42": newer}[
            path
        ]

    code, report, calls = _invoke_main(
        tmp_path,
        monkeypatch,
        "pull_request",
        {"pull_request": pr},
        respond,
    )
    assert code == 2
    assert calls == ["/branches/main", "/pulls/42"]
    assert report["pull_requests"][0]["status"] == "INSPECTION_INCOMPLETE"


def test_rate_limit_stops_remaining_pr_lookups_and_preserves_blocked_report(
    tmp_path, monkeypatch
):
    prs = [_pr(number=42), _pr(number=43), _pr(number=44)]

    def respond(repo, path, token):
        if path == "/branches/main":
            return {"commit": {"sha": "d" * 40}}
        if path.startswith("/pulls?"):
            return prs
        if "/check-runs?" in path:
            raise GitHubRateLimitError("GitHub API rate limit exhausted")
        raise AssertionError(f"unexpected lookup after exhausted rate: {path}")

    code, report, calls = _invoke_main(tmp_path, monkeypatch, "schedule", {}, respond)
    assert code == 2
    assert len(calls) == 3
    assert report["coverage_status"] == "INCOMPLETE"
    assert report["pull_requests_considered"] == 3
    assert report["status_counts"] == {"INSPECTION_INCOMPLETE": 3}
    assert report["pull_requests_inspected"] == 1
    assert report["pull_requests_inspection_completed"] == 0
    assert report["pull_requests_recorded"] == 3
    assert "rate limit" in report["coverage_blocker"]


def test_http403_installation_rate_limit_is_distinct_from_permission_denial():
    exhausted = HTTPError(
        "https://api.github.com",
        403,
        "Forbidden",
        {"X-RateLimit-Remaining": "0"},
        BytesIO(b'{"message":"API rate limit exceeded for installation."}'),
    )
    with (
        patch("tools.buddy_pr_triage.urlopen", side_effect=exhausted),
        pytest.raises(GitHubRateLimitError, match="inspection remains incomplete"),
    ):
        api_get("DreamCo-Technologies/Dreamcobots", "/branches/main", "test-token")


def test_workflow_run_uses_only_listed_pr_associations(tmp_path):
    event_path = tmp_path / "event.json"
    event_path.write_text(
        json.dumps(
            {
                "workflow_run": {
                    "event": "pull_request",
                    "pull_requests": [_pr(), _pr(number=43)],
                }
            }
        )
    )
    scope, targets = event_targets("workflow_run", str(event_path), "main")
    assert scope == "event_associated_pull_requests"
    assert targets == [
        {"number": 42, "head_sha": "a" * 40},
        {"number": 43, "head_sha": "a" * 40},
    ]


def _merged_failure_event():
    repository = {"full_name": "DreamCo-Technologies/Dreamcobots"}
    return {
        "workflow_run": {
            "id": 123456,
            "event": "pull_request",
            "status": "completed",
            "conclusion": "failure",
            "head_branch": "fix/tests",
            "head_sha": "a" * 40,
            "head_repository": repository,
            "repository": repository,
            "pull_requests": [],
        }
    }


def _merged_pr_metadata():
    repository = {"full_name": "DreamCo-Technologies/Dreamcobots"}
    return _pr(
        state="closed",
        merged=True,
        merged_at="2026-12-30T18:52:20Z",
        merge_commit_sha="c" * 40,
        head={"ref": "fix/tests", "sha": "a" * 40, "repo": repository},
        base={"ref": "main", "sha": "b" * 40, "repo": repository},
    )


def test_late_failed_run_exact_merged_pr_is_not_open_work(tmp_path, monkeypatch):
    pr = _merged_pr_metadata()
    assoc_path = f"/commits/{'a' * 40}/pulls?per_page=100"
    responses = {assoc_path: [pr], "/pulls/42": pr}
    code, report, calls = _invoke_main(
        tmp_path,
        monkeypatch,
        "workflow_run",
        _merged_failure_event(),
        lambda repo, path, token: responses[path],
    )
    assert code == 0
    assert calls == [assoc_path, "/pulls/42"]
    assert report["selection_scope"] == "merged_event_pr_no_open_work"
    assert report["coverage_status"] == "NOT_APPLICABLE"
    assert report["coverage_complete"] is False
    assert report["pull_requests_considered"] == 0
    assert report["pull_requests_inspected"] == 0
    assert report["terminal_event_association"] == {
        "number": 42,
        "head_sha": "a" * 40,
        "merged_head_sha": "a" * 40,
        "merge_commit_sha": "c" * 40,
        "source_run_id": 123456,
        "upstream_conclusion": "failure",
    }
    assert "upstream failure remains" in render_markdown(report)


@pytest.mark.parametrize(
    "problem",
    ["empty", "ambiguous", "capped", "stale", "unmerged", "wrong_repo", "rate_limit"],
)
def test_unproven_late_workflow_association_remains_incomplete(
    tmp_path, monkeypatch, problem
):
    pr = _merged_pr_metadata()
    assoc_path = f"/commits/{'a' * 40}/pulls?per_page=100"

    def respond(repo, path, token):
        if path == assoc_path:
            if problem == "empty":
                return []
            if problem == "ambiguous":
                return [pr, dict(pr, number=43)]
            if problem == "capped":
                return [pr] * 100
            if problem == "rate_limit":
                raise GitHubRateLimitError("GitHub API rate limit exhausted")
            return [pr]
        assert path == "/pulls/42"
        if problem == "stale":
            return dict(pr, head=dict(pr["head"], sha="d" * 40))
        if problem == "unmerged":
            return dict(pr, merged=False, merged_at=None)
        if problem == "wrong_repo":
            return dict(pr, base=dict(pr["base"], repo={"full_name": "other/repo"}))
        raise AssertionError(path)

    code, report, calls = _invoke_main(
        tmp_path, monkeypatch, "workflow_run", _merged_failure_event(), respond
    )
    assert code == 2
    assert report["coverage_status"] == "INCOMPLETE"
    assert report["coverage_complete"] is False
    assert report.get("terminal_event_association") is None
    assert not any(path.startswith("/pulls?") for path in calls)


def test_foreign_or_malformed_event_never_recovers_association(tmp_path, monkeypatch):
    event = _merged_failure_event()
    event["workflow_run"]["head_repository"] = {"full_name": "other/repo"}
    code, report, calls = _invoke_main(
        tmp_path,
        monkeypatch,
        "workflow_run",
        event,
        lambda *args: pytest.fail("must not look up another repository's event"),
    )
    assert code == 2
    assert report["coverage_status"] == "INCOMPLETE"
    assert calls == []


@pytest.mark.parametrize("valid_ancestry", [True, False])
def test_historical_failed_run_requires_verified_ancestry(
    tmp_path, monkeypatch, valid_ancestry
):
    old, final = "a" * 40, "d" * 40
    pr = _merged_pr_metadata()
    pr["head"]["sha"] = final
    assoc_path = f"/commits/{old}/pulls?per_page=100"
    compare_path = f"/compare/{old}...{final}"
    responses = {
        assoc_path: [pr],
        "/pulls/42": pr,
        compare_path: {
            "status": "ahead" if valid_ancestry else "diverged",
            "ahead_by": 3,
            "behind_by": 0 if valid_ancestry else 1,
            "base_commit": {"sha": old},
            "merge_base_commit": {"sha": old if valid_ancestry else "e" * 40},
        },
    }
    code, report, calls = _invoke_main(
        tmp_path,
        monkeypatch,
        "workflow_run",
        _merged_failure_event(),
        lambda repo, path, token: responses[path],
    )
    assert calls == [assoc_path, "/pulls/42", compare_path]
    assert report["coverage_complete"] is False
    assert report["pull_requests_inspected"] == 0
    if valid_ancestry:
        assert code == 0
        assert report["coverage_status"] == "NOT_APPLICABLE"
        assert report["terminal_event_association"]["head_sha"] == old
        assert report["terminal_event_association"]["merged_head_sha"] == final
    else:
        assert code == 2
        assert report["coverage_status"] == "INCOMPLETE"
        assert report["terminal_event_association"] is None


def test_inspect_exact_head_paginates_all_check_runs_and_legacy_statuses():
    from tools.buddy_pr_triage import inspect_pull_request

    def checks(start, stop):
        return [
            {
                "id": i,
                "name": f"check-{i}",
                "status": "completed",
                "conclusion": "success",
            }
            for i in range(start, stop)
        ]

    def statuses(start, stop):
        return [
            {"id": i, "context": f"status-{i}", "state": "success"}
            for i in range(start, stop)
        ]

    sha, main_sha = "a" * 40, "d" * 40
    check_path = f"/commits/{sha}/check-runs?per_page=100"
    status_path = f"/commits/{sha}/status?per_page=100"
    second_status_path = status_path + "&page=2"
    second = checks(101, 177)
    second[-1]["conclusion"] = "failure"
    replies = {
        check_path: {"total_count": 176, "check_runs": checks(1, 101)},
        check_path + "&page=2": {"total_count": 176, "check_runs": second},
        status_path: {
            "total_count": 101,
            "state": "success",
            "statuses": statuses(1, 101),
        },
        second_status_path: {
            "total_count": 101,
            "state": "success",
            "statuses": statuses(101, 102),
        },
        f"/compare/{main_sha}...{sha}": {
            "behind_by": 0,
            "ahead_by": 1,
            "status": "ahead",
        },
    }
    with patch(
        "tools.buddy_pr_triage.api_get",
        side_effect=lambda repo, path, token: replies[path],
    ) as api:
        record = inspect_pull_request(_pr(), "owner/repo", "fixture", main_sha)
    assert record["status"] == "FAILED_CHECKS"
    assert record["check_summary"]["returned"] == 176
    assert record["check_summary"]["legacy_status_total"] == 101
    assert record["check_summary"]["failed_count"] == 1
    assert record["check_summary"]["truncated"] is False
    assert [call.args[1] for call in api.call_args_list] == [
        check_path,
        check_path + "&page=2",
        status_path,
        status_path + "&page=2",
        f"/compare/{main_sha}...{sha}",
    ]


@pytest.mark.parametrize(
    "problem",
    ["duplicate", "changed_count", "missing_id", "short", "over_budget", "rate_limit"],
)
def test_unstable_or_capped_check_run_pages_fail_closed(problem):
    from tools.buddy_pr_triage import inspect_pull_request

    sha = "a" * 40
    path = f"/commits/{sha}/check-runs?per_page=100"
    first = [
        {"id": i, "status": "completed", "conclusion": "success"} for i in range(1, 101)
    ]
    second = [{"id": 101, "status": "completed", "conclusion": "success"}]
    total = 501 if problem == "over_budget" else 101
    if problem == "duplicate":
        second[0]["id"] = 1
    if problem == "missing_id":
        second[0].pop("id")
    if problem == "short":
        second = []

    def respond(repo, requested, token):
        if requested == path:
            return {"total_count": total, "check_runs": first}
        if requested == path + "&page=2":
            if problem == "rate_limit":
                raise GitHubRateLimitError("rate limit")
            return {
                "total_count": 102 if problem == "changed_count" else total,
                "check_runs": second,
            }
        raise AssertionError(requested)

    with patch("tools.buddy_pr_triage.api_get", side_effect=respond) as api:
        if problem == "rate_limit":
            with pytest.raises(GitHubRateLimitError):
                inspect_pull_request(_pr(), "owner/repo", "fixture", "d" * 40)
        else:
            record = inspect_pull_request(_pr(), "owner/repo", "fixture", "d" * 40)
            assert record["status"] == "INSPECTION_INCOMPLETE"
    assert len(api.call_args_list) <= 2
