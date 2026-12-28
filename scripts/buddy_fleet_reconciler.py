#!/usr/bin/env python3
"""Inventory Buddy's GitHub branch fleet and prepare explicitly approved safe cleanup.

Default mode is read-only. A branch is only eligible for deletion when it is
unprotected, has no open PR, has a PR merged into the configured default branch,
and GitHub's compare API proves it has zero commits ahead of that default branch.
No branch is deleted unless --apply, --confirm-main-sha, and an explicit
--allow-delete entry are all supplied.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping


class GitHubApiError(RuntimeError):
    """A GitHub API request failed without exposing response secrets."""


class GitHubApi:
    def __init__(self, repository: str, token: str | None = None) -> None:
        if "/" not in repository:
            raise ValueError("repository must use owner/name form")
        self.owner, self.name = repository.split("/", 1)
        self.base = f"https://api.github.com/repos/{self.owner}/{self.name}"
        self.token = token or os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")

    def request(self, path: str, *, method: str = "GET") -> Any:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "DreamCo-Buddy-Fleet-Reconciler",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        request = urllib.request.Request(self.base + path, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read()
                if not raw:
                    return None
                return json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise GitHubApiError(f"github_api_http_{exc.code}:{method}:{path.split('?')[0]}") from exc
        except (urllib.error.URLError, TimeoutError, UnicodeError, json.JSONDecodeError) as exc:
            raise GitHubApiError(f"github_api_request_failed:{method}:{path.split('?')[0]}") from exc

    def paginate(self, endpoint: str) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        page = 1
        while True:
            separator = "&" if "?" in endpoint else "?"
            rows = self.request(f"{endpoint}{separator}per_page=100&page={page}")
            if not isinstance(rows, list):
                raise GitHubApiError(f"github_api_expected_array:{endpoint}")
            result.extend(row for row in rows if isinstance(row, dict))
            if len(rows) < 100:
                return result
            page += 1

    def branches(self) -> list[dict[str, Any]]:
        return self.paginate("/branches")

    def pull_requests(self) -> list[dict[str, Any]]:
        return self.paginate("/pulls?state=all")

    def branch(self, name: str) -> dict[str, Any]:
        encoded = urllib.parse.quote(name, safe="/")
        result = self.request(f"/branches/{encoded}")
        if not isinstance(result, dict):
            raise GitHubApiError("github_api_branch_response_invalid")
        return result

    def compare(self, base_sha: str, head_sha: str) -> dict[str, Any]:
        result = self.request(f"/compare/{base_sha}...{head_sha}")
        if not isinstance(result, dict):
            raise GitHubApiError("github_api_compare_response_invalid")
        return result

    def delete_branch(self, name: str) -> None:
        encoded = urllib.parse.quote(name, safe="")
        self.request(f"/git/refs/heads/{encoded}", method="DELETE")


def build_inventory(branches: list[dict[str, Any]], pulls: list[dict[str, Any]],
                    main_branch: str, main_sha: str) -> dict[str, Any]:
    open_heads: dict[str, list[dict[str, Any]]] = {}
    for pr in pulls:
        if pr.get("state") == "open" and isinstance(pr.get("head"), dict):
            ref = pr["head"].get("ref")
            if isinstance(ref, str):
                open_heads.setdefault(ref, []).append({
                    "number": pr.get("number"),
                    "title": pr.get("title"),
                    "base": pr.get("base", {}).get("ref") if isinstance(pr.get("base"), dict) else None,
                    "mergeable": pr.get("mergeable"),
                    "mergeable_state": pr.get("mergeable_state"),
                    "updated_at": pr.get("updated_at"),
                })
    merged_heads: dict[str, list[dict[str, Any]]] = {}
    for pr in pulls:
        if pr.get("merged_at") and pr.get("base", {}).get("ref") == main_branch:
            head = pr.get("head")
            if isinstance(head, dict) and isinstance(head.get("ref"), str):
                merged_heads.setdefault(head["ref"], []).append({
                    "number": pr.get("number"),
                    "title": pr.get("title"),
                    "merged_at": pr.get("merged_at"),
                    "merged_head_sha": head.get("sha"),
                })

    inventory = []
    for item in branches:
        name = str(item.get("name", ""))
        commit = item.get("commit") if isinstance(item.get("commit"), dict) else {}
        sha = commit.get("sha")
        protected = item.get("protected") is True
        if name == main_branch:
            classification = "default_branch"
        elif protected:
            classification = "protected_branch"
        elif name in open_heads:
            classification = "open_pull_request"
        elif name in merged_heads:
            classification = "merged_pr_compare_required"
        else:
            classification = "manual_review_required"
        inventory.append({
            "name": name,
            "sha": sha,
            "protected": protected,
            "classification": classification,
            "open_pull_requests": open_heads.get(name, []),
            "merged_pull_requests": merged_heads.get(name, []),
        })
    inventory.sort(key=lambda row: row["name"])
    counts: dict[str, int] = {}
    for row in inventory:
        counts[row["classification"]] = counts.get(row["classification"], 0) + 1
    return {
        "schema": "dreamco.buddy_fleet_reconciliation.v1",
        "repository": None,
        "default_branch": main_branch,
        "main_sha": main_sha,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "branch_count": len(inventory),
        "classification_counts": counts,
        "branches": inventory,
        "deletion_policy": {
            "default_mode": "READ_ONLY",
            "requires_explicit_branch_allowlist": True,
            "requires_exact_main_sha_confirmation": True,
            "only_merged_pr_branches_with_zero_ahead_commits_are_eligible": True,
            "unassociated_or_unknown_branches_are_never_auto_deleted": True,
        },
    }


def assess_deletion(api: GitHubApi, inventory: Mapping[str, Any], branch_name: str) -> dict[str, Any]:
    rows = {row["name"]: row for row in inventory.get("branches", [])}
    row = rows.get(branch_name)
    if row is None:
        return {"branch": branch_name, "eligible": False, "reason": "branch_not_in_inventory"}
    if branch_name == inventory["default_branch"] or row.get("protected"):
        return {"branch": branch_name, "eligible": False, "reason": "default_or_protected_branch"}
    if row.get("classification") != "merged_pr_compare_required":
        return {"branch": branch_name, "eligible": False, "reason": "branch_not_proven_merged_without_open_pr"}
    branch_sha = row.get("sha")
    if not isinstance(branch_sha, str) or len(branch_sha) != 40:
        return {"branch": branch_name, "eligible": False, "reason": "branch_head_sha_missing"}
    comparison = api.compare(str(inventory["main_sha"]), branch_sha)
    ahead = comparison.get("ahead_by")
    behind = comparison.get("behind_by")
    status = comparison.get("status")
    eligible = ahead == 0 and status in {"identical", "behind"}
    return {
        "branch": branch_name,
        "branch_sha": branch_sha,
        "eligible": eligible,
        "reason": "merged_branch_has_no_unique_commits" if eligible else "branch_contains_unique_or_unverified_commits",
        "compare_status": status,
        "ahead_by": ahead,
        "behind_by": behind,
    }


def reconcile(api: GitHubApi, main_branch: str, *, apply: bool = False,
              allow_delete: list[str] | None = None,
              confirm_main_sha: str | None = None) -> dict[str, Any]:
    main = api.branch(main_branch)
    main_sha = main.get("commit", {}).get("sha")
    if not isinstance(main_sha, str) or len(main_sha) != 40:
        raise GitHubApiError("default_branch_head_sha_invalid")
    branches = api.branches()
    pulls = api.pull_requests()
    report = build_inventory(branches, pulls, main_branch, main_sha)
    report["repository"] = f"{api.owner}/{api.name}"
    selected = sorted(set(allow_delete or []))
    report["deletion_assessments"] = []
    report["deleted_branches"] = []
    report["deletion_errors"] = []

    if apply:
        if not selected:
            raise ValueError("--apply requires at least one explicit --allow-delete branch")
        if confirm_main_sha != main_sha:
            raise ValueError("--confirm-main-sha must exactly match the current default-branch SHA")
        if not api.token:
            raise ValueError("GH_TOKEN or GITHUB_TOKEN is required for --apply")

    for name in selected:
        assessment = assess_deletion(api, report, name)
        report["deletion_assessments"].append(assessment)
        if not apply or not assessment["eligible"]:
            continue
        # Re-read the branch immediately before deletion to reduce stale-head risk.
        fresh = api.branch(name)
        fresh_sha = fresh.get("commit", {}).get("sha")
        latest_pulls = api.pull_requests()
        has_open_pr = any(
            pr.get("state") == "open"
            and isinstance(pr.get("head"), dict)
            and pr["head"].get("ref") == name
            for pr in latest_pulls
        )
        if has_open_pr:
            report["deletion_errors"].append({"branch": name, "reason": "open_pr_appeared_before_delete"})
            continue
        if fresh.get("protected") is True or fresh_sha != assessment.get("branch_sha"):
            report["deletion_errors"].append({
                "branch": name, "reason": "branch_protection_or_head_changed_before_delete",
            })
            continue
        final_compare = api.compare(main_sha, fresh_sha)
        if final_compare.get("ahead_by") != 0 or final_compare.get("status") not in {"identical", "behind"}:
            report["deletion_errors"].append({
                "branch": name, "reason": "final_compare_no_longer_proves_safe_deletion",
            })
            continue
        api.delete_branch(name)
        report["deleted_branches"].append(name)
    report["deletion_policy"]["mode"] = "APPLY" if apply else "READ_ONLY"
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default="DreamCo-Technologies/Dreamcobots")
    parser.add_argument("--default-branch", default="main")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--allow-delete", action="append", default=[],
                        help="explicit branch name; repeat for each branch")
    parser.add_argument("--confirm-main-sha")
    args = parser.parse_args(argv)
    try:
        api = GitHubApi(args.repo)
        report = reconcile(
            api, args.default_branch, apply=args.apply,
            allow_delete=args.allow_delete, confirm_main_sha=args.confirm_main_sha,
        )
        rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered, encoding="utf-8")
        print(json.dumps({
            "repository": report["repository"],
            "default_branch": report["default_branch"],
            "main_sha": report["main_sha"],
            "branch_count": report["branch_count"],
            "classification_counts": report["classification_counts"],
            "deletion_assessments": report["deletion_assessments"],
            "deleted_branches": report["deleted_branches"],
            "deletion_errors": report["deletion_errors"],
            "report_path": str(args.output) if args.output else None,
        }, indent=2, sort_keys=True))
        return 1 if report["deletion_errors"] else 0
    except (GitHubApiError, ValueError, OSError) as exc:
        print(json.dumps({"gate_passed": False, "error": str(exc)}, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
