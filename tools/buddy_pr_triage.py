#!/usr/bin/env python3
"""Read-only exact-head triage for open Dreamcobots pull requests."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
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
    """The request quota is exhausted; stop remaining inventory requests."""

    def __init__(self, message: str, evidence: dict[str, Any] | None = None):
        super().__init__(message)
        self.evidence = evidence or {}


def rate_limit_evidence(headers: Any, now: float) -> tuple[dict[str, Any], bool]:
    normalized = {
        str(key).lower(): str(value).strip() for key, value in headers.items()
    }

    def integer(name: str) -> int | None:
        value = normalized.get(name, "")
        return int(value) if value.isdigit() and len(value) <= 12 else None

    remaining = integer("x-ratelimit-remaining")
    reset = integer("x-ratelimit-reset")
    retry = integer("retry-after")
    retry_at = max(int(now) + 1, int(now) + retry) if retry is not None else None
    if retry_at is None and normalized.get("retry-after"):
        try:
            retry_date = parsedate_to_datetime(normalized["retry-after"])
            if retry_date.tzinfo is not None:
                retry_at = max(int(now) + 1, int(retry_date.timestamp()) + 1)
        except (TypeError, ValueError, OverflowError, OSError):
            pass
    if reset is not None and (remaining == 0 or retry_at is None):
        retry_at = max(retry_at or 0, reset + 1, int(now) + 1)
    known = retry_at is not None
    retry_at = retry_at if known else int(now) + 60
    # Avoid overflow from malformed HTTP header values.
    try:
        retry_iso = datetime.fromtimestamp(retry_at, UTC).isoformat()
        reset_iso = (
            datetime.fromtimestamp(reset, UTC).isoformat()
            if reset is not None
            else None
        )
    except (ValueError, OverflowError, OSError):
        retry_at = int(now) + 60
        retry_iso = datetime.fromtimestamp(retry_at, UTC).isoformat()
        reset_iso = None
        known = False
    retry_schedule_source = "response_headers" if known else "conservative_backoff"
    return {
        "remaining": remaining,
        "reset_at": reset_iso,
        "retry_at": retry_iso,
        "retry_delay_seconds": max(1, retry_at - int(now)),
        "retry_schedule_source": retry_schedule_source,
    }, known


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
    for attempt in range(2):
        try:
            with urlopen(request, timeout=30) as response:
                value = json.loads(response.read().decode("utf-8"))
            break
        except HTTPError as exc:
            detail = redact_label(exc.read().decode("utf-8", "replace"), 400)
            headers = exc.headers or {}
            evidence, known = rate_limit_evidence(headers, time.time())
            is_rate_limited = exc.code == 429 or (
                exc.code == 403
                and (
                    "rate limit" in detail.lower()
                    or evidence["remaining"] == 0
                    or any(str(key).lower() == "retry-after" for key in headers)
                )
            )
            if is_rate_limited:
                delay = evidence["retry_delay_seconds"]
                # One bounded retry only with an explicit server window.
                # Unknown/long windows fail closed and preserve retry evidence.
                if attempt == 0 and known and delay <= 120:
                    time.sleep(delay)
                    continue
                raise GitHubRateLimitError(
                    f"GitHub API {exc.code}: rate limit; retry no earlier than {evidence['retry_at']}",
                    evidence,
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
        compare = api_get(repo, f"/compare/{quote(main_sha, safe='')}...{sha}", token)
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
        raise
    except GitHubApiError as exc:
        record.update(
            status="INSPECTION_INCOMPLETE", inspection_error=redact_label(exc, 400)
        )
    return record


def inspect_inventory(
    prs: list[dict[str, Any]],
    repo: str,
    token: str,
    main_sha: str,
    main_branch: str,
    *,
    quota_evidence: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    """Keep completed observations but stop issuing API requests on quota exhaustion."""
    records = []
    for row in prs:
        try:
            records.append(
                inspect_pull_request(row, repo, token, main_sha, main_branch)
            )
        except GitHubRateLimitError as exc:
            if quota_evidence is not None:
                quota_evidence.update(exc.evidence)
            return records, "GITHUB_API_RATE_LIMIT"
    return records, None


def build_report(
    prs: list[dict[str, Any]],
    records: list[dict[str, Any]],
    *,
    repository: str,
    main_sha: str | None,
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
        "pull_requests_inspected": len(records),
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
        f"- Main: {report['main_sha'] or 'unknown'}",
        f"- Generated: {report['generated_at']}",
        f"- Inspected: {report['pull_requests_inspected']} / {report['pull_requests_considered']}",
        f"- Stop reason: {report.get('inspection_stop_reason') or 'none'}",
        f"- Scope: {report.get('inspection_scope', 'selected observations only')}",
        f"- Inspection complete for selected scope: {report.get('inspection_complete', 'unknown')}",
        f"- Earliest quota retry: {(report.get('quota_evidence') or {}).get('retry_at', 'not applicable or unknown')}",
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


def load_pull_requests(
    repo: str, token: str, limit: int, pr_number: int | None = None
) -> list[dict[str, Any]]:
    """Load one event-associated PR or a bounded repository-wide inventory."""
    if pr_number is not None:
        if not isinstance(pr_number, int) or pr_number <= 0:
            raise ValueError("--pr-number must be a positive integer")
        row = api_get(repo, f"/pulls/{pr_number}", token)
        if not isinstance(row, dict):
            raise GitHubApiError("pull request lookup did not return an object")
        return [row]
    prs = api_get(
        repo, "/pulls?state=open&per_page=100&sort=updated&direction=desc", token
    )
    if not isinstance(prs, list):
        raise GitHubApiError("open pull request response was not a list")
    return [row for row in prs if isinstance(row, dict)][:limit]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument(
        "--pr-number", type=int, help="Inspect only the PR associated with this event"
    )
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
    quota_evidence: dict[str, Any] = {}
    main_sha = None
    selected: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []
    stop_reason = None
    try:
        main_data = api_get(
            repo, f"/branches/{quote(args.main_branch, safe='')}", token
        )
        main_sha = (
            main_data.get("commit", {}).get("sha")
            if isinstance(main_data, dict)
            else None
        )
        if not isinstance(main_sha, str) or not re.fullmatch(r"[a-f0-9]{40}", main_sha):
            raise GitHubApiError(
                "default branch response did not include a full commit SHA"
            )
        selected = load_pull_requests(repo, token, args.limit, args.pr_number)
        records, stop_reason = inspect_inventory(
            selected,
            repo,
            token,
            main_sha,
            args.main_branch,
            quota_evidence=quota_evidence,
        )
    except GitHubRateLimitError as exc:
        stop_reason = "GITHUB_API_RATE_LIMIT"
        quota_evidence.update(exc.evidence)
    except (GitHubApiError, OSError, ValueError) as exc:
        print(
            f"Buddy PR triage failed closed: {redact_label(exc, 500)}", file=sys.stderr
        )
        return 2
    incomplete = bool(
        stop_reason
        or len(records) != len(selected)
        or any(row.get("status") == "INSPECTION_INCOMPLETE" for row in records)
    )
    report = build_report(
        selected,
        records,
        repository=repo,
        main_sha=main_sha,
        main_branch=args.main_branch,
    )
    report["inspection_stop_reason"] = stop_reason
    report["inspection_complete"] = not incomplete
    report["inspection_scope"] = (
        "event_associated_pr_only" if args.pr_number else "bounded_open_pr_sample"
    )
    report["repository_wide_complete"] = False
    report["requested_pr_number"] = args.pr_number
    report["sample_limit"] = 1 if args.pr_number else args.limit
    completed = {
        row.get("number")
        for row in records
        if row.get("status") != "INSPECTION_INCOMPLETE"
    }
    report["uninspected_or_incomplete_pr_numbers"] = [
        row.get("number") for row in selected if row.get("number") not in completed
    ]
    report["quota_evidence"] = quota_evidence or None
    try:
        json_path, md_path = write_report(report, args.output_dir)
    except (OSError, ValueError) as exc:
        print(
            f"Buddy PR triage could not preserve evidence: {redact_label(exc, 400)}",
            file=sys.stderr,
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
                "inspection_complete": report["inspection_complete"],
                "quota_evidence": report["quota_evidence"],
            },
            sort_keys=True,
        )
    )
    if incomplete:
        print(
            "Buddy PR triage incomplete; review the retained evidence.", file=sys.stderr
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
