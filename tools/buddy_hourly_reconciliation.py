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
from datetime import UTC, date, datetime, timedelta
from itertools import combinations
from pathlib import Path
from typing import Any

PAGE_SIZE = 100
MAX_PAGES = 50
WORKFLOW_RUN_WINDOW_DAYS = 30
WORKFLOW_SEARCH_CAP = 1_000
MAX_WORKFLOW_SEARCH_WINDOWS = 64
STOP_WORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "into",
    "buddy",
    "dreamco",
    "feat",
    "fix",
    "docs",
    "chore",
}


def gh_json(*args: str) -> Any:
    proc = subprocess.run(
        ["gh", "api", *args], text=True, capture_output=True, timeout=45, check=False
    )
    if proc.returncode:
        raise RuntimeError(
            f"GitHub API request failed ({proc.returncode}): {proc.stderr[-1200:]}"
        )
    return json.loads(proc.stdout or "null")


def total_count_is_capped(reported_counts: set[int]) -> bool:
    return bool(reported_counts and max(reported_counts) >= WORKFLOW_SEARCH_CAP)


def gh_pages(
    endpoint: str,
    items_key: str | None = None,
    max_pages: int = MAX_PAGES,
    *,
    split_capped_window: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Read all available API pages up to a hard cap and disclose truncation."""
    if max_pages < 1:
        raise ValueError("max_pages must be positive")
    items: list[dict[str, Any]] = []
    complete = False
    pages_read = 0
    reported_counts: set[int] = set()
    for page in range(1, max_pages + 1):
        separator = "&" if "?" in endpoint else "?"
        payload = gh_json(f"{endpoint}{separator}per_page={PAGE_SIZE}&page={page}")
        if items_key and isinstance(payload, dict):
            total_count = payload.get("total_count")
            if type(total_count) is int and total_count >= 0:
                reported_counts.add(total_count)
        page_items = payload.get(items_key, []) if items_key else payload
        if not isinstance(page_items, list):
            raise TypeError(f"Expected a list response from {endpoint}")
        items.extend(item for item in page_items if isinstance(item, dict))
        pages_read = page
        # A parent date range above the search cap must be subdivided anyway.
        # Keep its first page as evidence and let child ranges recover the rest.
        if (
            split_capped_window
            and items_key == "workflow_runs"
            and total_count_is_capped(reported_counts)
        ):
            break
        if len(page_items) < PAGE_SIZE:
            complete = True
            break
    coverage = {
        "pages_read": pages_read,
        "items_returned": len(items),
        "page_size": PAGE_SIZE,
        "page_limit": max_pages,
        "complete": complete,
    }
    if reported_counts:
        # The Actions endpoint can return a short/empty page after its
        # 1000-result cap even when the API total_count is larger.
        coverage["reported_total_count"] = max(reported_counts)
        coverage["reported_count_consistent"] = len(reported_counts) == 1
        coverage["complete"] = (
            complete
            and len(reported_counts) == 1
            and len(items) == max(reported_counts)
        )
    return items, coverage


def workflow_history_pages(
    repo: str,
    start: date,
    end: date,
    max_pages: int = MAX_PAGES,
    *,
    fetch_pages=None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Cover high-volume Actions history by bounded, disjoint UTC date windows.

    Filtered workflow-run searches return at most 1000 results. Split capped
    multi-day windows, and report any unresolved single-day cap or budget as
    incomplete. Never infer completeness from a short page alone.
    """
    if max_pages < 1 or start > end:
        raise ValueError("max_pages must be positive and start must not exceed end")
    total_page_limit = max_pages * 4
    pages_read = 0
    windows_read = 0
    leaf_coverage: list[dict[str, Any]] = []

    def scan(left: date, right: date) -> tuple[dict[int, dict[str, Any]], bool]:
        nonlocal pages_read, windows_read
        date_range = f"{left.isoformat()}..{right.isoformat()}"
        remaining = total_page_limit - pages_read
        if remaining < 1 or windows_read >= MAX_WORKFLOW_SEARCH_WINDOWS:
            leaf_coverage.append(
                {
                    "created_range": date_range,
                    "complete": False,
                    "reason": "budget_exhausted",
                }
            )
            return {}, False
        endpoint = f"repos/{repo}/actions/runs?created={date_range}"
        if fetch_pages is None:
            rows, coverage = gh_pages(
                endpoint,
                max_pages=min(max_pages, remaining),
                items_key="workflow_runs",
                split_capped_window=left < right,
            )
        else:
            rows, coverage = fetch_pages(
                endpoint,
                max_pages=min(max_pages, remaining),
                items_key="workflow_runs",
            )
        windows_read += 1
        pages_read += coverage.get("pages_read", 1)
        rows_by_id: dict[int, dict[str, Any]] = {}
        for row in rows:
            run_id = row.get("id")
            created = row.get("created_at")
            if type(run_id) is not int or run_id < 1 or not isinstance(created, str):
                continue
            try:
                timestamp = datetime.fromisoformat(created)
            except ValueError:
                continue
            if (
                timestamp.tzinfo is None
                or not left <= timestamp.astimezone(UTC).date() <= right
            ):
                continue
            rows_by_id[run_id] = row
        reported = coverage.get("reported_total_count")
        capped = len(rows) >= WORKFLOW_SEARCH_CAP or (
            type(reported) is int and reported >= WORKFLOW_SEARCH_CAP
        )
        if capped and left < right:
            midpoint = left + (right - left) // 2
            early, early_complete = scan(left, midpoint)
            late, late_complete = scan(midpoint + timedelta(days=1), right)
            children = {**early, **late}
            # Retain every observed run even if the API changes during pagination,
            # but do not describe unstable or incomplete observations as complete.
            complete = (
                early_complete
                and late_complete
                and not (early.keys() & late.keys())
                and len(rows_by_id) == len(rows)
                and rows_by_id.keys() <= children.keys()
            )
            return {**rows_by_id, **children}, complete
        complete = (
            coverage.get("complete") is True
            and len(rows_by_id) == len(rows)
            and (not capped or (type(reported) is int and reported == len(rows)))
        )
        leaf_coverage.append(
            {
                **coverage,
                "created_range": date_range,
                "complete": complete,
                **(
                    {"reason": "single_window_cap_or_incomplete_pagination"}
                    if not complete
                    else {}
                ),
            }
        )
        return rows_by_id, complete

    by_id, complete = scan(start, end)
    return sorted(by_id.values(), key=lambda row: row["id"], reverse=True), {
        "pages_read": pages_read,
        "items_returned": len(by_id),
        "page_size": PAGE_SIZE,
        "page_limit": total_page_limit,
        "per_window_page_limit": max_pages,
        "workflow_search_cap": WORKFLOW_SEARCH_CAP,
        "windows_read": windows_read,
        "windows": leaf_coverage,
        "complete": complete,
    }


def workflow_run_endpoint(repo: str, now: datetime | None = None) -> tuple[str, str]:
    current = now or datetime.now(UTC)
    end_date = current.date()
    start_date = end_date - timedelta(days=WORKFLOW_RUN_WINDOW_DAYS)
    created_range = f"{start_date.isoformat()}..{end_date.isoformat()}"
    return f"repos/{repo}/actions/runs?created={created_range}", created_range


def tokens(value: str) -> set[str]:
    return {
        word
        for word in re.findall(r"[a-z0-9]{3,}", value.lower())
        if word not in STOP_WORDS
    }


def similarity(left: str, right: str) -> float:
    a, b = tokens(left), tokens(right)
    return len(a & b) / len(a | b) if a and b else 0.0


FAILURE_FAMILIES = {
    "build",
    "runtime",
    "integration",
    "data",
    "workflow",
    "security",
    "quality",
    "architecture",
    "product",
    "branch_management",
    "bot_agent",
    "evidence",
    "traceability",
    "external_blocker",
}
LABEL_FAMILY_RULES = [
    ("security", "security"),
    ("permissions", "security"),
    ("credentials", "security"),
    ("auth", "security"),
    ("ci-failure", "workflow"),
    ("ci:workflow", "workflow"),
    ("actions", "workflow"),
    ("test-failure", "quality"),
    ("unit-test", "quality"),
    ("integration-test", "quality"),
    ("quality", "quality"),
    ("dependency", "build"),
    ("generated-artifact", "workflow"),
    ("generated-artifact-drift", "workflow"),
    ("runtime", "runtime"),
    ("integration", "integration"),
    ("data", "data"),
    ("performance", "quality"),
    ("training", "bot_agent"),
    ("bootcamp", "bot_agent"),
    ("benchmark", "quality"),
    ("production-readiness", "evidence"),
    ("certification", "evidence"),
    ("evidence", "evidence"),
    ("branch-management", "branch_management"),
    ("merge-conflict", "branch_management"),
    ("deployment", "workflow"),
    ("release", "workflow"),
    ("traceability", "traceability"),
    ("documentation", "traceability"),
    ("architecture", "architecture"),
    ("product", "product"),
    ("bot-agent", "bot_agent"),
    ("external-blocker", "external_blocker"),
    ("owner-blocker", "external_blocker"),
]
TITLE_FAMILY_RULES = [
    (
        "security",
        (
            "security",
            "vulnerability",
            "secret leak",
            "credential exposure",
            "permission denied",
        ),
    ),
    (
        "workflow",
        (
            "workflow",
            "github actions",
            "ci failure",
            "test matrix",
            "actions run",
            "code trust gate",
            "deployment",
        ),
    ),
    (
        "integration",
        ("api integration", "mcp", "webhook", "provider", "connector", "oauth"),
    ),
    (
        "runtime",
        (
            "runtime",
            "service unavailable",
            "crash",
            "startup",
            "timeout",
            "health check",
        ),
    ),
    ("data", ("database", "postgres", "sqlite", "migration", "schema", "corrupt data")),
    ("build", ("dependency", "lockfile", "compile", "typecheck", "bundler")),
    (
        "quality",
        (
            "test failure",
            "pytest",
            "regression",
            "accessibility",
            "performance",
            "coverage",
            "benchmark",
        ),
    ),
    (
        "branch_management",
        (
            "merge conflict",
            "behind main",
            "branch drift",
            "stale branch",
            "patch loss",
            "unmergeable",
        ),
    ),
    (
        "bot_agent",
        ("agent", "bot", "tool contract", "sandbox", "agent loop", "training"),
    ),
    (
        "evidence",
        (
            "production readiness",
            "certification",
            "evidence receipt",
            "attestation",
            "production gate",
            "generated artifact",
        ),
    ),
    (
        "traceability",
        (
            "orphaned issue",
            "orphaned pr",
            "traceability",
            "approved work",
            "missing docs",
        ),
    ),
    (
        "architecture",
        ("architecture", "duplicate system", "circular dependency", "contract drift"),
    ),
    (
        "product",
        ("user flow", "missing capability", "broken experience", "bad default"),
    ),
    (
        "external_blocker",
        (
            "external blocker",
            "provider outage",
            "hardware unavailable",
            "owner approval",
        ),
    ),
]
PR_REFERENCE = re.compile(r"(?i)#(\d+)")
PR_CLOSING_REFERENCE = re.compile(
    r"(?i)\b(?:close[sd]?|fix(?:es|ed)?|resolve[sd]?)\s+#(\d+)"
)


def classify_issue(issue: dict[str, Any]) -> dict[str, Any]:
    labels = {
        str(label.get("name", "") if isinstance(label, dict) else label).strip().lower()
        for label in issue.get("labels", [])
    }
    title = str(issue.get("title", "")).lower()
    matched_families = []
    for label, candidate in LABEL_FAMILY_RULES:
        if label in labels and candidate not in matched_families:
            matched_families.append(candidate)
    family = matched_families[0] if matched_families else None
    source = "explicit_label" if family else "unclassified"
    if not family:
        for candidate, needles in TITLE_FAMILY_RULES:
            if any(needle in title for needle in needles):
                family = candidate
                source = "title_heuristic"
                matched_families = [candidate]
                break
    if family not in FAILURE_FAMILIES:
        family = "UNCLASSIFIED"
        matched_families = []
        source = "unclassified"
    severity = next(
        (
            f"sev{n}"
            for n in range(5)
            if f"sev{n}" in labels or f"severity:sev{n}" in labels
        ),
        "UNCLASSIFIED",
    )
    if severity == "UNCLASSIFIED":
        severity = next(
            (
                value
                for label, value in (
                    ("severity:critical", "sev0"),
                    ("severity:high", "sev1"),
                    ("severity:medium", "sev2"),
                    ("severity:low", "sev3"),
                )
                if label in labels
            ),
            "UNCLASSIFIED",
        )
    priority = {
        "sev0": "P0",
        "sev1": "P1",
        "sev2": "P2",
        "sev3": "P3",
        "sev4": "P3",
    }.get(severity, "UNCLASSIFIED")
    priority_label = next(
        (
            value
            for label, value in (
                ("priority:p0", "P0"),
                ("priority:p1", "P1"),
                ("priority:p2", "P2"),
                ("priority:p3", "P3"),
            )
            if label in labels
        ),
        None,
    )
    if priority_label:
        priority = priority_label
    if "status:blocked" in labels or "blocked-owner" in labels:
        state = "blocked_owner"
    elif "needs-owner" in labels or "owner-review" in labels:
        state = "awaiting_human_review"
    else:
        state = "detected"
    next_action = {
        "workflow": "inspect_failed_job_logs_and_exact_head_sha",
        "security": "route_to_security_review_without_automatic_mutation",
        "evidence": "inspect_receipt_provenance_and_production_gate",
        "branch_management": "compare_head_base_and_preserve_unique_patch_work",
        "external_blocker": "record_owner_provider_or_hardware_blocker",
        "build": "reproduce_dependency_or_build_failure_in_isolated_test",
        "runtime": "reproduce_runtime_failure_and_capture_health_evidence",
        "data": "reproduce_data_or_migration_failure_without_discarding_records",
        "quality": "run_focused_unit_and_integration_tests",
        "bot_agent": "verify_agent_tool_contract_and_sandbox_evidence",
    }.get(family, "triage_with_focused_reproduction_and_evidence")
    return {
        "failure_family": family,
        "failure_families": matched_families or ["UNCLASSIFIED"],
        "classification_source": source,
        "classification_confidence": {
            "explicit_label": "high",
            "title_heuristic": "medium",
        }.get(source, "unclassified"),
        "severity": severity,
        "priority": priority,
        "triage_state": state,
        "root_cause_status": "NOT_ESTABLISHED",
        "next_action": next_action,
        "automatic_mutation_allowed": False,
    }


def issue_duplicate_candidates(issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
    candidates = []
    for left, right in combinations(issues, 2):
        score = similarity(left.get("title", ""), right.get("title", ""))
        if score >= 0.9:
            candidates.append(
                {
                    "left_issue": left["number"],
                    "right_issue": right["number"],
                    "title_similarity": round(score, 3),
                    "disposition": "HUMAN_REVIEW_ONLY",
                    "auto_close_allowed": False,
                }
            )
    return candidates


def extract_issue_references(pr_body: str) -> tuple[list[int], list[int]]:
    referenced = sorted({int(value) for value in PR_REFERENCE.findall(pr_body or "")})
    closing = sorted(
        {int(value) for value in PR_CLOSING_REFERENCE.findall(pr_body or "")}
    )
    return referenced, closing


def overlap_pairs(
    prs: list[dict[str, Any]], issues: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    pairs: list[dict[str, Any]] = []
    for left, right in combinations(prs, 2):
        lf, rf = (
            set(left.get("changed_files_list", [])),
            set(right.get("changed_files_list", [])),
        )
        shared = sorted(lf & rf)
        title_score = similarity(left.get("title", ""), right.get("title", ""))
        denominator = min(len(lf), len(rf)) or 1
        file_ratio = len(shared) / denominator
        if len(shared) >= 2 or (shared and file_ratio >= 0.4) or title_score >= 0.72:
            pairs.append(
                {
                    "kind": "pull_request_overlap",
                    "left": left["number"],
                    "right": right["number"],
                    "shared_file_count": len(shared),
                    "shared_files": shared[:30],
                    "title_similarity": round(title_score, 3),
                    "confidence": (
                        "high" if len(shared) >= 3 or title_score >= 0.82 else "review"
                    ),
                }
            )
    for pr in prs:
        for issue in issues:
            score = similarity(pr.get("title", ""), issue.get("title", ""))
            if score >= 0.62:
                pairs.append(
                    {
                        "kind": "pull_request_issue_overlap",
                        "pull_request": pr["number"],
                        "issue": issue["number"],
                        "title_similarity": round(score, 3),
                        "confidence": "review",
                    }
                )
    return pairs


def collect(repo: str, max_pages: int = MAX_PAGES) -> dict[str, Any]:
    pulls, pr_coverage = gh_pages(
        f"repos/{repo}/pulls?state=open&sort=updated&direction=desc",
        max_pages=max_pages,
    )
    issues_raw, issue_coverage = gh_pages(
        f"repos/{repo}/issues?state=open&sort=updated&direction=desc",
        max_pages=max_pages,
    )
    _, workflow_created_range = workflow_run_endpoint(repo)
    start, end = (
        date.fromisoformat(value) for value in workflow_created_range.split("..")
    )
    workflow_runs, run_coverage = workflow_history_pages(
        repo, start, end, max_pages=max_pages
    )
    run_coverage["window_days"] = WORKFLOW_RUN_WINDOW_DAYS
    run_coverage["created_range"] = workflow_created_range
    issues = [item for item in issues_raw if "pull_request" not in item]

    pr_records: list[dict[str, Any]] = []
    file_coverage: dict[str, Any] = {
        "pull_requests_scanned": 0,
        "complete": True,
        "incomplete_pr_numbers": [],
    }
    check_coverage: dict[str, Any] = {
        "pull_requests_scanned": 0,
        "complete": True,
        "incomplete_pr_numbers": [],
    }
    for pr in pulls:
        number = int(pr["number"])
        files_payload, files_cov = gh_pages(
            f"repos/{repo}/pulls/{number}/files", max_pages=max_pages
        )
        file_coverage["pull_requests_scanned"] += 1
        if not files_cov["complete"]:
            file_coverage["complete"] = False
            file_coverage["incomplete_pr_numbers"].append(number)
        files = sorted(
            x.get("filename", "") for x in files_payload if x.get("filename")
        )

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

        failed_checks = [
            {
                "name": check.get("name"),
                "status": check.get("status"),
                "conclusion": check.get("conclusion"),
                "url": check.get("html_url"),
            }
            for check in check_runs
            if check.get("conclusion") in {"failure", "timed_out", "action_required"}
        ]
        pending_checks = [
            {
                "name": check.get("name"),
                "status": check.get("status"),
            }
            for check in check_runs
            if check.get("status") != "completed" or check.get("conclusion") is None
        ]
        referenced_issues, closing_issues = extract_issue_references(pr.get("body", ""))
        pr_records.append(
            {
                "number": number,
                "title": pr.get("title", ""),
                "url": pr.get("html_url", ""),
                "state": pr.get("state", ""),
                "draft": bool(pr.get("draft")),
                "base": base.get("ref", ""),
                "base_sha": base.get("sha", ""),
                "head_sha": head_sha,
                "head_branch": head.get("ref", ""),
                "head_repository": (head.get("repo") or {}).get("full_name"),
                "updated_at": pr.get("updated_at", ""),
                "changed_files": len(files),
                "changed_files_list": files,
                "mergeable": pr.get("mergeable"),
                "mergeable_state": pr.get("mergeable_state"),
                "referenced_issue_numbers": referenced_issues,
                "closing_issue_numbers": closing_issues,
                "failed_exact_head_checks": failed_checks,
                "pending_exact_head_checks": pending_checks,
                "exact_head_check_count": len(check_runs),
                "file_scan_complete": files_cov["complete"],
                "check_scan_complete": checks_cov["complete"],
            }
        )

    linked_prs_by_issue: dict[int, list[int]] = {}
    closing_prs_by_issue: dict[int, list[int]] = {}
    for pr_record in pr_records:
        for issue_number in pr_record.get("referenced_issue_numbers", []):
            linked_prs_by_issue.setdefault(issue_number, []).append(pr_record["number"])
        for issue_number in pr_record.get("closing_issue_numbers", []):
            closing_prs_by_issue.setdefault(issue_number, []).append(
                pr_record["number"]
            )
    issue_records = []
    for item in issues:
        labels = [
            label.get("name", "") if isinstance(label, dict) else str(label)
            for label in item.get("labels", [])
        ]
        issue_row = {
            "number": int(item["number"]),
            "title": item.get("title", ""),
            "url": item.get("html_url", ""),
            "updated_at": item.get("updated_at", ""),
            "labels": labels,
            "linked_pull_requests": sorted(
                linked_prs_by_issue.get(int(item["number"]), [])
            ),
            "closing_pull_requests": sorted(
                closing_prs_by_issue.get(int(item["number"]), [])
            ),
        }
        issue_row.update(classify_issue({**item, "labels": labels}))
        issue_records.append(issue_row)
    duplicate_candidates = issue_duplicate_candidates(issue_records)

    failed_runs = [
        {
            "id": run.get("id"),
            "name": run.get("name"),
            "workflow": run.get("path"),
            "branch": run.get("head_branch"),
            "head_sha": run.get("head_sha"),
            "event": run.get("event"),
            "status": run.get("status"),
            "conclusion": run.get("conclusion"),
            "created_at": run.get("created_at"),
            "url": run.get("html_url"),
        }
        for run in workflow_runs
        if run.get("conclusion")
        in {"failure", "timed_out", "cancelled", "action_required"}
    ]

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
    coverage_complete = all(
        [
            pr_coverage["complete"],
            issue_coverage["complete"],
            run_coverage["complete"],
            file_coverage["complete"],
            check_coverage["complete"],
        ]
    )
    return {
        "schema_version": "1.1.0",
        "generated_at": datetime.now(UTC).isoformat(),
        "repository": repo,
        "mode": "read_only_reconciliation",
        "coverage_status": "COMPLETE" if coverage_complete else "INCOMPLETE",
        "coverage": coverage,
        "policy": {
            "no_push": True,
            "no_merge": True,
            "no_branch_delete": True,
            "no_issue_close": True,
            "no_artifact_delete": True,
            "no_conflict_autoresolution": True,
            "human_approval_required_for_mutations": True,
        },
        "summary": {
            "open_pull_requests_scanned": len(pr_records),
            "open_issues_scanned": len(issue_records),
            "issues_with_classified_failure_family": sum(
                item["failure_family"] != "UNCLASSIFIED" for item in issue_records
            ),
            "issues_with_unclassified_failure_family": sum(
                item["failure_family"] == "UNCLASSIFIED" for item in issue_records
            ),
            "issue_duplicate_candidates": len(duplicate_candidates),
            "workflow_runs_scanned": len(workflow_runs),
            "workflow_run_window_days": WORKFLOW_RUN_WINDOW_DAYS,
            "failed_or_cancelled_runs_scanned": len(failed_runs),
            "overlap_candidates": len(pairs),
            "pull_requests_with_failed_exact_head_checks": sum(
                bool(pr.get("failed_exact_head_checks")) for pr in pr_records
            ),
            "failed_exact_head_check_count": sum(
                len(pr.get("failed_exact_head_checks", [])) for pr in pr_records
            ),
            "pull_requests_with_pending_exact_head_checks": sum(
                bool(pr.get("pending_exact_head_checks")) for pr in pr_records
            ),
            "pull_requests_by_base": by_base,
        },
        "overlap_candidates": pairs,
        "issue_duplicate_candidates": duplicate_candidates,
        "open_pull_requests": pr_records,
        "open_issues": issue_records,
        "recent_failed_workflow_runs": failed_runs,
        "limitations": [
            f"Open PRs and issues are paginated up to {max_pages * PAGE_SIZE} records per hourly pass; any cap hit sets coverage_status=INCOMPLETE.",
            f"Workflow run history is deliberately bounded to the last {WORKFLOW_RUN_WINDOW_DAYS} days to control runner/API cost; older workflow incidents must be retained as GitHub issues or separate historical evidence.",
            "Per-PR file lists and exact-head check runs are independently paginated and disclose incomplete PR numbers.",
            "Title and changed-file overlap are triage signals, not proof that work is duplicate.",
            "A PR is not verified while exact-head checks are pending, failed, incomplete, or attached to another SHA.",
            "This report is read-only and does not mutate branches, PRs, issues, or artifacts.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--repo",
        default=os.environ.get("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots"),
    )
    parser.add_argument("--output", default="reports/buddy-hourly-reconciliation.json")
    parser.add_argument("--max-pages", type=int, default=MAX_PAGES)
    args = parser.parse_args()
    if args.max_pages < 1 or args.max_pages > MAX_PAGES:
        parser.error(f"--max-pages must be between 1 and {MAX_PAGES}")
    payload = collect(args.repo, max_pages=args.max_pages)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    summary = payload["summary"]
    print(
        json.dumps(
            {
                "coverage_status": payload["coverage_status"],
                "open_pull_requests_scanned": summary["open_pull_requests_scanned"],
                "open_issues_scanned": summary["open_issues_scanned"],
                "workflow_runs_scanned": summary["workflow_runs_scanned"],
                "failed_or_cancelled_runs_scanned": summary[
                    "failed_or_cancelled_runs_scanned"
                ],
                "overlap_candidates": summary["overlap_candidates"],
            },
            sort_keys=True,
        )
    )
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
            stream.write("# Buddy hourly fleet reconciliation\n\n")
            stream.write(f"- Coverage: **{payload['coverage_status']}**\n")
            stream.write(
                f"- Open PRs scanned: **{summary['open_pull_requests_scanned']}**\n"
            )
            stream.write(
                f"- Open issues scanned: **{summary['open_issues_scanned']}**\n"
            )
            stream.write(
                f"- Recent failed/cancelled workflow runs: **{summary['failed_or_cancelled_runs_scanned']}**\n"
            )
            stream.write(
                f"- Potential overlap pairs: **{summary['overlap_candidates']}**\n\n"
            )
            stream.write(
                "This pass is read-only. It does not push, merge, delete, close, or auto-resolve conflicts.\n"
            )
            if payload["coverage_status"] != "COMPLETE":
                stream.write(
                    "\n**Inventory incomplete:** one or more paginated collections reached its configured cap.\n"
                )
    return 0 if payload["coverage_status"] == "COMPLETE" else 2


if __name__ == "__main__":
    raise SystemExit(main())
