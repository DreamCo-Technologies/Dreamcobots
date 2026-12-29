"""Read-only exact-head triage for open Dreamcobots pull requests."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

API_ROOT = "https://api.github.com"
MAX_LIMIT = 100
FAILED = {"failure", "timed_out", "action_required", "startup_failure"}
PENDING = {"queued", "in_progress", "pending", "requested", "waiting"}
SKIPPED = {"skipped", "cancelled", "neutral"}
SECRET_PATTERNS = (
    re.compile(r"(?i)\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(
        r"(?i)\b(?:api[_-]?key|access[_-]?token|secret|password)\s*[:=]\s*[^\s,;]+"
    ),
    re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE),
)


class GitHubApiError(RuntimeError):
    pass


class GitHubRateLimitError(GitHubApiError):
    """Stop this inspection rather than repeatedly spending exhausted quota."""


def redact_label(value: Any, limit: int = 180) -> str:
    text = str(value or "")
    for pattern in SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text[:limit]


def api_get(repo: str, path: str, token: str) -> dict[str, Any] | list[Any]:
    if not path.startswith("/"):
        raise ValueError("API path must start with /")
    request = Request(
        f"{API_ROOT}/repos/{repo}{path}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "DreamCo-Buddy-ReadOnly-PR-Triage",
        },
        method="GET",
    )
    try:
        with urlopen(request, timeout=30) as response:
            value = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = redact_label(exc.read().decode("utf-8", "replace"), 400)
        if exc.code == 429 or (
            exc.code == 403
            and (
                (exc.headers or {}).get("X-RateLimit-Remaining") == "0"
                or "rate limit" in detail.lower()
            )
        ):
            raise GitHubRateLimitError(
                "GitHub API rate limit exhausted; inspection remains incomplete"
            ) from exc
        raise GitHubApiError(f"GitHub API {exc.code}: {detail}") from exc
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise GitHubApiError(
            f"GitHub API request failed: {type(exc).__name__}"
        ) from exc
    if not isinstance(value, (dict, list)):
        raise GitHubApiError("Unexpected GitHub API JSON value")
    return value


def summarize_check_runs(
    check_runs: Any,
    reported_total: int | None = None,
    commit_status: dict[str, Any] | None = None,
) -> dict[str, Any]:
    rows = check_runs if isinstance(check_runs, list) else []
    failed, pending, skipped, successful = [], [], [], []
    for item in rows:
        if not isinstance(item, dict):
            continue
        app = item.get("app") if isinstance(item.get("app"), dict) else {}
        name = redact_label(item.get("name") or app.get("name") or "unnamed-check")
        status = str(item.get("status") or "unknown").lower()
        conclusion = str(item.get("conclusion") or "").lower()
        entry = {"name": name, "status": status, "conclusion": conclusion or "none"}
        if conclusion in FAILED:
            failed.append(entry)
        elif status in PENDING or not conclusion:
            pending.append(entry)
        elif conclusion in SKIPPED:
            skipped.append(entry)
        elif conclusion == "success":
            successful.append(entry)
        else:
            skipped.append(entry)
    total = (
        reported_total
        if isinstance(reported_total, int) and reported_total >= 0
        else len(rows)
    )
    statuses = (
        commit_status.get("statuses", []) if isinstance(commit_status, dict) else []
    )
    if not isinstance(statuses, list):
        statuses = []
    legacy_failed, legacy_pending, legacy_successful = [], [], []
    for item in statuses:
        if not isinstance(item, dict):
            continue
        state = str(item.get("state") or "unknown").lower()
        entry = {
            "name": redact_label(item.get("context") or "unnamed-status"),
            "status": (
                "completed" if state in {"success", "failure", "error"} else state
            ),
            "conclusion": state,
        }
        if state in {"failure", "error"}:
            legacy_failed.append(entry)
        elif state == "pending":
            legacy_pending.append(entry)
        elif state == "success":
            legacy_successful.append(entry)
    legacy_total = (
        commit_status.get("total_count") if isinstance(commit_status, dict) else None
    )
    legacy_total = (
        legacy_total
        if isinstance(legacy_total, int) and legacy_total >= 0
        else len(statuses)
    )
    legacy_state = (
        str(commit_status.get("state") or "").lower()
        if isinstance(commit_status, dict)
        else ""
    )
    if legacy_state in {"failure", "error"} and not legacy_failed:
        legacy_failed.append(
            {
                "name": "combined-commit-status",
                "status": "completed",
                "conclusion": legacy_state,
            }
        )
    if legacy_state == "pending" and statuses and not legacy_pending:
        legacy_pending.append(
            {
                "name": "combined-commit-status",
                "status": "pending",
                "conclusion": "pending",
            }
        )
    return {
        "total": max(total, legacy_total),
        "returned": len(rows),
        "truncated": total > len(rows) or legacy_total > len(statuses),
        "successful_count": len(successful) + len(legacy_successful),
        "failed_count": len(failed) + len(legacy_failed),
        "pending_count": len(pending) + len(legacy_pending),
        "skipped_or_neutral_count": len(skipped),
        "failed": failed + legacy_failed,
        "pending": pending + legacy_pending,
        "skipped_or_neutral": skipped,
        "legacy_status_state": legacy_state,
        "legacy_status_total": legacy_total,
    }


def classify_pull_request(
    pr: dict[str, Any],
    checks: dict[str, Any],
    comparison: dict[str, Any] | None,
    main_branch: str = "main",
    inspection_error: str | None = None,
) -> str:
    if inspection_error or comparison is None or checks.get("truncated"):
        return "INSPECTION_INCOMPLETE"
    if not isinstance(comparison.get("behind_by"), int) or not isinstance(
        comparison.get("ahead_by"), int
    ):
        return "INSPECTION_INCOMPLETE"
    base = pr.get("base") if isinstance(pr.get("base"), dict) else {}
    if base.get("ref") != main_branch:
        return "NON_MAIN_BASE"
    if comparison["behind_by"] > 0:
        return "BEHIND_MAIN"
    if pr.get("mergeable_state") == "dirty":
        return "MERGE_CONFLICT"
    if pr.get("mergeable") is not True or pr.get("mergeable_state") != "clean":
        return "MERGEABILITY_NOT_CONFIRMED"
    if checks["failed_count"]:
        return "FAILED_CHECKS"
    if checks["pending_count"]:
        return "PENDING_CHECKS"
    if checks["skipped_or_neutral_count"]:
        return "SKIPPED_OR_NEUTRAL_CHECKS"
    if checks["total"] == 0:
        return "NO_CHECK_RUNS"
    return "CHECKS_COMPLETE_REVIEW_REQUIRED"


def inspect_pull_request(
    pr: dict[str, Any], repo: str, token: str, main_sha: str, main_branch: str = "main"
) -> dict[str, Any]:
    head = pr.get("head") if isinstance(pr.get("head"), dict) else {}
    base = pr.get("base") if isinstance(pr.get("base"), dict) else {}
    sha = head.get("sha")
    record = {
        "number": pr.get("number"),
        "title": redact_label(pr.get("title")),
        "inspection_attempted": True,
        "url": pr.get("html_url"),
        "head_ref": redact_label(head.get("ref"), 120),
        "head_sha": sha,
        "base_ref": base.get("ref"),
        "base_sha": base.get("sha"),
        "main_sha": main_sha,
        "mergeable_state": pr.get("mergeable_state"),
        "updated_at": pr.get("updated_at"),
    }
    if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{40}", sha):
        record.update(
            status="INSPECTION_INCOMPLETE", inspection_error="invalid_head_sha"
        )
        return record
    try:
        check_data = api_get(repo, f"/commits/{sha}/check-runs?per_page=100", token)
        status_data = api_get(repo, f"/commits/{sha}/status?per_page=100", token)
        compare = api_get(repo, f"/compare/{main_sha}...{sha}", token)
        rows = check_data.get("check_runs", []) if isinstance(check_data, dict) else []
        reported = (
            check_data.get("total_count") if isinstance(check_data, dict) else None
        )
        summary = summarize_check_runs(
            rows, reported, status_data if isinstance(status_data, dict) else None
        )
        comparison = (
            {
                "status": compare.get("status"),
                "ahead_by": compare.get("ahead_by"),
                "behind_by": compare.get("behind_by"),
                "total_commits": compare.get("total_commits"),
            }
            if isinstance(compare, dict)
            else None
        )
        record.update(
            status=classify_pull_request(pr, summary, comparison, main_branch),
            check_summary=summary,
            comparison=comparison,
        )
    except GitHubRateLimitError:
        # The caller stops the entire selected batch at the first exhausted quota.
        raise
    except GitHubApiError as exc:
        record.update(
            status="INSPECTION_INCOMPLETE", inspection_error=redact_label(exc, 400)
        )
    return record


def build_report(
    prs: list[dict[str, Any]],
    records: list[dict[str, Any]],
    *,
    repository: str,
    main_sha: str,
    main_branch: str = "main",
    generated_at: str | None = None,
) -> dict[str, Any]:
    counts = Counter(row.get("status", "INSPECTION_INCOMPLETE") for row in records)
    return {
        "schema": "dreamco.buddy.read_only_pr_triage.v1",
        "repository": repository,
        "main_branch": main_branch,
        "main_sha": main_sha,
        "generated_at": generated_at or datetime.now(UTC).isoformat(),
        "read_only": True,
        "pr_code_executed": False,
        "branches_written": False,
        "comments_written": False,
        "merges_performed": False,
        "pull_requests_considered": len(prs),
        "pull_requests_inspected": sum(
            row.get("inspection_attempted", True) is True for row in records
        ),
        "pull_requests_inspection_completed": sum(
            row.get("status") != "INSPECTION_INCOMPLETE" for row in records
        ),
        "pull_requests_recorded": len(records),
        "status_counts": dict(sorted(counts.items())),
        "pull_requests": records,
        "truth_boundary": (
            "Metadata triage only: a failed check is not a diagnosed root cause; "
            "a complete check set is not merge approval; no PR code was executed."
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Buddy Read-Only Pull Request Triage",
        "",
        f"- Repository: {report['repository']}",
        f"- Main: {report['main_sha']}",
        f"- Generated: {report['generated_at']}",
        f"- Inspected: {report['pull_requests_inspected']} / {report['pull_requests_considered']}",
        f"- Selection: {report.get('selection_scope', 'not recorded')}",
        f"- Coverage: {report.get('coverage_status', 'not recorded')}",
        "",
        "| PR | Status | Base | Behind main | Failed | Pending | Skipped/neutral |",
        "|---:|---|---|---:|---:|---:|---:|",
    ]
    for row in report["pull_requests"]:
        checks = row.get("check_summary", {})
        comparison = row.get("comparison") or {}
        lines.append(
            f"| #{row.get('number', '?')} | {row.get('status', 'INSPECTION_INCOMPLETE')} "
            f"| {row.get('base_ref', '?')} | {comparison.get('behind_by', '—')} "
            f"| {checks.get('failed_count', '—')} | {checks.get('pending_count', '—')} "
            f"| {checks.get('skipped_or_neutral_count', '—')} |"
        )
    lines.extend(
        [
            "",
            "## Safety boundary",
            "",
            "This report reads GitHub metadata only. It does not execute pull-request code,",
            "modify branches, create comments, merge, or deploy. Failed checks require",
            "workflow/job/log inspection before root cause is asserted. Pending, skipped,",
            "cancelled, and incomplete checks are not passes.",
            "",
        ]
    )
    return "\n".join(lines)


def write_report(report: dict[str, Any], output_dir: Path) -> tuple[Path, Path]:
    if output_dir.is_symlink():
        raise ValueError("refusing to write into a symlinked output directory")
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = (output_dir / "buddy_pr_triage.json", output_dir / "buddy_pr_triage.md")
    if any(path.is_symlink() for path in paths):
        raise ValueError("refusing to write through a symlinked report path")
    contents = (
        json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        render_markdown(report),
    )
    for path, content in zip(paths, contents):
        temp = path.with_name(path.name + ".tmp")
        if temp.is_symlink():
            raise ValueError("refusing to write through a symlinked temporary path")
        temp.write_text(content, encoding="utf-8")
        os.replace(temp, path)
    return paths


def event_targets(
    event_name: str, event_path: str | None, main_branch: str
) -> tuple[str, list[dict[str, Any]] | None]:
    """Select only event-associated PRs; unknown association never scans all open PRs."""
    if event_name in {"schedule", "workflow_dispatch"}:
        return "scheduled_or_manual_sample", None
    if event_name not in {"pull_request", "workflow_run"} or not event_path:
        raise GitHubApiError("unsupported or missing GitHub event for PR triage")
    event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    if not isinstance(event, dict):
        raise GitHubApiError("invalid GitHub event payload")
    if event_name == "pull_request":
        rows = [event.get("pull_request")]
    else:
        run = event.get("workflow_run")
        if not isinstance(run, dict):
            raise GitHubApiError("invalid workflow_run payload")
        rows = run.get("pull_requests")
        if (
            rows == []
            and run.get("event")
            in {"push", "schedule", "workflow_dispatch", "workflow_call"}
            and run.get("head_branch") == main_branch
        ):
            # Mainline failure belongs to the incident workflow, not a PR.
            return "main_non_pr_workflow_no_association", []
        if not isinstance(rows, list) or not rows:
            raise GitHubApiError("workflow failure has no confirmed PR association")
    targets: dict[int, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise GitHubApiError("invalid event PR association")
        number = row.get("number")
        head = row.get("head")
        sha = head.get("sha") if isinstance(head, dict) else None
        if (
            type(number) is not int
            or number < 1
            or not isinstance(sha, str)
            or not re.fullmatch(r"[a-f0-9]{40}", sha)
        ):
            raise GitHubApiError(
                "event PR association has no valid number and exact head SHA"
            )
        if number in targets and targets[number]["head_sha"] != sha:
            raise GitHubApiError("conflicting event PR head SHAs")
        targets[number] = {"number": number, "head_sha": sha}
    return "event_associated_pull_requests", list(targets.values())


def incomplete_record(
    row: dict[str, Any], reason: str, attempted: bool = False
) -> dict[str, Any]:
    head = row.get("head")
    return {
        "number": row.get("number"),
        "head_sha": row.get("head_sha")
        or (head.get("sha") if isinstance(head, dict) else None),
        "status": "INSPECTION_INCOMPLETE",
        "inspection_attempted": attempted,
        "inspection_error": redact_label(reason, 400),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--main-branch", default="main")
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts"))
    args = parser.parse_args()
    if not 1 <= args.limit <= MAX_LIMIT:
        parser.error(f"--limit must be between 1 and {MAX_LIMIT}")
    repo, token = (
        os.environ.get("GITHUB_REPOSITORY", ""),
        os.environ.get("GH_TOKEN", ""),
    )
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        parser.error("GITHUB_REPOSITORY must be an owner/name slug")
    if not token:
        parser.error("GH_TOKEN is required")
    selected: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []
    main_sha = "not_verified"
    scope = "unverified_event_scope"
    blocker = None
    active_check_started = False
    try:
        scope, event_rows = event_targets(
            os.environ.get("GITHUB_EVENT_NAME", "workflow_dispatch"),
            os.environ.get("GITHUB_EVENT_PATH"),
            args.main_branch,
        )
        if event_rows is not None:
            selected = event_rows
            if len(selected) > args.limit:
                raise GitHubApiError(
                    "event PR associations exceed the configured inspection limit"
                )
        if scope != "main_non_pr_workflow_no_association":
            main_data = api_get(
                repo, f"/branches/{quote(args.main_branch, safe='')}", token
            )
            main_sha = (
                main_data.get("commit", {}).get("sha")
                if isinstance(main_data, dict)
                else None
            )
            if not isinstance(main_sha, str) or not re.fullmatch(
                r"[a-f0-9]{40}", main_sha
            ):
                main_sha = "not_verified"
                raise GitHubApiError(
                    "default branch response did not include a full commit SHA"
                )
            if event_rows is None:
                prs = api_get(
                    repo,
                    "/pulls?state=open&per_page=100&sort=updated&direction=desc",
                    token,
                )
                if not isinstance(prs, list):
                    raise GitHubApiError("open pull request response was not a list")
                selected = [row for row in prs if isinstance(row, dict)][: args.limit]
            for row in selected:
                active_check_started = False
                pr = row
                if event_rows is not None:
                    pr = api_get(repo, f"/pulls/{row['number']}", token)
                    head = pr.get("head") if isinstance(pr, dict) else None
                    if (
                        not isinstance(pr, dict)
                        or pr.get("number") != row["number"]
                        or pr.get("state") != "open"
                        or not isinstance(head, dict)
                        or head.get("sha") != row["head_sha"]
                    ):
                        records.append(
                            incomplete_record(
                                row, "event PR is no longer open at its exact head SHA"
                            )
                        )
                        continue
                active_check_started = True
                records.append(
                    inspect_pull_request(pr, repo, token, main_sha, args.main_branch)
                )
                active_check_started = False
    except (GitHubApiError, OSError, ValueError) as exc:
        blocker = redact_label(exc, 400)
        # Retain the selected scope and never query additional PRs after API
        # exhaustion; uninspected candidates stay explicitly incomplete.
        records.extend(
            incomplete_record(
                row, blocker, attempted=active_check_started and index == 0
            )
            for index, row in enumerate(selected[len(records) :])
        )
    report = build_report(
        selected,
        records,
        repository=repo,
        main_sha=main_sha,
        main_branch=args.main_branch,
    )
    not_applicable = scope == "main_non_pr_workflow_no_association"
    scope_complete = (
        blocker is None
        and not not_applicable
        and not any(row.get("status") == "INSPECTION_INCOMPLETE" for row in records)
        and len(records) == len(selected)
    )
    report.update(
        selection_scope=scope,
        coverage_status=(
            "NOT_APPLICABLE"
            if not_applicable
            else ("COMPLETE_SELECTED_SCOPE" if scope_complete else "INCOMPLETE")
        ),
        coverage_complete=scope_complete,
        coverage_blocker=blocker,
        configured_pr_limit=args.limit,
        full_open_pr_inventory_claimed=False,
    )
    try:
        json_path, md_path = write_report(report, args.output_dir)
    except (OSError, ValueError) as exc:
        print(
            f"Buddy PR triage failed closed: {redact_label(exc, 500)}", file=sys.stderr
        )
        return 2
    print(
        json.dumps(
            {
                "inspected": report["pull_requests_inspected"],
                "status_counts": report["status_counts"],
                "json_report": str(json_path),
                "markdown_report": str(md_path),
                "read_only": True,
                "pr_code_executed": False,
                "coverage_status": report["coverage_status"],
            },
            sort_keys=True,
        )
    )
    if not scope_complete and not not_applicable:
        print(
            f"Buddy PR triage failed closed: {blocker or 'selected PR inspection incomplete'}",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
