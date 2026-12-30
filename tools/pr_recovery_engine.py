#!/usr/bin/env python3
"""Build an evidence-backed queue for PRs that need recovery onto current main."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from typing import Any

SENSITIVE_PREFIXES = (".github/workflows/", ".github/actions/")
GH_ATTEMPTS = 3
TRANSIENT_GH_ERROR = re.compile(r"\bHTTP 50[234]\b")
SENSITIVE_EXACT = (".github/dependabot.yml", "CODEOWNERS")
PR_QUERY = """
query($owner: String!, $name: String!, $count: Int!, $cursor: String) {
  repository(owner: $owner, name: $name) {
    pullRequests(states: OPEN, first: $count, after: $cursor,
                 orderBy: {field: CREATED_AT, direction: ASC}) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        number title headRefName headRefOid baseRefName baseRefOid
        mergeable isDraft changedFiles state headRepository { nameWithOwner } url
      }
    }
  }
}
"""


class InventoryError(RuntimeError):
    """A complete, trustworthy recovery inventory was not obtained."""


class GitHubCliError(InventoryError):
    """A gh command failed; the message carries the class of failure, not raw output."""


@dataclass
class Candidate:
    number: int
    title: str
    source_repo: str
    head_branch: str
    head_sha: str
    base_branch: str
    base_sha: str
    mergeable: str | None
    draft: bool
    changed_files: int
    reason: list[str]
    status: str
    diff_stat: str = ""
    conflict_check: str = "unknown"
    already_present: bool = False
    details: str = ""
    sensitive_paths: list[str] | None = None


def run(args: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, text=True, capture_output=True, check=check)


def gh_json(args: list[str]) -> Any:
    # The GitHub CLI previously swallowed stderr inside CalledProcessError. Report
    # the actionable class, not raw output (which may contain private metadata).
    # Only gateway errors are retried: rate limits and permission errors do not
    # clear within seconds, so every other failure stops the run.
    for attempt in range(1, GH_ATTEMPTS + 1):
        try:
            result = subprocess.run(
                ["gh", *args], text=True, capture_output=True, check=False, timeout=60
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise GitHubCliError(
                f"GitHub CLI unavailable: {type(exc).__name__}"
            ) from None
        if not result.returncode:
            break
        transient = TRANSIENT_GH_ERROR.search(result.stderr)
        if transient and attempt < GH_ATTEMPTS:
            time.sleep(5 * attempt)
            continue
        error = result.stderr.lower()
        if "rate limit" in error or "http 429" in error:
            reason = "GitHub API rate limited"
        elif (
            "http 401" in error or "authentication" in error or "gh auth login" in error
        ):
            reason = "GitHub authentication unavailable"
        elif "http 403" in error or "resource not accessible" in error:
            reason = "GitHub API access forbidden"
        elif "unknown json field" in error or "unknown field" in error:
            reason = "GitHub query field unsupported"
        elif transient:
            reason = (
                f"GitHub gateway error {transient.group(0)} after {attempt} attempts"
            )
        else:
            reason = f"GitHub CLI exited {result.returncode}"
        raise GitHubCliError(reason)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        raise InventoryError("GitHub CLI returned malformed JSON") from None


def fetch_open_prs(repo: str, limit: int) -> list[dict[str, Any]]:
    """Use API fields directly, independent of gh pr list's version-specific fields.

    Cursor pagination detects incomplete/changing inventories rather than
    treating an absent page or exceeded bound as an empty recovery queue.
    """
    if (
        not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo)
        or not 1 <= limit <= 1000
    ):
        raise InventoryError("Valid repository and limit 1..1000 required")
    owner, name = repo.split("/")
    items: list[dict[str, Any]] = []
    seen: set[int] = set()
    cursors: set[str] = set()
    cursor = None
    expected = None
    for _ in range((limit + 99) // 100):
        args = [
            "api",
            "graphql",
            "-f",
            f"query={PR_QUERY}",
            "-f",
            f"owner={owner}",
            "-f",
            f"name={name}",
            "-F",
            f"count={min(100, limit - len(items))}",
        ]
        if cursor is not None:
            args += ["-f", f"cursor={cursor}"]
        payload = gh_json(args)
        if not isinstance(payload, dict) or payload.get("errors"):
            raise InventoryError(
                "GitHub GraphQL returned errors or an invalid response"
            )
        try:
            page = payload["data"]["repository"]["pullRequests"]
            total, nodes, info = page["totalCount"], page["nodes"], page["pageInfo"]
            has_next, cursor = info["hasNextPage"], info["endCursor"]
        except (KeyError, TypeError):
            raise InventoryError("GitHub pull request page is incomplete") from None
        if (
            type(total) is not int
            or total < 0
            or not isinstance(nodes, list)
            or type(has_next) is not bool
            or len(nodes) > min(100, limit - len(items))
        ):
            raise InventoryError("GitHub pull request page has invalid metadata")
        if expected is None:
            expected = total
        if total != expected or total > limit:
            raise InventoryError(
                "Open PR inventory changed or exceeds inspection limit"
            )
        for node in nodes:
            if not isinstance(node, dict):
                raise InventoryError("GitHub returned an invalid PR row")
            number = node.get("number")
            if (
                type(number) is not int
                or number <= 0
                or number in seen
                or node.get("state") != "OPEN"
                or type(node.get("isDraft")) is not bool
                or node.get("mergeable") not in {"MERGEABLE", "CONFLICTING", "UNKNOWN"}
                or not isinstance(node.get("title"), str)
                or not isinstance(node.get("baseRefName"), str)
                or not isinstance(node.get("headRefName"), str)
                or type(node.get("changedFiles")) is not int
                or node["changedFiles"] < 0
                or not isinstance(node.get("headRefOid"), str)
                or not isinstance(node.get("baseRefOid"), str)
            ):
                raise InventoryError(
                    "Open PR inventory contains a duplicate or invalid row"
                )
            seen.add(number)
            items.append(node)
        if not has_next:
            if len(items) != expected:
                raise InventoryError(
                    "Open PR inventory ended before the reported total"
                )
            return items
        if not nodes or not isinstance(cursor, str) or not cursor or cursor in cursors:
            raise InventoryError("Open PR inventory pagination did not advance")
        cursors.add(cursor)
    raise InventoryError("Open PR inventory reached its page limit")


def recovery_reasons(item: dict[str, Any]) -> list[str]:
    reasons = []
    if item.get("mergeable") == "CONFLICTING":
        reasons.append("github reports merge conflict")
    elif item.get("mergeable") != "MERGEABLE":
        reasons.append("github mergeability is unknown")
    if item.get("isDraft"):
        reasons.append("draft")
    base = item.get("baseRefName")
    if base != "main":
        reasons.append(f"base is {base or 'unknown'}, not main")
    return reasons


def sensitive(paths: list[str]) -> list[str]:
    return [
        p for p in paths if p.startswith(SENSITIVE_PREFIXES) or p in SENSITIVE_EXACT
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--repo",
        default=os.environ.get("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots"),
    )
    parser.add_argument("--limit", type=int, default=1000)
    parser.add_argument("--output", default="pr-recovery-queue.json")
    args = parser.parse_args()

    try:
        prs = fetch_open_prs(args.repo, args.limit)
    except InventoryError as exc:
        # Replace any stale local queue with explicit blocked evidence, and fail
        # the job so a subsequent write/replay step cannot consume it.
        payload = {
            "schema_version": "2.1.0",
            "repository": args.repo,
            "base": "main",
            "coverage_complete": False,
            "error": str(exc),
            "candidates": [],
            "summary": {"open_prs_scanned": 0, "candidates": 0},
        }
        with open(args.output, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, sort_keys=True)
            fh.write("\n")
        print(f"PR recovery inventory blocked: {exc}", file=sys.stderr)
        return 1
    candidates: list[Candidate] = []
    for item in prs:
        mergeable = item.get("mergeable")
        draft = bool(item.get("isDraft"))
        base_branch = item.get("baseRefName") or ""
        reasons = recovery_reasons(item)
        if not reasons:
            continue
        head_repo = item.get("headRepository")
        source = (
            head_repo.get("nameWithOwner", "") if isinstance(head_repo, dict) else ""
        )
        candidate = Candidate(
            item["number"],
            item["title"],
            source,
            item.get("headRefName") or "",
            item.get("headRefOid") or "",
            base_branch,
            item.get("baseRefOid") or "",
            mergeable,
            draft,
            int(item.get("changedFiles") or 0),
            reasons,
            "queued",
        )
        if mergeable == "UNKNOWN":
            candidate.status, candidate.details = (
                "blocked",
                "GitHub has not resolved mergeability",
            )
            candidates.append(candidate)
            continue
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", source):
            candidate.status, candidate.details = (
                "blocked",
                "missing or invalid head repository",
            )
            candidates.append(candidate)
            continue
        if not re.fullmatch(r"[0-9a-f]{40}", candidate.head_sha) or not re.fullmatch(
            r"[0-9a-f]{40}", candidate.base_sha
        ):
            candidate.status, candidate.details = (
                "blocked",
                "missing or invalid head/base SHA",
            )
            candidates.append(candidate)
            continue
        fetched = run(
            [
                "git",
                "fetch",
                "--no-tags",
                f"https://github.com/{source}.git",
                candidate.head_sha,
            ],
            check=False,
        )
        if fetched.returncode != 0:
            candidate.status, candidate.details = (
                "blocked",
                "source head could not be fetched",
            )
            candidates.append(candidate)
            continue
        contained = run(
            ["git", "merge-base", "--is-ancestor", candidate.head_sha, "main"],
            check=False,
        )
        if contained.returncode == 0:
            (
                candidate.status,
                candidate.already_present,
                candidate.conflict_check,
                candidate.details,
            ) = (
                "already_present",
                True,
                "not_needed",
                "head commit is already an ancestor of main",
            )
            candidates.append(candidate)
            continue
        if contained.returncode != 1:
            candidate.status, candidate.details = (
                "blocked",
                "unable to prove source ancestry",
            )
            candidates.append(candidate)
            continue
        names = run(
            ["git", "diff", "--name-only", "-z", f"main...{candidate.head_sha}"],
            check=False,
        )
        if names.returncode != 0:
            candidate.status, candidate.details = (
                "blocked",
                "unable to inspect changed paths",
            )
            candidates.append(candidate)
            continue
        paths = [p for p in names.stdout.split("\0") if p]
        candidate.sensitive_paths = sensitive(paths)
        if candidate.sensitive_paths:
            candidate.status = "blocked_sensitive"
            candidate.details = "automatic replay is disabled for workflow/ownership configuration changes; require explicit human review"
            candidates.append(candidate)
            continue
        diff = run(
            ["git", "diff", "--stat", f"main...{candidate.head_sha}"], check=False
        )
        candidate.diff_stat = (diff.stdout or "").strip()
        if diff.returncode != 0:
            candidate.status, candidate.details = (
                "blocked",
                (diff.stderr or "unable to compute diff")[-4000:],
            )
            candidates.append(candidate)
            continue
        patch = run(
            ["git", "diff", "--binary", f"main...{candidate.head_sha}"], check=False
        )
        if patch.returncode != 0 or not patch.stdout:
            candidate.status, candidate.conflict_check, candidate.details = (
                "blocked",
                "no_diff",
                "no replayable diff was produced",
            )
            candidates.append(candidate)
            continue
        applied = subprocess.run(
            ["git", "apply", "--3way", "--check"],
            input=patch.stdout,
            text=True,
            capture_output=True,
            check=False,
        )
        if applied.returncode == 0:
            candidate.status, candidate.conflict_check = "replayable", "clean"
        else:
            candidate.status, candidate.conflict_check, candidate.details = (
                "blocked_conflict",
                "conflict",
                (applied.stderr or applied.stdout or "patch conflict")[-4000:],
            )
        candidates.append(candidate)

    payload = {
        "schema_version": "2.1.0",
        "repository": args.repo,
        "base": "main",
        "coverage_complete": True,
        "generated_by": "tools/pr_recovery_engine.py",
        "policy": {
            "preserve_main": True,
            "preserve_all_source_changes": True,
            "never_force_resolve": True,
            "never_discard_conflicting_changes": True,
            "never_close_source_pr_automatically": True,
            "skip_exactly_present_heads": True,
            "block_sensitive_paths": True,
            "replacement_target": "main",
        },
        "summary": {
            "open_prs_scanned": len(prs),
            "candidates": len(candidates),
            "replayable": sum(c.status == "replayable" for c in candidates),
            "blocked_conflict": sum(c.status == "blocked_conflict" for c in candidates),
            "blocked_sensitive": sum(
                c.status == "blocked_sensitive" for c in candidates
            ),
            "already_present": sum(c.status == "already_present" for c in candidates),
            "blocked": sum(c.status == "blocked" for c in candidates),
        },
        "candidates": [asdict(c) for c in candidates],
    }
    with open(args.output, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print(json.dumps(payload["summary"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
