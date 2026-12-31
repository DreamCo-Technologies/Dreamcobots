"""Bounded, read-only GitHub Actions failure inventory for the public Buddy page."""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

SCHEMA = "dreamco.buddy.actions_failure_inventory.v1"
DEFAULT_RUN_PAGES = 10
DEFAULT_JOB_PAGES = 100
PAGE_SIZE = 100
REPO_PATTERN = re.compile(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}")
SHA_PATTERN = re.compile(r"[a-fA-F0-9]{40,64}")
SAFE_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._:/()&+,-]{0,119}")
SAFE_KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}")
CREDENTIAL_HINT = re.compile(
    r"(?i)(?:gh[pousr]_|github_pat_|sk-|AKIA|bearer[ _]|"
    r"api[ _-]?key|access[ _-]?token|refresh[ _-]?token|secret|password)"
)
PENDING = {"queued", "in_progress", "pending", "requested", "waiting"}
CONCLUSIONS = {
    "success",
    "failure",
    "timed_out",
    "startup_failure",
    "cancelled",
    "skipped",
    "neutral",
    "action_required",
    "stale",
}
CLASSIFICATIONS = (
    "failed",
    "manual_action_required",
    "non_passing",
    "pending",
    "unknown",
    "passed",
)
REPAIR_STATES = {
    "IMPLEMENTED_NOT_YET_RETESTED",
    "VERIFIED",
    "RESOLVED",
    "PLANNED",
    "OPEN",
    "BLOCKED",
}


def valid_id(value):
    return value if type(value) is int and value > 0 else None


def valid_sha(value):
    return (
        value.lower()
        if isinstance(value, str) and SHA_PATTERN.fullmatch(value)
        else None
    )


def safe_key(value):
    if (
        isinstance(value, str)
        and SAFE_KEY.fullmatch(value)
        and not CREDENTIAL_HINT.search(value)
    ):
        return value
    return None


def safe_label(value):
    """Only bounded public metadata labels, not arbitrary provider text."""
    if (
        isinstance(value, str)
        and SAFE_LABEL.fullmatch(value)
        and not CREDENTIAL_HINT.search(value)
    ):
        return value
    return None


def safe_repo(value):
    if (
        isinstance(value, str)
        and REPO_PATTERN.fullmatch(value)
        and all(part not in {".", ".."} for part in value.split("/"))
    ):
        return value
    return None


def is_public_repository(metadata):
    return (
        isinstance(metadata, dict)
        and metadata.get("private") is False
        and metadata.get("visibility", "public") == "public"
    )


def state_of(row):
    status = row.get("status")
    conclusion = row.get("conclusion")
    status = (
        status
        if isinstance(status, str) and status in PENDING | {"completed"}
        else "unknown"
    )
    conclusion = (
        conclusion
        if isinstance(conclusion, str) and conclusion in CONCLUSIONS
        else None
    )
    if status in PENDING:
        classification = "pending"
    elif status != "completed":
        classification = "unknown"
    elif conclusion == "success":
        classification = "passed"
    elif conclusion == "action_required":
        classification = "manual_action_required"
    elif conclusion in {"failure", "timed_out", "startup_failure"}:
        classification = "failed"
    elif conclusion in {"cancelled", "skipped", "neutral", "stale"}:
        classification = "non_passing"
    else:
        classification = "unknown"
    return status, conclusion, classification


def read_json(path):
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def canonical_owner(names):
    return next(
        (name.split("/")[0] for name in names if name.lower().endswith("/dreamcobots")),
        None,
    )


def discover_repositories(base_repositories, root):
    names = {
        name.casefold(): name
        for candidate in base_repositories
        if (name := safe_repo(candidate))
    }
    owner = canonical_owner(names.values())
    if owner is None:
        return list(names.values()), ["canonical_owner_unknown"]
    errors = []
    root = Path(root)
    catalog = read_json(root / "config/specialist-repository-catalog.json")
    registry = read_json(root / "config/specialist-repository-registry.json")
    if (
        not catalog
        or catalog.get("schema") != "dreamco.specialist_repository_catalog.v1"
        or not isinstance(catalog.get("repositories"), list)
    ):
        errors.append("specialist_catalog_unavailable")
    else:
        for row in catalog["repositories"]:
            name = safe_repo(row.get("repository")) if isinstance(row, dict) else None
            if name and name.split("/")[0].casefold() == owner.casefold():
                names.setdefault(name.casefold(), name)
    if (
        not registry
        or registry.get("schema") != "dreamco.specialist_repository_registry.v1"
        or not isinstance(registry.get("specialist_repositories"), list)
    ):
        errors.append("specialist_registry_unavailable")
    else:
        for row in registry["specialist_repositories"]:
            slug = row.get("repository") if isinstance(row, dict) else None
            name = safe_repo(f"{owner}/{slug}") if isinstance(slug, str) else None
            if name and name.split("/")[1].startswith("dreamco-"):
                names.setdefault(name.casefold(), name)
    return list(names.values()), errors


def discover_public_org_repositories(api, names, max_pages=2):
    owner = canonical_owner(names)
    if owner is None:
        return names, "not_configured"
    known = {name.casefold(): name for name in names}
    observed = set()
    for page in range(1, max_pages + 1):
        try:
            rows = api.get(f"/orgs/{owner}/repos?type=public&per_page=100&page={page}")
        except (RuntimeError, OSError, TypeError, ValueError):
            return list(known.values()), "unavailable"
        if not isinstance(rows, list):
            return list(known.values()), "invalid_response"
        for row in rows:
            name = safe_repo(row.get("full_name")) if isinstance(row, dict) else None
            if (
                not name
                or name.split("/")[0].casefold() != owner.casefold()
                or not is_public_repository(row)
                or name.casefold() in observed
            ):
                return list(known.values()), "inconsistent_response"
            observed.add(name.casefold())
            known.setdefault(name.casefold(), name)
        if len(rows) < PAGE_SIZE:
            return list(known.values()), "complete"
    return list(known.values()), "page_limit"


@dataclass
class PageBudget:
    remaining: int
    used: int = 0

    def take(self):
        if self.remaining <= 0:
            return False
        self.remaining -= 1
        self.used += 1
        return True


def unavailable_coverage(reason):
    return {
        "state": "unavailable",
        "reason": reason,
        "reported_total": None,
        "observed_count": None,
        "pages_requested": 0,
        "next_page": None,
    }


def read_pages(api, path, key, max_pages, budget=None):
    """Bounded object pages; no raw errors; totals and duplicate IDs reconcile."""
    observed = {}
    total = None
    calls = 0
    reason = "page_limit"
    next_page = 1
    complete = False
    for page in range(1, max_pages + 1):
        next_page = page
        if budget is not None and not budget.take():
            reason = "job_page_budget"
            break
        calls += 1
        try:
            payload = api.get(
                f"{path}{'&' if '?' in path else '?'}per_page={PAGE_SIZE}&page={page}"
            )
        except (RuntimeError, OSError, TypeError, ValueError):
            reason = "api_unavailable_or_rate_limited"
            break
        rows = payload.get(key) if isinstance(payload, dict) else None
        new_total = payload.get("total_count") if isinstance(payload, dict) else None
        if not isinstance(rows, list) or type(new_total) is not int or new_total < 0:
            reason = "invalid_api_response"
            break
        if total is None:
            total = new_total
        elif total != new_total:
            reason = "count_changed_during_collection"
            break
        inconsistent = False
        for row in rows:
            row_id = valid_id(row.get("id")) if isinstance(row, dict) else None
            if not row_id or row_id in observed:
                inconsistent = True
                continue
            observed[row_id] = row
        if inconsistent:
            reason = "invalid_or_duplicate_api_rows"
            break
        next_page = page + 1
        if len(observed) == total:
            complete = True
            reason = None
            next_page = None
            break
        if len(rows) < PAGE_SIZE or len(observed) > total:
            reason = "reported_total_not_reconciled"
            break
    state = "unavailable"
    if complete:
        state = "complete"
    elif calls and (observed or total is not None):
        state = "partial"
    coverage = {
        "state": state,
        "reason": reason,
        "reported_total": total,
        "observed_count": len(observed) if state != "unavailable" else None,
        "pages_requested": calls,
        "next_page": next_page,
    }
    return list(observed.values()), coverage


def registry_entries(register):
    if (
        not isinstance(register, dict)
        or register.get("schema") != "dreamco.root_cause_repair_register.v1"
    ):
        return [], "unavailable"
    repository = safe_repo(register.get("authoritative_repository"))
    rows = register.get("confirmed_root_causes")
    if not repository or not isinstance(rows, list):
        return [], "unavailable"
    entries = []
    for row in rows:
        if (
            not isinstance(row, dict)
            or not safe_key(row.get("id"))
            or not safe_key(row.get("family"))
        ):
            continue
        evidence = row.get("evidence")
        if not isinstance(evidence, dict):
            continue
        owner_pr = valid_id(evidence.get("pull_request"))
        if owner_pr is None:
            match = re.fullmatch(r"RC-(\d+)-\d+", row["id"])
            if match:
                owner_pr = valid_id(int(match.group(1)))
        registry_status = row.get("status")
        if not isinstance(registry_status, str) or registry_status not in REPAIR_STATES:
            registry_status = "UNKNOWN"
        repair_commits = row.get("repair_commits", [])
        repair_shas = []
        if isinstance(repair_commits, list):
            repair_shas = [sha for value in repair_commits if (sha := valid_sha(value))]
        entries.append(
            {
                "root_cause_id": row["id"],
                "family": row["family"],
                "registry_status": registry_status,
                "repository": repository,
                "run_id": valid_id(evidence.get("workflow_run_id")),
                "job_id": valid_id(evidence.get("job_id")),
                "observed_head_sha": valid_sha(evidence.get("observed_head_sha")),
                "observed_merge_sha": valid_sha(evidence.get("observed_merge_sha")),
                "remediation_owner_pr": owner_pr,
                "repair_commit_shas": repair_shas,
            }
        )
    return entries, "available" if len(entries) == len(rows) else "partial"


def matching_pr_numbers(rows, sha):
    if not sha or not isinstance(rows, list):
        return []
    return sorted(
        {
            number
            for row in rows
            if isinstance(row, dict)
            and isinstance(row.get("head"), dict)
            and valid_sha(row["head"].get("sha")) == sha
            and (number := valid_id(row.get("number")))
        }
    )


def public_run(repo, row, open_pulls, entries):
    run_id = valid_id(row.get("id"))
    if not run_id:
        return None
    status, conclusion, classification = state_of(row)
    if classification == "passed":
        return None
    sha = valid_sha(row.get("head_sha"))
    matching_prs = matching_pr_numbers(open_pulls, sha)
    associated_prs = matching_pr_numbers(row.get("pull_requests"), sha)
    matches = [
        cause
        for cause in entries
        if cause["repository"].casefold() == repo.casefold()
        and cause["run_id"] == run_id
        and (not cause["observed_head_sha"] or cause["observed_head_sha"] == sha)
    ]
    remediation = "untriaged_review_required"
    if (
        matching_prs
        or associated_prs
        or any(c["remediation_owner_pr"] for c in matches)
    ):
        remediation = "linked_existing_pr_review_required"
    return {
        "repository": repo,
        "workflow_id": valid_id(row.get("workflow_id")),
        "workflow_name": safe_label(row.get("name")),
        "run_id": run_id,
        "run_attempt": valid_id(row.get("run_attempt")),
        "head_sha": sha,
        "status": status,
        "conclusion": conclusion,
        "classification": classification,
        "matching_open_prs": matching_prs,
        "run_associated_prs": associated_prs,
        "root_cause_evidence": matches,
        "remediation_state": remediation,
        "jobs": [],
        "job_counts": None,
        "job_coverage": unavailable_coverage("not_requested"),
    }


def collect_jobs(api, run, budget, max_pages):
    """Exact known attempt, never raw logs or a different rerun's jobs."""
    if run["status"] != "completed":
        run["job_coverage"] = unavailable_coverage("run_not_completed")
        return
    if not run["run_attempt"]:
        run["job_coverage"] = unavailable_coverage("run_attempt_unknown")
        return
    repo, run_id, attempt = run["repository"], run["run_id"], run["run_attempt"]
    rows, coverage = read_pages(
        api,
        f"/repos/{repo}/actions/runs/{run_id}/attempts/{attempt}/jobs",
        "jobs",
        max_pages,
        budget,
    )
    if any(
        (row.get("run_id") is not None and valid_id(row.get("run_id")) != run_id)
        or (
            row.get("run_attempt") is not None
            and valid_id(row.get("run_attempt")) != attempt
        )
        or (
            row.get("head_sha") is not None
            and run["head_sha"] is not None
            and valid_sha(row.get("head_sha")) != run["head_sha"]
        )
        for row in rows
    ):
        run["job_coverage"] = unavailable_coverage("job_identity_conflict")
        return
    run["job_coverage"] = coverage
    if coverage["state"] == "unavailable":
        return
    counts = Counter()
    jobs = []
    for row in rows:
        status, conclusion, classification = state_of(row)
        counts[classification] += 1
        if classification == "passed":
            continue
        job_id = valid_id(row["id"])
        matches = [
            cause for cause in run["root_cause_evidence"] if cause["job_id"] == job_id
        ]
        jobs.append(
            {
                "job_id": job_id,
                "job_name": safe_label(row.get("name")),
                "status": status,
                "conclusion": conclusion,
                "classification": classification,
                "root_cause_evidence": matches,
            }
        )
    run["jobs"] = jobs
    run["job_counts"] = dict(counts)


def workflow_projection(rows):
    groups = {}
    for row in rows:
        workflow_id = valid_id(row.get("workflow_id"))
        group = groups.setdefault(
            workflow_id,
            {
                "workflow_id": workflow_id,
                "workflow_name": safe_label(row.get("name")),
                "observed_counts": dict.fromkeys(CLASSIFICATIONS, 0),
            },
        )
        group["observed_counts"][state_of(row)[2]] += 1
    return list(groups.values())


def failed_repository(repo, reason):
    return {
        "repository": repo,
        "visibility": "unknown",
        "run_coverage": unavailable_coverage(reason),
        "open_pr_coverage": "unknown",
        "run_counts": None,
        "workflows": [],
        "runs": [],
    }


def collect_failure_inventory(
    api,
    names,
    root,
    observations=None,
    max_run_pages=DEFAULT_RUN_PAGES,
    max_job_pages=DEFAULT_JOB_PAGES,
):
    root = Path(root)
    repositories, discovery_errors = discover_repositories(names, root)
    repositories, org_discovery = discover_public_org_repositories(api, repositories)
    if org_discovery not in {"complete", "not_configured"}:
        discovery_errors.append("public_organization_discovery_" + org_discovery)
    entries, registry_state = registry_entries(
        read_json(root / "recovery/root_cause_repair_register.json")
    )
    observations = observations or {}
    projections = []
    for repo in repositories:
        seen = observations.get(repo)
        if seen is None:
            try:
                metadata = api.get(f"/repos/{repo}")
            except (RuntimeError, OSError, TypeError, ValueError):
                projections.append(
                    failed_repository(repo, "repository_metadata_unavailable")
                )
                continue
            if not is_public_repository(metadata):
                projections.append(failed_repository(repo, "visibility_not_public"))
                continue
            rows, coverage = read_pages(
                api, f"/repos/{repo}/actions/runs", "workflow_runs", max_run_pages
            )
            pulls, pull_coverage = [], "not_collected"
        elif "error" in seen:
            projections.append(failed_repository(repo, seen["error"]))
            continue
        else:
            metadata, rows, coverage, pulls = (
                seen["metadata"],
                seen["runs"],
                seen["run_coverage"],
                seen["pulls"],
            )
            if not is_public_repository(metadata):
                projections.append(failed_repository(repo, "visibility_not_public"))
                continue
            pull_coverage = seen.get("open_pr_coverage", "observed")
        counts = Counter(state_of(row)[2] for row in rows)
        runs = [run for row in rows if (run := public_run(repo, row, pulls, entries))]
        run_counts = None
        if coverage["observed_count"] is not None:
            run_counts = {key: counts[key] for key in CLASSIFICATIONS}
        projections.append(
            {
                "repository": repo,
                "visibility": "public",
                "run_coverage": coverage,
                "open_pr_coverage": pull_coverage,
                "run_counts": run_counts,
                "workflows": workflow_projection(rows),
                "runs": runs,
            }
        )
    public_repos = [row for row in projections if row["visibility"] == "public"]
    job_budget = PageBudget(max_job_pages)
    per_repo = max(1, max_job_pages // max(1, len(public_repos)))
    for repo in public_repos:
        local_budget = PageBudget(min(per_repo, job_budget.remaining))
        for run in sorted(
            repo["runs"],
            key=lambda row: (
                bool(row["matching_open_prs"]),
                row["classification"] == "failed",
                row["run_id"],
            ),
            reverse=True,
        ):
            collect_jobs(api, run, local_budget, max_pages=per_repo)
        job_budget.remaining -= local_budget.used
        job_budget.used += local_budget.used
    counts = Counter()
    job_coverage = Counter()
    for repo in public_repos:
        counts.update(repo["run_counts"] or {})
        job_coverage.update(run["job_coverage"]["state"] for run in repo["runs"])
    has_counts = any(repo["run_counts"] is not None for repo in public_repos)
    public_names = {repo["repository"].casefold() for repo in public_repos}
    return {
        "schema": SCHEMA,
        "mode": "read_only_sanitized_metadata",
        "repository_scope": "configured_canonical_catalogs_and_public_dreamco_organization",
        "public_organization_discovery": org_discovery,
        "run_scope": "listed_latest_attempts_only",
        "repository_count": len(repositories),
        "repository_coverage": [
            {"repository": row["repository"], "state": row["run_coverage"]["state"]}
            for row in projections
        ],
        "coverage_complete": (
            not discovery_errors
            and registry_state == "available"
            and all(
                row["visibility"] == "public"
                and row["run_coverage"]["state"] == "complete"
                for row in projections
            )
            and all(
                run["status"] != "completed"
                or run["job_coverage"]["state"] == "complete"
                for row in projections
                for run in row["runs"]
            )
        ),
        "discovery_errors": discovery_errors,
        "observed_run_counts": {
            key: counts[key] if has_counts else None for key in CLASSIFICATIONS
        },
        "job_coverage_counts": dict(job_coverage),
        "job_pages_used": job_budget.used,
        "max_job_pages": max_job_pages,
        "max_run_pages_per_repository": max_run_pages,
        "root_cause_registry_state": registry_state,
        "registered_root_causes": [
            row for row in entries if row["repository"].casefold() in public_names
        ],
        "repositories": projections,
        "safety": {
            "mutations_performed": False,
            "merge_ready_inferred": False,
            "raw_logs_included": False,
        },
    }
