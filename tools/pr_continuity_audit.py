#!/usr/bin/env python3
"""Read-only daily audit that checks whether PR work is still represented on main.

This is a continuity audit, not a merge or cleanup tool. It never closes PRs,
deletes branches, rewrites refs, or treats title similarity as proof of duplication.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PAGE_SIZE = 100
MAX_PAGES = 50


def gh_json(endpoint: str) -> Any:
    proc = subprocess.run(["gh", "api", endpoint], text=True, capture_output=True, timeout=45, check=False)
    if proc.returncode:
        raise RuntimeError(f"GitHub API request failed ({proc.returncode}): {proc.stderr[-1000:]}")
    return json.loads(proc.stdout or "null")


def gh_pages(endpoint: str, max_pages: int = MAX_PAGES) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    items: list[dict[str, Any]] = []
    complete = False
    pages_read = 0
    for page in range(1, max_pages + 1):
        separator = "&" if "?" in endpoint else "?"
        payload = gh_json(f"{endpoint}{separator}per_page={PAGE_SIZE}&page={page}")
        if not isinstance(payload, list):
            raise RuntimeError(f"Expected a list response from {endpoint}")
        items.extend(item for item in payload if isinstance(item, dict))
        pages_read = page
        if len(payload) < PAGE_SIZE:
            complete = True
            break
    return items, {"pages_read": pages_read, "items_returned": len(items), "complete": complete}


def git_ancestor(sha: str, base_ref: str) -> bool:
    if not sha:
        return False
    object_check = subprocess.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"], capture_output=True, text=True, check=False)
    if object_check.returncode != 0:
        return False
    proc = subprocess.run(["git", "merge-base", "--is-ancestor", sha, base_ref], capture_output=True, text=True, check=False)
    if proc.returncode not in (0, 1):
        raise RuntimeError(f"Unable to compare commit {sha[:12]} with {base_ref}: {proc.stderr[-800:]}")
    return proc.returncode == 0


def local_branch_exists(branch: str) -> bool:
    if not branch or branch.startswith("-"):
        return False
    ref = f"refs/remotes/origin/{branch}"
    proc = subprocess.run(["git", "show-ref", "--verify", "--quiet", ref], capture_output=True, text=True, check=False)
    return proc.returncode == 0


def classify_preservation(
    state: str,
    merged: bool,
    same_repository: bool,
    branch_exists: bool,
    head_reachable: bool,
    merge_reachable: bool,
) -> str:
    if state == "open":
        if same_repository and not branch_exists:
            return "OPEN_HEAD_BRANCH_MISSING"
        return "OPEN_WORK_RETAINED"
    if merged:
        return "MERGED_COMMIT_REACHABLE_IN_MAIN" if merge_reachable else "MERGED_COMMIT_NOT_IN_MAIN"
    if head_reachable:
        return "CLOSED_HEAD_REACHABLE_IN_MAIN"
    if same_repository and branch_exists:
        return "CLOSED_BRANCH_RETAINED_NOT_MERGED"
    return "CLOSED_UNMERGED_WORK_NOT_FOUND"


def git_diff_changed_files(base_sha: str, head_sha: str, repo_root: Path | None = None) -> list[str]:
    """Return the complete changed-path list from two locally available commits."""
    if not re.fullmatch(r"[0-9a-f]{40}", base_sha) or not re.fullmatch(r"[0-9a-f]{40}", head_sha):
        raise RuntimeError("PR base/head SHA is missing or malformed")
    proc = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", f"{base_sha}...{head_sha}"],
        cwd=repo_root, capture_output=True, text=True, check=False, timeout=60,
    )
    if proc.returncode:
        raise RuntimeError(f"local PR diff failed: {proc.stderr[-800:]}")
    return sorted({line.strip() for line in proc.stdout.splitlines() if line.strip()})


def git_fetch_pr_commits(number: int, base_sha: str, head_sha: str) -> None:
    """Fetch GitHub's stable pull/<number>/head ref and ensure it matches the API snapshot."""
    if type(number) is not int or number <= 0:
        raise RuntimeError("PR number is invalid")
    if not re.fullmatch(r"[0-9a-f]{40}", base_sha) or not re.fullmatch(r"[0-9a-f]{40}", head_sha):
        raise RuntimeError("PR base/head SHA is missing or malformed")
    head_fetch = subprocess.run(
        ["git", "fetch", "--no-tags", "origin", f"refs/pull/{number}/head"],
        text=True, capture_output=True, check=False, timeout=90,
    )
    if head_fetch.returncode:
        raise RuntimeError(f"could not fetch pull/{number}/head: {head_fetch.stderr[-800:]}")
    fetched = subprocess.run(["git", "rev-parse", "FETCH_HEAD"], text=True, capture_output=True, check=False, timeout=15)
    if fetched.returncode or fetched.stdout.strip() != head_sha:
        raise RuntimeError("PR head changed during audit or fetched head does not match the API snapshot")
    base_check = subprocess.run(["git", "cat-file", "-e", f"{base_sha}^{{commit}}"], capture_output=True, text=True, check=False, timeout=15)
    if base_check.returncode:
        base_fetch = subprocess.run(["git", "fetch", "--no-tags", "origin", base_sha], text=True, capture_output=True, check=False, timeout=90)
        if base_fetch.returncode:
            raise RuntimeError(f"could not fetch PR base commit: {base_fetch.stderr[-800:]}")


def pull_request_changed_files(repo: str, number: int, base_sha: str, head_sha: str, max_pages: int = MAX_PAGES):
    """Prefer GitHub's files API; fall back to a commit-pinned local diff on API errors such as HTTP 422."""
    api_error = None
    try:
        files, coverage = gh_pages(f"repos/{repo}/pulls/{number}/files", max_pages)
        if coverage["complete"]:
            return files, coverage, "github_api", None
        api_error = "GitHub files API pagination reached its configured cap"
    except Exception as exc:
        api_error = f"GitHub files API unavailable: {type(exc).__name__}: {str(exc)[:500]}"
    try:
        git_fetch_pr_commits(number, base_sha, head_sha)
        paths = git_diff_changed_files(base_sha, head_sha)
        files = [{"filename": path} for path in paths]
        coverage = {"pages_read": 0, "items_returned": len(files), "complete": True, "method": "git_diff_fallback"}
        return files, coverage, "git_diff_fallback", api_error
    except Exception as exc:
        fallback_error = f"Git diff fallback unavailable: {type(exc).__name__}: {str(exc)[:500]}"
        coverage = {"pages_read": 0, "items_returned": 0, "complete": False, "method": "unavailable"}
        return [], coverage, "unavailable", f"{api_error}; {fallback_error}"

def audit(repo: str, base_ref: str = "origin/main", max_pages: int = MAX_PAGES) -> dict[str, Any]:
    pulls, pr_coverage = gh_pages(f"repos/{repo}/pulls?state=all&sort=updated&direction=desc", max_pages)
    records: list[dict[str, Any]] = []
    incomplete_file_prs: list[int] = []
    for pr in pulls:
        number = int(pr["number"])
        head = pr.get("head") or {}
        base = pr.get("base") or {}
        head_repo = (head.get("repo") or {}).get("full_name")
        same_repository = head_repo == repo
        branch = head.get("ref", "")
        head_sha = head.get("sha", "")
        merge_sha = pr.get("merge_commit_sha") or ""
        branch_exists = local_branch_exists(branch) if same_repository else False
        head_reachable = git_ancestor(head_sha, base_ref)
        merge_reachable = git_ancestor(merge_sha, base_ref) if pr.get("merged_at") else False
        preservation = classify_preservation(
            pr.get("state", ""),
            bool(pr.get("merged_at")),
            same_repository,
            branch_exists,
            head_reachable,
            merge_reachable,
        )
        files, file_coverage, file_scan_method, file_scan_error = pull_request_changed_files(
            repo, number, base.get("sha", ""), head_sha, max_pages
        )
        if not file_coverage["complete"]:
            incomplete_file_prs.append(number)
        records.append({
            "number": number,
            "title": pr.get("title", ""),
            "url": pr.get("html_url", ""),
            "state": pr.get("state", ""),
            "merged_at": pr.get("merged_at"),
            "merge_commit_sha": merge_sha or None,
            "head_sha": head_sha or None,
            "head_branch": branch or None,
            "head_repository": head_repo,
            "base_branch": base.get("ref"),
            "base_sha": base.get("sha"),
            "changed_files": sorted({item.get("filename", "") for item in files if item.get("filename")}),
            "file_scan_complete": file_coverage["complete"],
            "file_scan_method": file_scan_method,
            "file_scan_error": file_scan_error,
            "head_reachable_in_main": head_reachable,
            "merge_commit_reachable_in_main": merge_reachable,
            "same_repository_head_branch_exists": branch_exists if same_repository else None,
            "preservation_status": preservation,
            "requires_owner_review": preservation in {
                "OPEN_HEAD_BRANCH_MISSING",
                "MERGED_COMMIT_NOT_IN_MAIN",
                "CLOSED_UNMERGED_WORK_NOT_FOUND",
            },
        })

    statuses: dict[str, int] = {}
    for item in records:
        key = item["preservation_status"]
        statuses[key] = statuses.get(key, 0) + 1
    files_complete = not incomplete_file_prs
    complete = pr_coverage["complete"] and files_complete
    return {
        "schema": "dreamco.pr_work_preservation_audit.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repository": repo,
        "base_ref": base_ref,
        "coverage_status": "COMPLETE" if complete else "INCOMPLETE",
        "coverage": {
            "pull_requests": pr_coverage,
            "changed_file_scans_complete": files_complete,
            "incomplete_file_scan_pr_numbers": incomplete_file_prs,
        },
        "summary": {
            "pull_requests_scanned": len(records),
            "open_pull_requests": sum(item["state"] == "open" for item in records),
            "merged_pull_requests": sum(bool(item["merged_at"]) for item in records),
            "closed_unmerged_pull_requests": sum(item["state"] == "closed" and not item["merged_at"] for item in records),
            "owner_review_required": sum(bool(item["requires_owner_review"]) for item in records),
            "preservation_status_counts": statuses,
        },
        "policy": {
            "read_only": True,
            "no_branch_deletion": True,
            "no_pr_closure": True,
            "no_force_push": True,
            "no_merge": True,
            "no_conflict_resolution": True,
            "closed_prs_are_not_assumed_merged": True,
        },
        "pull_requests": records,
        "limitations": [
            f"Pull request inventory is capped at {max_pages * PAGE_SIZE}; a cap hit sets coverage_status=INCOMPLETE.",
            "A merged commit being an ancestor proves the merge commit is in main history; changed-file presence is reported separately and does not prove every historical hunk remains unchanged.",
            "Closed unmerged PRs whose head is not in main and whose same-repository branch is absent are preservation-risk candidates, not automatically discarded.",
            "Fork branches are not fetched into this repository and are not mislabeled as missing.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots"))
    parser.add_argument("--base-ref", default="origin/main")
    parser.add_argument("--max-pages", type=int, default=MAX_PAGES)
    parser.add_argument("--output", default="reports/pr-work-preservation-audit.json")
    args = parser.parse_args()
    if not 1 <= args.max_pages <= MAX_PAGES:
        parser.error(f"--max-pages must be between 1 and {MAX_PAGES}")
    report = audit(args.repo, args.base_ref, args.max_pages)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"coverage_status": report["coverage_status"], **report["summary"]}, sort_keys=True))
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
            stream.write("# Daily PR work-preservation audit\n\n")
            stream.write(f"- Coverage: **{report['coverage_status']}**\n")
            stream.write(f"- PRs scanned: **{report['summary']['pull_requests_scanned']}**\n")
            stream.write(f"- Owner review required: **{report['summary']['owner_review_required']}**\n")
            stream.write(f"- Dispositions: `{json.dumps(report['summary']['preservation_status_counts'], sort_keys=True)}`\n")
    return 0 if report["coverage_status"] == "COMPLETE" else 2


if __name__ == "__main__":
    raise SystemExit(main())
