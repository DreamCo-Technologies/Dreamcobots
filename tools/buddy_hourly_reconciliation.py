#!/usr/bin/env python3
"""Hourly, read-only PR/issue/failure overlap inventory for Buddy builder bots.

Every collection reports its own pagination coverage. A capped or failed detail
scan is explicitly incomplete; no first-page sample is presented as a complete
repository inventory.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from typing import Any

PAGE_SIZE = 100
MAX_PAGES = 50
STOP_WORDS = {"the", "and", "for", "with", "from", "into", "buddy", "dreamco", "feat", "fix", "docs", "chore"}


def gh_json(*args: str) -> Any:
    proc = subprocess.run(["gh", "api", *args], text=True, capture_output=True, timeout=45, check=False)
    if proc.returncode:
        raise RuntimeError(f"GitHub API request failed ({proc.returncode}): {proc.stderr[-1200:]}")
    return json.loads(proc.stdout or "null")


def gh_pages(endpoint: str, items_key: str | None = None, max_pages: int = MAX_PAGES) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Read all available API pages up to a hard cap and disclose truncation."""
    if max_pages < 1:
        raise ValueError("max_pages must be positive")
    items: list[dict[str, Any]] = []
    complete = False
    pages_read = 0
    for page in range(1, max_pages + 1):
        separator = "&" if "?" in endpoint else "?"
        payload = gh_json(f"{endpoint}{separator}per_page={PAGE_SIZE}&page={page}")
        page_items = payload.get(items_key, []) if items_key else payload
        if not isinstance(page_items, list):
            raise RuntimeError(f"Expected a list response from {endpoint}")
        items.extend(item for item in page_items if isinstance(item, dict))
        pages_read = page
        if len(page_items) < PAGE_SIZE:
            complete = True
            break
    return items, {
        "pages_read": pages_read,
        "items_returned": len(items),
        "page_size": PAGE_SIZE,
        "page_limit": max_pages,
        "complete": complete,
    }


def tokens(value: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]{3,}", value.lower()) if word not in STOP_WORDS}


def similarity(left: str, right: str) -> float:
    a, b = tokens(left), tokens(right)
    return len(a & b) / len(a | b) if a and b else 0.0


def overlap_pairs(prs: list[dict[str, Any]], issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pairs: list[dict[str, Any]] = []
    for left, right in combinations(prs, 2):
        lf, rf = set(left.get("changed_files_list", [])), set(right.get("changed_files_list", []))
        shared = sorted(lf & rf)
        title_score = similarity(left.get("title", ""), right.get("title", ""))
        denominator = min(len(lf), len(rf)) or 1
        file_ratio = len(shared) / denominator
        if len(shared) >= 2 or (shared and file_ratio >= 0.4) or title_score >= 0.72:
            pairs.append({
                "kind": "pull_request_overlap",
                "left": left["number"], "right": right["number"],
                "shared_file_count": len(shared), "shared_files": shared[:30],
                "title_similarity": round(title_score, 3),
                "confidence": "high" if len(shared) >= 3 or title_score >= 0.82 else "review",
            })
    for pr in prs:
        for issue in issues:
            score = similarity(pr.get("title", ""), issue.get("title", ""))
            if score >= 0.62:
                pairs.append({
                    "kind": "pull_request_issue_overlap",
                    "pull_request": pr["number"], "issue": issue["number"],
                    "title_similarity": round(score, 3), "confidence": "review",
                })
    return pairs


def collect(repo: str, max_pages: int = MAX_PAGES) -> dict[str, Any]:
    pulls, pr_coverage = gh_pages(
        f"repos/{repo}/pulls?state=open&sort=updated&direction=desc", max_pages=max_pages
    )
    issues_raw, issue_coverage = gh_pages(
        f"repos/{repo}/issues?state=open&sort=updated&direction=desc", max_pages=max_pages
    )
    workflow_runs, run_coverage = gh_pages(
        f"repos/{repo}/actions/runs", items_key="workflow_runs", max_pages=max_pages
    )
    issues = [item for item in issues_raw if "pull_request" not in item]

    pr_records: list[dict[str, Any]] = []
    file_coverage: dict[str, Any] = {"pull_requests_scanned": 0, "complete": True, "incomplete_pr_numbers": []}
    check_coverage: dict[str, Any] = {"pull_requests_scanned": 0, "complete": True, "incomplete_pr_numbers": []}
    for pr in pulls:
        number = int(pr["number"])
        files_payload, files_cov = gh_pages(
            f"repos/{repo}/pulls/{number}/files", max_pages=max_pages
        )
        file_coverage["pull_requests_scanned"] += 1
        if not files_cov["complete"]:
            file_coverage["complete"] = False
            file_coverage["incomplete_pr_numbers"].append(number)
        files = sorted(x.get("filename", "") for x in files_payload if x.get("filename"))

        head = pr.get("head") or {}
        base = pr.get("base") or {}
        head_sha = head.get("sha", "")
        check_runs: list[dict[str, Any]] = []
        checks_cov = {"complete": False, "items_returned": 0}
        if head_sha:
            check_payload, checks_cov = gh_pages(
                f"repos/{repo}/commits/{head_sha}/check-runs",
                items_key="check_runs",
                max_pages=max_pages,
            )
            check_runs = check_payload
        check_coverage["pull_requests_scanned"] += 1
        if not checks_cov["complete"]:
            check_coverage["complete"] = False
            check_coverage["incomplete_pr_numbers"].append(number)

        failed_checks = [{
            "name": check.get("name"), "status": check.get("status"),
            "conclusion": check.get("conclusion"), "url": check.get("html_url"),
        } for check in check_runs if check.get("conclusion") in {"failure", "timed_out", "action_required"}]
        pending_checks = [{
            "name": check.get("name"), "status": check.get("status"),
        } for check in check_runs if check.get("status") != "completed" or check.get("conclusion") is None]
        pr_records.append({
            "number": number, "title": pr.get("title", ""),
            "url": pr.get("html_url", ""), "state": pr.get("state", ""),
            "draft": bool(pr.get("draft")), "base": base.get("ref", ""),
            "base_sha": base.get("sha", ""), "head_sha": head_sha,
            "head_branch": head.get("ref", ""),
            "head_repository": (head.get("repo") or {}).get("full_name"),
            "updated_at": pr.get("updated_at", ""),
            "changed_files": len(files), "changed_files_list": files,
            "mergeable": pr.get("mergeable"),
            "mergeable_state": pr.get("mergeable_state"),
            "failed_exact_head_checks": failed_checks,
            "pending_exact_head_checks": pending_checks,
            "exact_head_check_count": len(check_runs),
            "file_scan_complete": files_cov["complete"],
            "check_scan_complete": checks_cov["complete"],
        })

    issue_records = [{
        "number": int(item["number"]), "title": item.get("title", ""),
        "url": item.get("html_url", ""), "updated_at": item.get("updated_at", ""),
        "labels": [label.get("name", "") for label in item.get("labels", [])],
    } for item in issues]

    failed_runs = [{
        "id": run.get("id"), "name": run.get("name"),
        "workflow": run.get("path"), "branch": run.get("head_branch"),
        "head_sha": run.get("head_sha"), "event": run.get("event"),
        "status": run.get("status"), "conclusion": run.get("conclusion"),
        "created_at": run.get("created_at"), "url": run.get("html_url"),
    } for run in workflow_runs if run.get("conclusion") in {"failure", "timed_out", "cancelled", "action_required"}]

    by_base: dict[str, int] = {}
    for pr in pr_records:
        by_base[pr["base"]] = by_base.get(pr["base"], 0) + 1

    pairs = overlap_pairs(pr_records, issue_records)
    for item in pr_records:
        item.pop("changed_files_list", None)

    coverage = {
        "open_pull_requests": pr_coverage,
        "open_issues_and_pr_records": issue_coverage,
        "workflow_runs": run_coverage,
        "pull_request_changed_files": file_coverage,
        "exact_head_check_runs": check_coverage,
    }
    coverage_complete = all([
        pr_coverage["complete"], issue_coverage["complete"], run_coverage["complete"],
        file_coverage["complete"], check_coverage["complete"],
    ])
    return {
        "schema_version": "1.1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repository": repo,
        "mode": "read_only_reconciliation",
        "coverage_status": "COMPLETE" if coverage_complete else "INCOMPLETE",
        "coverage": coverage,
        "policy": {
            "no_push": True, "no_merge": True, "no_branch_delete": True,
            "no_issue_close": True, "no_artifact_delete": True,
            "no_conflict_autoresolution": True, "human_approval_required_for_mutations": True,
        },
        "summary": {
            "open_pull_requests_scanned": len(pr_records),
            "open_issues_scanned": len(issue_records),
            "workflow_runs_scanned": len(workflow_runs),
            "failed_or_cancelled_runs_scanned": len(failed_runs),
            "overlap_candidates": len(pairs),
            "pull_requests_with_failed_exact_head_checks": sum(bool(pr.get("failed_exact_head_checks")) for pr in pr_records),
            "failed_exact_head_check_count": sum(len(pr.get("failed_exact_head_checks", [])) for pr in pr_records),
            "pull_requests_with_pending_exact_head_checks": sum(bool(pr.get("pending_exact_head_checks")) for pr in pr_records),
            "pull_requests_by_base": by_base,
        },
        "overlap_candidates": pairs,
        "open_pull_requests": pr_records,
        "open_issues": issue_records,
        "recent_failed_workflow_runs": failed_runs,
        "limitations": [
            f"Each paginated collection is capped at {max_pages * PAGE_SIZE} records per hourly pass; any cap hit sets coverage_status=INCOMPLETE.",
            "Per-PR file lists and exact-head check runs are independently paginated and disclose incomplete PR numbers.",
            "Title and changed-file overlap are triage signals, not proof that work is duplicate.",
            "A PR is not verified while exact-head checks are pending, failed, incomplete, or attached to another SHA.",
            "This report is read-only and does not mutate branches, PRs, issues, or artifacts.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots"))
    parser.add_argument("--output", default="reports/buddy-hourly-reconciliation.json")
    parser.add_argument("--max-pages", type=int, default=MAX_PAGES)
    args = parser.parse_args()
    if args.max_pages < 1 or args.max_pages > MAX_PAGES:
        parser.error(f"--max-pages must be between 1 and {MAX_PAGES}")
    payload = collect(args.repo, max_pages=args.max_pages)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    summary = payload["summary"]
    print(json.dumps({
        "coverage_status": payload["coverage_status"],
        "open_pull_requests_scanned": summary["open_pull_requests_scanned"],
        "open_issues_scanned": summary["open_issues_scanned"],
        "workflow_runs_scanned": summary["workflow_runs_scanned"],
        "failed_or_cancelled_runs_scanned": summary["failed_or_cancelled_runs_scanned"],
        "overlap_candidates": summary["overlap_candidates"],
    }, sort_keys=True))
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
            stream.write("# Buddy hourly fleet reconciliation\n\n")
            stream.write(f"- Coverage: **{payload['coverage_status']}**\n")
            stream.write(f"- Open PRs scanned: **{summary['open_pull_requests_scanned']}**\n")
            stream.write(f"- Open issues scanned: **{summary['open_issues_scanned']}**\n")
            stream.write(f"- Recent failed/cancelled workflow runs: **{summary['failed_or_cancelled_runs_scanned']}**\n")
            stream.write(f"- Potential overlap pairs: **{summary['overlap_candidates']}**\n\n")
            stream.write("This pass is read-only. It does not push, merge, delete, close, or auto-resolve conflicts.\n")
            if payload["coverage_status"] != "COMPLETE":
                stream.write("\n**Inventory incomplete:** one or more paginated collections reached its configured cap.\n")
    return 0 if payload["coverage_status"] == "COMPLETE" else 2


if __name__ == "__main__":
    raise SystemExit(main())
