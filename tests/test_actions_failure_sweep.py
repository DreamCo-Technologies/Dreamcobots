"""Local mocked regression tests; no real GitHub HTTP, issue writes or dispatch."""

import hashlib
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest

from tools.actions_failure_sweep import (
    ARTIFACT,
    WORKFLOW_PATH,
    Incomplete,
    canonical_fingerprint,
    complete_pages,
    discover_checkpoint,
    initial_checkpoint,
    run_sweep,
    stamp,
)
from tools.buddy_pr_triage import GitHubRateLimitError

REPO = "DreamCo-Technologies/Dreamcobots"
NOW = datetime(2026, 12, 28, 8, tzinfo=UTC)


def run_row(
    run_id, created=NOW - timedelta(hours=1), conclusion="failure", status="completed"
):
    return {
        "id": run_id,
        "workflow_id": 77,
        "name": "Contract Test",
        "head_branch": "main",
        "head_sha": "c" * 40,
        "created_at": stamp(created),
        "status": status,
        "conclusion": conclusion,
    }


def near_checkpoint():
    state = initial_checkpoint(REPO, NOW)
    state["cursor_next_created_at"] = stamp(NOW - timedelta(hours=1))
    return state


def test_cursor_advances_only_complete_slice_and_queues_failure():
    state = near_checkpoint()
    calls = []

    def get(path):
        calls.append(path)
        assert path.startswith("/actions/runs?")
        return {"total_count": 1, "workflow_runs": [run_row(1)]}

    state, report = run_sweep(get, state, REPO, NOW)
    assert report["runs_inspected"] == 1
    assert state["fingerprint_backlog"][0]["id"] == 1
    assert state["cursor_next_created_at"] == stamp(
        NOW - timedelta(minutes=15) + timedelta(seconds=1)
    )
    assert report["status"] == "INCOMPLETE_BACKLOG"
    assert report["inspection_complete"] is False
    assert report["repository_wide_complete"] is False
    assert not report["issues_written"] and not report["workflows_dispatched"]


def test_next_run_resolves_previous_fingerprint_without_rescanning_slice():
    state = near_checkpoint()
    state["cursor_next_created_at"] = stamp(NOW)
    state["fingerprint_backlog"] = [run_row(2)]
    calls = []

    def get(path):
        calls.append(path)
        return {
            "total_count": 1,
            "jobs": [
                {
                    "id": 1,
                    "name": "Build",
                    "conclusion": "failure",
                    "steps": [{"name": "Compile", "conclusion": "failure"}],
                }
            ],
        }

    state, report = run_sweep(get, state, REPO, NOW)
    assert state["fingerprint_backlog"] == []
    assert len(calls) == 1 and "/runs/2/jobs" in calls[0]
    expected = hashlib.sha256(
        b"77|contract test|build|compile|job_or_step_failure"
    ).hexdigest()[:16]
    assert report["fingerprints"][0]["fingerprint"] == expected
    assert (
        report["fingerprints"][0]["canonical_issue_status"]
        == "NOT_LOOKED_UP_OR_CREATED"
    )
    assert report["inspection_complete"] is True


def test_quota_preserves_cursor_and_future_retry_blocks_all_scan_calls():
    state = near_checkpoint()
    start = state["cursor_next_created_at"]
    retry = stamp(NOW + timedelta(hours=1))

    def exhausted(_):
        raise GitHubRateLimitError("quota", {"remaining": 0, "retry_at": retry})

    state, report = run_sweep(exhausted, state, REPO, NOW)
    assert state["cursor_next_created_at"] == start
    assert report["status"] == "RATE_LIMIT_DEFERRED"
    assert state["retry_at"] == retry

    def forbidden(_):
        raise AssertionError("quota window must be respected")

    state, report = run_sweep(forbidden, state, REPO, NOW + timedelta(minutes=1))
    assert report["api_requests"] == 0
    assert report["status"] == "RATE_LIMIT_DEFERRED"
    assert report["inspection_complete"] is False


def test_invalid_or_partial_second_page_never_advances_cursor():
    state = near_checkpoint()
    before = state["cursor_next_created_at"]
    calls = []

    def get(path):
        calls.append(path)
        page = parse_qs(urlparse(path).query)["page"][0]
        rows = [run_row(i + 1) for i in range(100)] if page == "1" else []
        return {"total_count": 101, "workflow_runs": rows}

    state, report = run_sweep(get, state, REPO, NOW)
    assert len(calls) == 2
    assert state["cursor_next_created_at"] == before
    assert state["fingerprint_backlog"] == []
    assert report["status"] == "INSPECTION_INCOMPLETE"


def test_large_window_is_split_without_skipping_earlier_runs():
    state = near_checkpoint()
    calls = []

    def get(path):
        calls.append(path)
        if len(calls) == 1:
            return {"total_count": 401, "workflow_runs": [run_row(1)]}
        return {"total_count": 0, "workflow_runs": []}

    state, report = run_sweep(get, state, REPO, NOW)
    assert len(calls) >= 3
    windows = [parse_qs(urlparse(path).query)["created"][0] for path in calls]
    assert windows[0].split("..")[0] == windows[1].split("..")[0]
    assert windows[0].split("..")[1] > windows[1].split("..")[1]
    assert report["inspection_complete"] is True


def test_pending_run_is_revisited_even_after_cursor_catches_up():
    state = near_checkpoint()
    state["cursor_next_created_at"] = stamp(NOW)
    state["pending"] = [run_row(9, conclusion=None, status="in_progress")]
    calls = []

    def get(path):
        calls.append(path)
        if path == "/actions/runs/9":
            return run_row(9, conclusion="success")
        raise AssertionError("unexpected query")

    state, report = run_sweep(get, state, REPO, NOW)
    assert calls == ["/actions/runs/9"]
    assert state["pending"] == []
    assert report["completed_conclusions"]["success"] == 1
    assert report["inspection_complete"] is True


def test_self_sweep_failure_preserved_not_recursively_fingerprinted():
    state = near_checkpoint()
    row = run_row(3)
    row["name"] = "Actions Failure Sweep"
    state, report = run_sweep(
        lambda _: {"total_count": 1, "workflow_runs": [row]}, state, REPO, NOW
    )
    assert state["fingerprint_backlog"] == []
    assert (
        report["non_pass_runs"][0]["fingerprint_status"]
        == "SELF_SWEEP_FAILURE_RECORDED"
    )
    assert report["completed_conclusions"]["failure"] == 1


def test_bounded_job_inventory_refuses_incomplete_fingerprint():
    state = near_checkpoint()
    state["cursor_next_created_at"] = stamp(NOW)
    state["fingerprint_backlog"] = [run_row(8)]
    state, report = run_sweep(
        lambda _: {"total_count": 401, "jobs": []}, state, REPO, NOW
    )
    assert state["fingerprint_backlog"][0]["id"] == 8
    assert report["fingerprints"] == []
    assert (
        report["non_pass_runs"][0]["fingerprint_status"] == "JOB_PAGE_BUDGET_EXCEEDED"
    )
    assert report["inspection_complete"] is False


def test_canonical_startup_failure_fingerprint_is_exact():
    row = run_row(5, conclusion="startup_failure")
    expected = hashlib.sha256(
        b"77|contract test|workflow-initialization|no-jobs|workflow_startup_failure_no_jobs"
    ).hexdigest()[:16]
    assert canonical_fingerprint(row, [])["fingerprint"] == expected


def test_checkpoint_discovery_requires_trusted_exact_workflow_and_no_expired_reset():
    artifact = {
        "name": ARTIFACT,
        "id": 55,
        "expired": False,
        "expires_at": stamp(NOW + timedelta(days=90)),
        "workflow_run": {
            "id": 88,
            "head_branch": "main",
            "head_sha": "a" * 40,
            "repository_id": 123,
            "head_repository_id": 123,
        },
    }
    trusted = {
        "id": 88,
        "head_branch": "main",
        "head_sha": "a" * 40,
        "path": WORKFLOW_PATH,
        "repository": {"id": 123, "full_name": REPO},
        "head_repository": {"id": 123, "full_name": REPO},
        "event": "schedule",
        "status": "completed",
    }

    def get(path):
        return (
            {"artifacts": [artifact], "total_count": 1}
            if "artifacts" in path
            else trusted
        )

    for path in (
        WORKFLOW_PATH,
        WORKFLOW_PATH + "@main",
        WORKFLOW_PATH + "@refs/heads/main",
    ):
        trusted["path"] = path
        assert discover_checkpoint(get, REPO, 99, NOW) == (88, 55)
    for path in (
        ".github/workflows/unrelated.yml",
        WORKFLOW_PATH + "@feature",
        WORKFLOW_PATH + "@refs/pull/42/merge",
    ):
        trusted["path"] = path
        with pytest.raises(Incomplete):
            discover_checkpoint(get, REPO, 99, NOW)
    trusted["path"] = WORKFLOW_PATH + "@main"
    for field, invalid in (
        ("event", "pull_request"),
        ("event", "workflow_run"),
        ("head_repository", {"id": 999, "full_name": "fork/Dreamcobots"}),
        ("head_sha", "b" * 40),
        ("status", "in_progress"),
        ("head_branch", "feature"),
    ):
        original = trusted[field]
        trusted[field] = invalid
        with pytest.raises(Incomplete):
            discover_checkpoint(get, REPO, 99, NOW)
        trusted[field] = original
    artifact["expires_at"] = stamp(NOW - timedelta(seconds=1))
    with pytest.raises(Incomplete):
        discover_checkpoint(get, REPO, 99, NOW)
    assert (
        discover_checkpoint(
            lambda _: {"artifacts": [], "total_count": 0}, REPO, 99, NOW
        )
        is None
    )


def test_pagination_rejects_drift_and_duplicate_run_ids():
    duplicate = {"total_count": 2, "jobs": [{"id": 1}, {"id": 1}]}
    with pytest.raises(Incomplete):
        complete_pages(lambda _: duplicate, "/actions/runs/1/jobs", "jobs")


def test_bounded_slice_batch_resumes_without_day_gap():
    state = initial_checkpoint(REPO, NOW)
    first_calls = []
    second_calls = []

    def first(path):
        first_calls.append(path)
        return {"total_count": 0, "workflow_runs": []}

    def second(path):
        second_calls.append(path)
        return {"total_count": 0, "workflow_runs": []}

    state, report = run_sweep(first, state, REPO, NOW)
    assert len(first_calls) == 8
    assert report["inspection_complete"] is False
    next_start = state["cursor_next_created_at"]
    state, report = run_sweep(second, state, REPO, NOW + timedelta(hours=4))
    assert (
        parse_qs(urlparse(second_calls[0]).query)["created"][0].split("..")[0]
        == next_start
    )
    assert state["cursor_next_created_at"] > next_start
    assert report["historical_coverage_unknown"] and report["all_checks_green"] is False


def test_expired_checkpoint_is_not_silently_reset():
    expired = {
        "name": ARTIFACT,
        "expired": True,
        "workflow_run": {"id": 88, "head_branch": "main"},
    }
    with pytest.raises(Incomplete):
        discover_checkpoint(
            lambda _: {"artifacts": [expired], "total_count": 1}, REPO, 99, NOW
        )


def test_expected_checkpoint_missing_refuses_bootstrap(tmp_path, monkeypatch):
    from tools.actions_failure_sweep import main

    monkeypatch.setenv("GITHUB_REPOSITORY", REPO)
    monkeypatch.setenv("GH_TOKEN", "fixture")
    monkeypatch.setattr(
        "sys.argv",
        [
            "sweep",
            "scan",
            "--expect-checkpoint",
            "--checkpoint",
            str(tmp_path / "missing.json"),
            "--output-dir",
            str(tmp_path),
        ],
    )
    assert main() == 2
    assert not (tmp_path / "checkpoint.json").exists()
    assert "INSPECTION_INCOMPLETE" in (tmp_path / "error.json").read_text()


def test_unknown_completed_conclusion_cannot_advance_cursor():
    state = near_checkpoint()
    before = state["cursor_next_created_at"]
    state, report = run_sweep(
        lambda _: {"total_count": 1, "workflow_runs": [run_row(7, conclusion=None)]},
        state,
        REPO,
        NOW,
    )
    assert state["cursor_next_created_at"] == before
    assert report["status"] == "INSPECTION_INCOMPLETE"
