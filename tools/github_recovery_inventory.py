"""Read-only, paginated GitHub inventory for the DreamCo recovery control plane.

The collector records repository branches, open pull requests, open issues, and
recent workflow runs. It never mutates GitHub state or attempts repairs.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from tools.github_api_safety import same_origin_open

API_VERSION = "2022-11-28"
# GitHub returns at most this many runs for one filtered search.
MAX_LISTED_RUNS = 1000


class GitHubApiError(RuntimeError):
    pass


def _next_link(header: str | None) -> str | None:
    if not header:
        return None
    for part in header.split(","):
        section = part.strip()
        if 'rel="next"' in section:
            left = section.find("<")
            right = section.find(">", left + 1)
            if left >= 0 and right > left:
                return section[left + 1 : right]
    return None


def _request(url: str, token: str, api_url: str) -> tuple[Any, str | None]:
    expected = urllib.parse.urlsplit(api_url)
    target = urllib.parse.urlsplit(url)
    if (
        expected.scheme != "https"
        or not expected.netloc
        or target.scheme != "https"
        or target.netloc != expected.netloc
    ):
        raise GitHubApiError(
            "Refusing to send the GitHub token to a different or non-HTTPS API origin"
        )
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": API_VERSION,
            "User-Agent": "DreamCo-Recovery-Inventory",
        },
    )
    try:
        with same_origin_open(req, expected.netloc, timeout=45) as response:
            payload = json.loads(response.read().decode("utf-8"))
            return payload, _next_link(response.headers.get("Link"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:1000]
        raise GitHubApiError(f"GitHub API returned HTTP {exc.code}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise GitHubApiError(f"GitHub API request failed: {exc}") from exc


def _paginate(
    endpoint: str, token: str, api_url: str
) -> tuple[list[dict[str, Any]], bool, int]:
    url = f"{api_url.rstrip('/')}/{endpoint.lstrip('/')}"
    records: list[dict[str, Any]] = []
    pages = 0
    expected_total: int | None = None
    seen: set[str] = set()
    while url:
        if url in seen:
            raise GitHubApiError(f"Pagination loop detected for {endpoint}")
        seen.add(url)
        payload, next_url = _request(url, token, api_url)
        if isinstance(payload, dict):
            if "workflow_runs" not in payload or not isinstance(
                payload.get("total_count"), int
            ):
                raise GitHubApiError(
                    f"Workflow-run response omitted its collection or total_count for {endpoint}"
                )
            items = payload["workflow_runs"]
            if expected_total is None:
                expected_total = payload["total_count"]
            elif expected_total != payload["total_count"]:
                raise GitHubApiError(
                    f"Workflow-run total_count changed during pagination for {endpoint}"
                )
        elif isinstance(payload, list):
            items = payload
        else:
            raise GitHubApiError(f"Unexpected response shape for {endpoint}")
        if not isinstance(items, list) or any(
            not isinstance(item, dict) for item in items
        ):
            raise GitHubApiError(f"Expected only object records for {endpoint}")
        records.extend(items)
        pages += 1
        url = next_url
    if expected_total is not None and len(records) != expected_total:
        raise GitHubApiError(
            f"Incomplete workflow-run pagination for {endpoint}: received {len(records)} of {expected_total}"
        )
    return records, True, pages


def _workflow_runs(
    prefix: str, token: str, api_url: str, start: dt.datetime, end: dt.datetime
) -> tuple[list[dict[str, Any]], bool, int]:
    """List every run in a closed window, halving it while GitHub would cut the list."""
    created = urllib.parse.quote(
        f"{start:%Y-%m-%dT%H:%M:%SZ}..{end:%Y-%m-%dT%H:%M:%SZ}", safe=""
    )
    endpoint = f"{prefix}/actions/runs?per_page=100&created={created}"
    payload, _ = _request(f"{api_url.rstrip('/')}/{endpoint}", token, api_url)
    total = payload.get("total_count") if isinstance(payload, dict) else None
    if not isinstance(total, int):
        raise GitHubApiError(
            f"Workflow-run response omitted total_count for {endpoint}"
        )
    if total < MAX_LISTED_RUNS:
        records, complete, pages = _paginate(endpoint, token, api_url)
        return records, complete, pages + 1
    middle = start + dt.timedelta(seconds=int((end - start).total_seconds()) // 2)
    if middle <= start:
        raise GitHubApiError(f"Too many workflow runs in one second for {endpoint}")
    early, early_complete, early_pages = _workflow_runs(
        prefix, token, api_url, start, middle
    )
    late, late_complete, late_pages = _workflow_runs(
        prefix, token, api_url, middle + dt.timedelta(seconds=1), end
    )
    return (
        early + late,
        early_complete and late_complete,
        early_pages + late_pages + 1,
    )


def _compact_branch(item: dict[str, Any]) -> dict[str, Any]:
    commit = item.get("commit") or {}
    return {
        "name": item.get("name"),
        "head_sha": commit.get("sha"),
        "protected": item.get("protected"),
    }


def _compact_pr(item: dict[str, Any]) -> dict[str, Any]:
    head, base = item.get("head") or {}, item.get("base") or {}
    return {
        "number": item.get("number"),
        "title": item.get("title"),
        "state": item.get("state"),
        "draft": item.get("draft"),
        "head_branch": head.get("ref"),
        "head_sha": (head.get("sha")),
        "base_branch": base.get("ref"),
        "base_sha": base.get("sha"),
        "updated_at": item.get("updated_at"),
        "html_url": item.get("html_url"),
    }


def _compact_issue(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "number": item.get("number"),
        "title": item.get("title"),
        "state": item.get("state"),
        "updated_at": item.get("updated_at"),
        "labels": [
            x.get("name") for x in item.get("labels", []) if isinstance(x, dict)
        ],
        "html_url": item.get("html_url"),
    }


def _compact_run(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item.get("id"),
        "name": item.get("name"),
        "workflow_id": item.get("workflow_id"),
        "event": item.get("event"),
        "status": item.get("status"),
        "conclusion": item.get("conclusion"),
        "head_branch": item.get("head_branch"),
        "head_sha": item.get("head_sha"),
        "created_at": item.get("created_at"),
        "html_url": item.get("html_url"),
    }


def _validate_records(
    branches: list[dict[str, Any]],
    prs: list[dict[str, Any]],
    issues: list[dict[str, Any]],
    runs: list[dict[str, Any]],
) -> None:
    def exact_sha(value: Any) -> bool:
        return (
            isinstance(value, str)
            and len(value) == 40
            and all(ch in "0123456789abcdef" for ch in value)
        )

    for item in branches:
        commit = item.get("commit") or {}
        if (
            not isinstance(item.get("name"), str)
            or not item["name"]
            or not exact_sha(commit.get("sha"))
        ):
            raise GitHubApiError(
                "Branch inventory contains a missing name or non-exact head SHA"
            )
        if not isinstance(item.get("protected"), bool):
            raise GitHubApiError(
                f"Branch {item['name']!r} omitted its protection state"
            )

    for item in prs:
        head, base = item.get("head") or {}, item.get("base") or {}
        if (
            not isinstance(item.get("number"), int)
            or not isinstance(head.get("ref"), str)
            or not head["ref"]
            or not exact_sha(head.get("sha"))
            or not isinstance(base.get("ref"), str)
            or not base["ref"]
            or not exact_sha(base.get("sha"))
        ):
            raise GitHubApiError(
                "Open pull-request inventory contains incomplete branch or commit identity"
            )

    for item in issues:
        if not isinstance(item.get("number"), int) or not isinstance(
            item.get("title"), str
        ):
            raise GitHubApiError(
                "Open issue inventory contains a missing number or title"
            )
        if not isinstance(item.get("labels", []), list):
            raise GitHubApiError(f"Issue #{item['number']} has malformed labels")

    for item in runs:
        if (
            not isinstance(item.get("id"), int)
            or not isinstance(item.get("workflow_id"), int)
            or not exact_sha(item.get("head_sha"))
            or not isinstance(item.get("name"), str)
            or not isinstance(item.get("status"), str)
        ):
            raise GitHubApiError(
                "Workflow-run inventory contains incomplete run identity or exact-head evidence"
            )


def collect(
    repository: str,
    token: str,
    api_url: str,
    since_days: int,
    source_commit_sha: str | None = None,
    source_head_sha: str | None = None,
    source_tree_sha: str | None = None,
) -> dict[str, Any]:
    if "/" not in repository:
        raise ValueError("repository must be owner/name")
    window_end = dt.datetime.now(dt.UTC).replace(microsecond=0)
    window_start = window_end - dt.timedelta(days=since_days)
    cutoff = f"{window_start:%Y-%m-%dT%H:%M:%SZ}"
    owner, name = repository.split("/", 1)
    prefix = f"repos/{owner}/{name}"
    branches, b_complete, b_pages = _paginate(
        f"{prefix}/branches?per_page=100", token, api_url
    )
    prs, p_complete, p_pages = _paginate(
        f"{prefix}/pulls?state=open&per_page=100", token, api_url
    )
    issues_all, i_complete, i_pages = _paginate(
        f"{prefix}/issues?state=open&per_page=100", token, api_url
    )
    runs, r_complete, r_pages = _workflow_runs(
        prefix, token, api_url, window_start, window_end
    )
    issues = [item for item in issues_all if "pull_request" not in item]
    _validate_records(branches, prs, issues, runs)
    now = dt.datetime.now(dt.UTC).isoformat().replace("+00:00", "Z")
    return {
        "schema_version": "1.1.0",
        "repository": repository,
        "source_commit_sha": source_commit_sha,
        "source_head_sha": source_head_sha or source_commit_sha,
        "source_tree_sha": source_tree_sha,
        "collected_at": now,
        "workflow_run_window_days": since_days,
        "workflow_run_cutoff": cutoff,
        "collection": {
            "branches": {
                "complete": b_complete,
                "pages": b_pages,
                "count": len(branches),
            },
            "open_pull_requests": {
                "complete": p_complete,
                "pages": p_pages,
                "count": len(prs),
            },
            "open_issues": {
                "complete": i_complete,
                "pages": i_pages,
                "count": len(issues),
            },
            "workflow_runs_in_window": {
                "complete": r_complete,
                "pages": r_pages,
                "count": len(runs),
            },
        },
        "branches": [_compact_branch(x) for x in branches],
        "open_pull_requests": [_compact_pr(x) for x in prs],
        "open_issues": [_compact_issue(x) for x in issues],
        "workflow_runs": [_compact_run(x) for x in runs],
        "safety": {
            "mode": "read_only",
            "mutations_performed": False,
            "branch_divergence_source": "tools/buddy_branch_recovery.py; this API snapshot does not calculate ahead/behind",
            "repair_policy": "Triage and propose isolated fixes; never force-push, rebase, delete, merge, deploy, or alter secrets automatically.",
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", default=os.environ.get("GITHUB_REPOSITORY"))
    parser.add_argument(
        "--api-url", default=os.environ.get("GITHUB_API_URL", "https://api.github.com")
    )
    parser.add_argument(
        "--token", default=os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    )
    parser.add_argument("--since-days", type=int, default=90)
    parser.add_argument(
        "--output",
        default="artifacts/production-readiness/github-recovery-inventory.json",
    )
    args = parser.parse_args(argv)
    if not args.repository or not args.token:
        parser.error("--repository and GH_TOKEN/GITHUB_TOKEN are required")
    if args.since_days < 1:
        parser.error("--since-days must be positive")
    try:

        def git_sha(revision: str) -> str:
            completed = subprocess.run(
                ["git", "rev-parse", revision],
                text=True,
                capture_output=True,
                check=False,
                timeout=30,
            )
            value = completed.stdout.strip()
            if (
                completed.returncode
                or len(value) != 40
                or any(ch not in "0123456789abcdef" for ch in value)
            ):
                raise ValueError(f"could not resolve exact Git SHA for {revision}")
            return value

        source_commit_sha = os.environ.get("GITHUB_SHA") or git_sha("HEAD")
        source_head_sha = os.environ.get("GITHUB_SOURCE_HEAD_SHA") or source_commit_sha
        source_tree_sha = git_sha("HEAD^{tree}")
        for label, value in (
            ("source commit", source_commit_sha),
            ("source head", source_head_sha),
            ("source tree", source_tree_sha),
        ):
            if len(value) != 40 or any(ch not in "0123456789abcdef" for ch in value):
                raise ValueError(f"{label} is not an exact Git SHA")
        result = collect(
            args.repository,
            args.token,
            args.api_url,
            args.since_days,
            source_commit_sha,
            source_head_sha,
            source_tree_sha,
        )
    except (GitHubApiError, ValueError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    target = pathlib.Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(result["collection"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
