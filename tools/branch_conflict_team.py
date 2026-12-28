#!/usr/bin/env python3
"""Conservative PR branch refresh. Never resolves conflicts or rewrites branches.

Only same-repository PRs targeting main with a clean mergeability result may be
updated, and only through GitHub's expected-head-SHA update-branch endpoint.
Conflicts, protected-path changes, forks, and uncertain states are preserved
for human review. This tool never pushes, force-pushes, merges, or deletes.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

API = "https://api.github.com"
MAX_PAGES = 50
PROTECTED_PREFIXES = (
    ".github/workflows/", ".github/actions/", "migrations/", "secrets/",
    "keys/", "certificates/", "artifacts/telemetry/", "artifacts/model-fleet/",
)
PROTECTED_EXACT = {
    "scripts/verify_build_state.py", "scripts/buddy_self_healer.py",
    "tools/buddy_safe_repair.py", "tools/pr_recovery_engine.py",
    "config/model-fleet-120-registry.json", "config/masterbot-65-registry.json",
    "config/domain-55-training-registry.json",
}


class GitHubAPIError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def protected_path(path: str) -> bool:
    normalized = path.replace("\\", "/").lstrip("/")
    return normalized in PROTECTED_EXACT or any(normalized.startswith(p) for p in PROTECTED_PREFIXES)


def request_json(path: str, token: str, method: str = "GET", body: dict[str, Any] | None = None) -> Any:
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(API + path, data=data, method=method)
    request.add_header("Accept", "application/vnd.github+json")
    request.add_header("X-GitHub-Api-Version", "2022-11-28")
    request.add_header("User-Agent", "dreamco-safe-pr-refresh")
    request.add_header("Authorization", f"Bearer {token}")
    if body is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        # Do not echo raw response bodies; they can contain repository metadata.
        raise GitHubAPIError(exc.code, f"GitHub API returned HTTP {exc.code} for {method} {path}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"GitHub API transport error: {exc.reason}") from exc


def paginated(token: str, path: str) -> tuple[list[dict[str, Any]], bool, int]:
    items: list[dict[str, Any]] = []
    for page in range(1, MAX_PAGES + 1):
        separator = "&" if "?" in path else "?"
        payload = request_json(f"{path}{separator}per_page=100&page={page}", token)
        if not isinstance(payload, list):
            raise RuntimeError(f"Expected a list response for {path}")
        items.extend(item for item in payload if isinstance(item, dict))
        if len(payload) < 100:
            return items, True, page
    return items, False, MAX_PAGES


def classify_pr(pr: dict[str, Any], changed_files: list[str], behind_by: int) -> tuple[str, str]:
    number = pr.get("number")
    if pr.get("state") != "open":
        return "SKIP_NOT_OPEN", "Pull request is not open."
    base = pr.get("base") or {}
    head = pr.get("head") or {}
    if base.get("ref") != "main":
        return "SKIP_NON_MAIN_BASE", "Only PRs targeting main are eligible."
    head_repo = head.get("repo") or {}
    if not head_repo or head_repo.get("full_name") != (pr.get("base") or {}).get("repo", {}).get("full_name"):
        return "SKIP_FORK", "Fork or unavailable head repository requires human review."
    if any(protected_path(path) for path in changed_files):
        return "SKIP_PROTECTED_PATH", "PR changes a protected workflow, security, evidence, or model-contract path."
    if int(behind_by) <= 0:
        return "CURRENT_WITH_MAIN", "No base-branch commits are missing."
    if pr.get("mergeable") is not True:
        return "HUMAN_REVIEW_REQUIRED", "GitHub has not confirmed a clean mergeable state."
    if pr.get("mergeable_state") in {"dirty", "unknown", "unstable", "blocked"}:
        return "HUMAN_REVIEW_REQUIRED", f"Mergeability state is {pr.get('mergeable_state')}."
    return "SAFE_TO_UPDATE_BRANCH", "Same-repository PR is cleanly mergeable and behind main."


def reconcile(repo: str, token: str, apply: bool, max_updates: int) -> dict[str, Any]:
    pulls, complete, pages = paginated(token, f"/repos/{repo}/pulls?state=open&sort=updated&direction=desc")
    results: list[dict[str, Any]] = []
    updates_requested = 0
    for pr in pulls:
        number = int(pr["number"])
        base = pr.get("base") or {}
        head = pr.get("head") or {}
        base_sha = base.get("sha")
        head_sha = head.get("sha")
        if base.get("ref") != "main" or not base_sha or not head_sha:
            continue
        compare = request_json(f"/repos/{repo}/compare/{base_sha}...{head_sha}", token)
        behind_by = int(compare.get("behind_by", 0))
        if behind_by <= 0:
            continue
        files, files_complete, file_pages = paginated(token, f"/repos/{repo}/pulls/{number}/files")
        if not files_complete:
            results.append({"pr": number, "action": "INCOMPLETE_FILE_SCAN", "behind_by": behind_by})
            continue
        paths = sorted({str(item.get("filename", "")) for item in files if item.get("filename")})
        action, reason = classify_pr(pr, paths, behind_by)
        item: dict[str, Any] = {
            "pr": number, "title": pr.get("title", ""), "url": pr.get("html_url", ""),
            "head_sha_before": head_sha, "base_sha": base_sha, "behind_by": behind_by,
            "changed_files": len(paths), "file_pages": file_pages, "action": action, "reason": reason,
        }
        if action == "SAFE_TO_UPDATE_BRANCH" and apply and updates_requested < max_updates:
            updates_requested += 1
            try:
                request_json(
                    f"/repos/{repo}/pulls/{number}/update-branch", token, method="PUT",
                    body={"expected_head_sha": head_sha},
                )
                item["action"] = "UPDATE_REQUESTED"
                item["tests"] = "GitHub synchronize event should trigger the PR's configured checks; exact-head results must be re-read before declaring success."
            except GitHubAPIError as exc:
                item["action"] = "CONFLICT_REQUIRES_HUMAN" if exc.status in {409, 422} else "UPDATE_FAILED"
                item["reason"] = str(exc)
        elif action == "SAFE_TO_UPDATE_BRANCH":
            item["action"] = "DRY_RUN_ELIGIBLE" if not apply else "DEFERRED_UPDATE_LIMIT"
        results.append(item)
    return {
        "schema": "dreamco.safe_pr_refresh.v1",
        "repository": repo,
        "mode": "apply" if apply else "dry_run",
        "coverage": {"open_prs": len(pulls), "pages": pages, "complete": complete},
        "updates_requested": updates_requested,
        "policy": {
            "no_force_push": True, "no_local_merge": True, "no_ours_theirs": True,
            "no_auto_merge": True, "no_branch_delete": True, "no_issue_close": True,
            "protected_paths_require_human": True, "expected_head_sha_required": True,
        },
        "results": results,
        "limitations": [
            "A requested branch update is not proof that tests passed.",
            "PR CI must run on the new exact head SHA; failures and conflicts remain open for repair or human review.",
            "This tool does not resolve semantic conflicts, merge pull requests, deploy, or delete branches.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots"))
    parser.add_argument("--apply", action="store_true", help="Request safe GitHub update-branch operations.")
    parser.add_argument("--max-updates", type=int, default=10)
    parser.add_argument("--output", default="reports/buddy-safe-pr-refresh.json")
    args = parser.parse_args()
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        parser.error("GH_TOKEN or GITHUB_TOKEN is required.")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repo):
        parser.error("--repo must be owner/name.")
    if args.max_updates < 1 or args.max_updates > 25:
        parser.error("--max-updates must be between 1 and 25.")
    report = reconcile(args.repo, token, args.apply, args.max_updates)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "mode": report["mode"], "open_prs_scanned": report["coverage"]["open_prs"],
        "coverage_complete": report["coverage"]["complete"], "updates_requested": report["updates_requested"],
        "outcomes": {key: sum(row["action"] == key for row in report["results"]) for key in sorted({row["action"] for row in report["results"]})},
    }, sort_keys=True))
    if not report["coverage"]["complete"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
