"""Bounded, resumable, read-only main-branch Actions failure reconciliation."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

try:
    from .buddy_pr_triage import GitHubApiError, GitHubRateLimitError, api_get
except ImportError:
    from buddy_pr_triage import GitHubApiError, GitHubRateLimitError, api_get

SCHEMA = "dreamco.actions_failure_sweep_checkpoint.v1"
ARTIFACT = "actions-failure-sweep-checkpoint-v1"
WORKFLOW_PATH = ".github/workflows/actions-failure-sweep.yml"
CANONICAL_TRIAGE = ".github/workflows/dreamco-ci-incident-triage.yml"
PAGE_SIZE = 100
MAX_PAGES = 4
MAX_SCAN_REQUESTS = 20
MAX_SLICES = 8
MAX_PENDING_CHECKS = 10
MAX_FINGERPRINTS = 24
MAX_FINGERPRINT_REQUESTS = 32
MAX_BACKLOG = 2000
BAD = {"failure", "timed_out", "action_required", "startup_failure", "stale"}
NON_PASS = BAD | {"cancelled", "skipped", "neutral"}
JOB_FAILURE = {"failure", "timed_out", "action_required"}


class Incomplete(RuntimeError):
    """Evidence is incomplete; the persisted cursor must not skip it."""


def stamp(value: datetime) -> str:
    return (
        value.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    )


def parse_stamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise Incomplete("timestamp must identify an explicit timezone")
    return parsed.astimezone(UTC)


def require_id(value: object) -> int:
    if type(value) is not int or value <= 0:
        raise Incomplete("invalid numeric run or job ID")
    return value


def project_run(row: dict) -> dict:
    """Retain bounded public metadata only, never raw logs, tokens or annotations."""
    run_id = require_id(row.get("id"))
    if row.get("head_branch") != "main":
        raise Incomplete("run outside the main-branch query")
    sha = row.get("head_sha", "")
    if not isinstance(sha, str) or re.fullmatch(r"[a-f0-9]{40}", sha) is None:
        raise Incomplete("run missing exact head SHA")
    created = stamp(parse_stamp(row["created_at"]))
    status = row.get("status")
    if status not in {
        "queued",
        "in_progress",
        "requested",
        "waiting",
        "pending",
        "completed",
    }:
        raise Incomplete("unrecognized workflow execution status")
    if status == "completed" and row.get("conclusion") not in NON_PASS | {"success"}:
        raise Incomplete("completed run has unknown conclusion")
    return {
        "id": run_id,
        "workflow_id": require_id(row.get("workflow_id")),
        "name": str(row.get("name", ""))[:300],
        "head_branch": "main",
        "head_sha": sha,
        "created_at": created,
        "status": str(row.get("status", "")),
        "conclusion": row.get("conclusion"),
    }


def initial_checkpoint(repository: str, now: datetime) -> dict:
    start = stamp(now - timedelta(hours=24))
    return {
        "schema": SCHEMA,
        "repository": repository,
        "coverage_started_at": start,
        "history_before_checkpoint_unknown": True,
        "coverage_origin": "BOOTSTRAP_NO_VISIBLE_PRIOR_CHECKPOINT",
        "cursor_next_created_at": start,
        "pending": [],
        "fingerprint_backlog": [],
        "retry_at": None,
    }


def validate_checkpoint(state: dict, repository: str, now: datetime) -> None:
    if state.get("schema") != SCHEMA or state.get("repository") != repository:
        raise Incomplete("checkpoint schema or repository mismatch")
    if state.get("history_before_checkpoint_unknown") is not True:
        raise Incomplete("historical coverage cannot be asserted by a checkpoint")
    start = parse_stamp(state["coverage_started_at"])
    cursor = parse_stamp(state["cursor_next_created_at"])
    if cursor < start or cursor > now + timedelta(seconds=1):
        raise Incomplete("checkpoint cursor outside valid coverage interval")
    seen = set()
    for kind in ("pending", "fingerprint_backlog"):
        rows = state.get(kind)
        if not isinstance(rows, list) or len(rows) > MAX_BACKLOG:
            raise Incomplete("checkpoint backlog is invalid")
        for row in rows:
            projected = project_run(row)
            if kind == "pending" and projected["status"] == "completed":
                raise Incomplete("completed run in pending checkpoint queue")
            if kind == "fingerprint_backlog" and (
                projected["status"] != "completed" or projected["conclusion"] not in BAD
            ):
                raise Incomplete("non-failed run in fingerprint checkpoint queue")
            if projected["id"] in seen:
                raise Incomplete("duplicate checkpoint run ID")
            seen.add(projected["id"])
    if state.get("retry_at"):
        parse_stamp(state["retry_at"])


def discover_checkpoint(
    get, repository: str, current_run: int, now: datetime
) -> tuple[int, int] | None:
    """Find and pin a nonexpired artifact from this exact trusted main workflow."""
    data = get("/actions/artifacts?" + urlencode({"name": ARTIFACT, "per_page": 10}))
    artifacts = data.get("artifacts")
    total = data.get("total_count")
    if not isinstance(artifacts, list) or type(total) is not int or total < 0:
        raise Incomplete("checkpoint artifact inventory invalid")
    allowed_paths = {
        WORKFLOW_PATH,
        WORKFLOW_PATH + "@main",
        WORKFLOW_PATH + "@refs/heads/main",
    }
    for item in sorted(
        artifacts, key=lambda item: str(item.get("created_at", "")), reverse=True
    ):
        if item.get("name") != ARTIFACT or item.get("expired") is not False:
            continue
        try:
            if parse_stamp(item["expires_at"]) <= now:
                continue
            artifact_id = require_id(item.get("id"))
            witness = item.get("workflow_run") or {}
            run_id = require_id(witness.get("id"))
            repo_id = require_id(witness.get("repository_id"))
            head_repo_id = require_id(witness.get("head_repository_id"))
        except (KeyError, TypeError, ValueError, Incomplete):
            continue
        if (
            witness.get("head_branch") != "main"
            or run_id == current_run
            or repo_id != head_repo_id
            or re.fullmatch(r"[a-f0-9]{40}", str(witness.get("head_sha", ""))) is None
        ):
            continue
        run = get(f"/actions/runs/{run_id}")
        actual_repo = run.get("repository") or {}
        actual_head_repo = run.get("head_repository") or {}
        if (
            run.get("id") == run_id
            and run.get("head_branch") == "main"
            and run.get("head_sha") == witness["head_sha"]
            and run.get("path") in allowed_paths
            and actual_repo.get("id") == repo_id
            and actual_head_repo.get("id") == head_repo_id
            and actual_repo.get("full_name") == repository
            and actual_head_repo.get("full_name") == repository
            and run.get("event") in {"schedule", "push", "workflow_dispatch"}
            and run.get("status") == "completed"
        ):
            return run_id, artifact_id
    if total == 0 and not artifacts:
        return None
    # Never reset a previously existing or ambiguously truncated checkpoint.
    raise Incomplete("no verified recoverable checkpoint in bounded artifact inventory")


def complete_pages(get, path: str, key: str) -> tuple[list[dict], int]:
    """Fetch a stable, complete bounded inventory or explicitly reject truncation."""
    rows = []
    expected = None
    for page in range(1, MAX_PAGES + 1):
        data = get(
            path
            + ("&" if "?" in path else "?")
            + urlencode({"per_page": PAGE_SIZE, "page": page})
        )
        value = data.get(key)
        total = data.get("total_count")
        if not isinstance(value, list) or type(total) is not int or total < 0:
            raise Incomplete("invalid paginated evidence")
        if expected is not None and total != expected:
            raise Incomplete("paginated inventory changed while scanning")
        expected = total
        if total > MAX_PAGES * PAGE_SIZE:
            return [], total
        rows.extend(value)
        if len(rows) >= total or len(value) < PAGE_SIZE:
            break
    ids = [require_id(row.get("id")) for row in rows]
    if len(rows) != expected or len(set(ids)) != len(ids):
        raise Incomplete("paginated evidence did not cover reported total")
    return rows, expected


def canonical_fingerprint(run: dict, jobs: list[dict]) -> dict:
    """Same workflow/job/step fingerprint as the canonical incident workflow."""
    failed = [job for job in jobs if job.get("conclusion") in JOB_FAILURE]
    startup = run.get("conclusion") == "startup_failure" and not jobs
    first = failed[0] if failed else {}
    steps = [s for s in first.get("steps", []) if s.get("conclusion") in JOB_FAILURE]
    job_name = first.get("name") or (
        "workflow-initialization" if startup else "unknown-job"
    )
    step_name = (steps[0].get("name") if steps else None) or (
        "no-jobs" if startup else "unknown-step"
    )
    classification = (
        "workflow_startup_failure_no_jobs"
        if startup
        else ("job_or_step_failure" if failed else "failed_without_job_metadata")
    )
    identity = "|".join(
        map(
            str,
            (
                run["workflow_id"] or run["name"],
                run["name"],
                job_name,
                step_name,
                classification,
            ),
        )
    ).lower()
    fingerprint = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]
    return {
        **run,
        "fingerprint": fingerprint,
        "classification": classification,
        "jobs_inspected": len(jobs),
        "canonical_triage_workflow": CANONICAL_TRIAGE,
        "canonical_issue_status": "NOT_LOOKED_UP_OR_CREATED",
        "canonical_issue_lookup_query": f"is:issue in:title {fingerprint}",
    }


def classify_completed(run: dict, state: dict, report: dict) -> None:
    report["completed_conclusions"][str(run.get("conclusion"))] += 1
    if run.get("conclusion") in BAD:
        # The sweep's own status is retained in the report but must not recurse
        # into incident creation or its own fingerprint backlog.
        if run["name"] == "Actions Failure Sweep":
            report["non_pass_runs"].append(
                {**run, "fingerprint_status": "SELF_SWEEP_FAILURE_RECORDED"}
            )
        else:
            state["fingerprint_backlog"].append(run)
            report["non_pass_runs"].append({**run, "fingerprint_status": "QUEUED"})
    elif run.get("conclusion") != "success":
        report["non_pass_runs"].append(
            {**run, "fingerprint_status": "NON_SUCCESS_NOT_CERTIFIED"}
        )


def run_sweep(get, state: dict, repository: str, now: datetime) -> tuple[dict, dict]:
    """Advance only fully read time slices; persist pending and quota-deferred work."""
    validate_checkpoint(state, repository, now)
    # Use a closed creation window with a small indexing-settle lag. Pending
    # executions are revisited by exact run ID, even across later windows.
    target = now.replace(microsecond=0) - timedelta(minutes=15)
    report = {
        "scope": "main branch; every workflow, not repository-wide PR or historical certification",
        "coverage_started_at": state["coverage_started_at"],
        "historical_coverage_unknown": True,
        "closed_window_target": stamp(target),
        "completed_conclusions": Counter(),
        "non_pass_runs": [],
        "fingerprints": [],
        "runs_inspected": 0,
        "api_requests": 0,
        "status": "INCOMPLETE",
        "issues_written": False,
        "workflows_dispatched": False,
    }
    stop = None
    scan_requests = 0
    fingerprint_requests = 0

    def counted(path: str):
        report["api_requests"] += 1
        return get(path)

    def scan_get(path: str):
        nonlocal scan_requests
        if scan_requests >= MAX_SCAN_REQUESTS:
            raise Incomplete("scan request budget reached; cursor preserved")
        scan_requests += 1
        return counted(path)

    def fingerprint_get(path: str):
        nonlocal fingerprint_requests
        if fingerprint_requests >= MAX_FINGERPRINT_REQUESTS:
            raise Incomplete(
                "fingerprint request budget reached; unresolved queue preserved"
            )
        fingerprint_requests += 1
        return counted(path)

    try:
        if state.get("retry_at") and parse_stamp(state["retry_at"]) > now:
            stop = "RATE_LIMIT_DEFERRED"
        else:
            state["retry_at"] = None
            # Round-robin exact run follow-up. Pop only after an observation is
            # persisted; a failed request leaves the original entry untouched.
            for _ in range(min(len(state["pending"]), MAX_PENDING_CHECKS)):
                previous = state["pending"][0]
                current = project_run(counted(f"/actions/runs/{previous['id']}"))
                if (
                    current["id"] != previous["id"]
                    or current["head_sha"] != previous["head_sha"]
                ):
                    raise Incomplete("pending run identity changed")
                if (
                    current["status"] == "completed"
                    and current.get("conclusion") in BAD
                    and len(state["fingerprint_backlog"]) >= MAX_BACKLOG
                ):
                    raise Incomplete("fingerprint backlog at capacity")
                state["pending"].pop(0)
                if current["status"] == "completed":
                    classify_completed(current, state, report)
                else:
                    state["pending"].append(current)
            # Decode failures first, preserving any unresolved job-evidence queue.
            for _ in range(min(len(state["fingerprint_backlog"]), MAX_FINGERPRINTS)):
                run = state["fingerprint_backlog"][0]
                jobs, total = complete_pages(
                    fingerprint_get, f"/actions/runs/{run['id']}/jobs", "jobs"
                )
                if total > MAX_PAGES * PAGE_SIZE:
                    report["non_pass_runs"].append(
                        {**run, "fingerprint_status": "JOB_PAGE_BUDGET_EXCEEDED"}
                    )
                    state["fingerprint_backlog"].append(
                        state["fingerprint_backlog"].pop(0)
                    )
                    continue
                report["fingerprints"].append(canonical_fingerprint(run, jobs))
                state["fingerprint_backlog"].pop(0)
            start = parse_stamp(state["cursor_next_created_at"])
            for _ in range(MAX_SLICES):
                if start > target:
                    break
                end = min(start + timedelta(hours=1) - timedelta(seconds=1), target)
                while True:
                    query = urlencode(
                        {"branch": "main", "created": f"{stamp(start)}..{stamp(end)}"}
                    )
                    rows, total = complete_pages(
                        scan_get, f"/actions/runs?{query}", "workflow_runs"
                    )
                    if total <= MAX_PAGES * PAGE_SIZE:
                        break
                    seconds = int((end - start).total_seconds())
                    if seconds <= 0:
                        raise Incomplete(
                            "one-second window exceeds safe API page budget"
                        )
                    end = start + timedelta(seconds=seconds // 2)
                projected = [project_run(row) for row in rows]
                if any(
                    not start <= parse_stamp(row["created_at"]) <= end
                    for row in projected
                ):
                    raise Incomplete(
                        "API returned a run outside the exact cursor window"
                    )
                known = {
                    row["id"] for row in state["pending"] + state["fingerprint_backlog"]
                }
                if any(row["id"] in known for row in projected):
                    raise Incomplete("cursor overlap with unresolved run evidence")
                pending = sum(row["status"] != "completed" for row in projected)
                failed = sum(
                    row["status"] == "completed"
                    and row.get("conclusion") in BAD
                    and row["name"] != "Actions Failure Sweep"
                    for row in projected
                )
                if (
                    len(state["pending"]) + pending > MAX_BACKLOG
                    or len(state["fingerprint_backlog"]) + failed > MAX_BACKLOG
                ):
                    raise Incomplete(
                        "backlog capacity reached; current slice not advanced"
                    )
                for run in projected:
                    if run["status"] == "completed":
                        classify_completed(run, state, report)
                    else:
                        state["pending"].append(run)
                report["runs_inspected"] += len(projected)
                start = end + timedelta(seconds=1)
                state["cursor_next_created_at"] = stamp(start)
    except GitHubRateLimitError as exc:
        state["retry_at"] = exc.evidence.get("retry_at") or stamp(
            now + timedelta(minutes=1)
        )
        report["quota_evidence"] = exc.evidence
        stop = "RATE_LIMIT_DEFERRED"
    except (Incomplete, GitHubApiError, ValueError, KeyError, TypeError) as exc:
        stop = "INSPECTION_INCOMPLETE"
        report["stop_detail"] = (
            str(exc) if isinstance(exc, Incomplete) else type(exc).__name__
        )

    caught_up = parse_stamp(state["cursor_next_created_at"]) > target
    complete = (
        not stop
        and caught_up
        and not state["pending"]
        and not state["fingerprint_backlog"]
    )
    # Even a fully scanned interval reports failures separately, and is not a
    # production gate or a repository-wide passing status.
    status = stop or "INCOMPLETE_BACKLOG"
    if complete:
        status = "SCOPED_SCAN_COMPLETE"
        if report["non_pass_runs"]:
            status = "SCOPED_SCAN_COMPLETE_WITH_NONPASS_EVIDENCE"
    report.update(
        {
            "status": status,
            "inspection_complete": complete,
            "repository_wide_complete": False,
            "all_checks_green": False,
            "coverage_origin": state.get("coverage_origin"),
            "cursor_next_created_at": state["cursor_next_created_at"],
            "pending_run_ids": [row["id"] for row in state["pending"]],
            "fingerprint_backlog_run_ids": [
                row["id"] for row in state["fingerprint_backlog"]
            ],
            "retry_at": state.get("retry_at"),
        }
    )
    return state, report


def save_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("discover", "scan"))
    parser.add_argument("--output-dir", type=Path, default=Path("sweep/current"))
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--expect-checkpoint", action="store_true")
    args = parser.parse_args()
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GH_TOKEN", "")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) or not token:
        parser.error("verified repository slug and GH_TOKEN are required")

    def get(path):
        result = api_get(repository, path, token)
        if not isinstance(result, dict):
            raise Incomplete("API response must be an object")
        return result

    now = datetime.now(UTC)
    try:
        if args.mode == "discover":
            match = discover_checkpoint(
                get, repository, int(os.environ["GITHUB_RUN_ID"]), now
            )
            run_id, artifact_id = match if match else ("", "")
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
                output.write(f"run_id={run_id}\nartifact_id={artifact_id}\n")
            return 0
        if args.expect_checkpoint and (
            not args.checkpoint or not args.checkpoint.is_file()
        ):
            raise Incomplete("verified prior checkpoint missing; refusing silent reset")
        state = (
            json.loads(args.checkpoint.read_text(encoding="utf-8"))
            if args.checkpoint and args.checkpoint.is_file()
            else initial_checkpoint(repository, now)
        )
        state, report = run_sweep(get, state, repository, now)
        save_json(args.output_dir / "report.json", report)
        save_json(args.output_dir / "checkpoint.json", state)
        print(
            json.dumps(
                {
                    k: v
                    for k, v in report.items()
                    if k not in {"non_pass_runs", "fingerprints"}
                },
                indent=2,
            )
        )
        return 0 if report["inspection_complete"] else 2
    except GitHubRateLimitError as exc:
        save_json(
            args.output_dir / "error.json",
            {
                "status": "RATE_LIMIT_DEFERRED",
                "inspection_complete": False,
                "quota_evidence": exc.evidence,
            },
        )
    except (
        Incomplete,
        GitHubApiError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
    ) as exc:
        save_json(
            args.output_dir / "error.json",
            {
                "status": "INSPECTION_INCOMPLETE",
                "inspection_complete": False,
                "reason": (
                    str(exc) if isinstance(exc, Incomplete) else type(exc).__name__
                ),
            },
        )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
