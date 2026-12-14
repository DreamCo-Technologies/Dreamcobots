#!/usr/bin/env python3
"""Hourly, read-only PR/issue/failure overlap inventory for Buddy builder bots."""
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

MAX_ITEMS = 100
STOP_WORDS = {"the", "and", "for", "with", "from", "into", "buddy", "dreamco", "feat", "fix", "docs", "chore"}


def gh_json(*args: str) -> Any:
    proc = subprocess.run(["gh", "api", *args], text=True, capture_output=True, timeout=45, check=False)
    if proc.returncode:
        raise RuntimeError(f"GitHub API request failed ({proc.returncode}): {proc.stderr[-1200:]}")
    return json.loads(proc.stdout or "null")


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


def collect(repo: str) -> dict[str, Any]:
    pulls = gh_json(f"repos/{repo}/pulls?state=open&per_page={MAX_ITEMS}&sort=updated&direction=desc") or []
    issues_raw = gh_json(f"repos/{repo}/issues?state=open&per_page={MAX_ITEMS}&sort=updated&direction=desc") or []
    issues = [x for x in issues_raw if "pull_request" not in x]
    runs = gh_json(f"repos/{repo}/actions/runs?per_page={MAX_ITEMS}") or {}
    workflow_runs = runs.get("workflow_runs", [])

    pr_records: list[dict[str, Any]] = []
    for pr in pulls:
        number = int(pr["number"])
        files_payload = gh_json(f"repos/{repo}/pulls/{number}/files?per_page=100") or []
        files = sorted(x.get("filename", "") for x in files_payload if x.get("filename"))
        head_sha = (pr.get("head") or {}).get("sha", "")
        check_payload = gh_json(f"repos/{repo}/commits/{head_sha}/check-runs?per_page=100") if head_sha else {}
        check_runs = check_payload.get("check_runs", []) if isinstance(check_payload, dict) else []
        failed_checks = [{
            "name": check.get("name"), "status": check.get("status"),
            "conclusion": check.get("conclusion"), "url": check.get("html_url"),
        } for check in check_runs if check.get("conclusion") in {"failure", "timed_out", "action_required"}]
        pr_records.append({
            "number": number, "title": pr.get("title", ""),
            "url": pr.get("html_url", ""), "state": pr.get("state", ""),
            "draft": bool(pr.get("draft")), "base": (pr.get("base") or {}).get("ref", ""),
            "head_sha": head_sha,
            "head_branch": (pr.get("head") or {}).get("ref", ""),
            "updated_at": pr.get("updated_at", ""),
            "changed_files": len(files), "changed_files_list": files,
            "mergeable_state": pr.get("mergeable_state"),
            "failed_exact_head_checks": failed_checks,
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

    return {
        "schema_version": "1.0.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repository": repo,
        "mode": "read_only_reconciliation",
        "policy": {
            "no_push": True, "no_merge": True, "no_branch_delete": True,
            "no_issue_close": True, "no_artifact_delete": True,
            "no_conflict_autoresolution": True, "human_approval_required_for_mutations": True,
        },
        "summary": {
            "open_pull_requests_scanned": len(pr_records),
            "open_issues_scanned": len(issue_records),
            "workflow_runs_sampled": len(workflow_runs),
            "failed_or_cancelled_runs_sampled": len(failed_runs),
            "overlap_candidates": len(pairs),
            "pull_requests_with_failed_exact_head_checks": sum(bool(pr.get("failed_exact_head_checks")) for pr in pr_records),
            "failed_exact_head_check_count": sum(len(pr.get("failed_exact_head_checks", [])) for pr in pr_records),
            "pull_requests_by_base": by_base,
        },
        "overlap_candidates": pairs,
        "open_pull_requests": pr_records,
        "open_issues": issue_records,
        "recent_failed_workflow_runs": failed_runs,
        "limitations": [
            "GitHub API returns at most 100 open PRs, 100 open issues, and 100 recent workflow runs in this hourly pass.",
            "Title and changed-file overlap are triage signals, not proof that work is duplicate.",
            "This report does not claim a PR check passed unless a separate exact-head check audit confirms it.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots"))
    parser.add_argument("--output", default="reports/buddy-hourly-reconciliation.json")
    args = parser.parse_args()
    payload = collect(args.repo)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    summary = payload["summary"]
    print(json.dumps(summary, sort_keys=True))
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
            stream.write("# Buddy hourly fleet reconciliation\n\n")
            stream.write(f"- Open PRs scanned: **{summary['open_pull_requests_scanned']}**\n")
            stream.write(f"- Open issues scanned: **{summary['open_issues_scanned']}**\n")
            stream.write(f"- Recent failed/cancelled workflow runs: **{summary['failed_or_cancelled_runs_sampled']}**\n")
            stream.write(f"- Potential overlap pairs: **{summary['overlap_candidates']}**\n\n")
            stream.write("This pass is read-only. It does not push, merge, delete, close, or auto-resolve conflicts.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
