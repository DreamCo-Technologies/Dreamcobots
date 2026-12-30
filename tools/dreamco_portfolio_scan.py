"""Daily read-only portfolio scanner for every accessible DreamCo organization repository."""

from __future__ import annotations

import argparse
import base64
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import PurePosixPath
from statistics import median
from typing import Any
from urllib.parse import parse_qs, quote, urlsplit

from tools.buddy_hourly_reconciliation import (
    classify_issue,
    gh_json,
    gh_pages,
    workflow_history_pages,
)

MAX_PAGES = 50
MAX_ISSUE_PAGE_BUDGET = 50
DEFAULT_WORKFLOW_DAYS = 30
CODE_SUFFIXES = {
    ".py",
    ".js",
    ".mjs",
    ".cjs",
    ".ts",
    ".tsx",
    ".jsx",
    ".go",
    ".rs",
    ".java",
    ".c",
    ".cc",
    ".cpp",
    ".h",
    ".hpp",
    ".swift",
    ".sh",
    ".kt",
}
TEST_PATH = re.compile(
    r"(^|/)(tests?|__tests__|spec)/|(^|/)[^/]*(test|spec)[^/]*\.(py|js|mjs|cjs|ts|tsx|jsx|go|rs|java|swift|kt)$",
    re.IGNORECASE,
)
WORKFLOW_PATH = re.compile(r"(^|/)\.github/workflows/[^/]+\.ya?ml$", re.IGNORECASE)
DOC_PATH = re.compile(r"\.(md|rst|adoc)$", re.IGNORECASE)
MANIFEST_NAMES = {
    "package.json",
    "pyproject.toml",
    "Cargo.toml",
    "go.mod",
    "Package.swift",
    "build.gradle",
    "build.gradle.kts",
    "pom.xml",
}
SECRET_PATH = re.compile(
    r"(^|/)(\.env($|\.)|.*\.(pem|p12|pfx|key)$|id_(rsa|ed25519)$)", re.IGNORECASE
)
SEVERITY_ORDER = {
    "sev0": 0,
    "sev1": 1,
    "sev2": 2,
    "sev3": 3,
    "sev4": 4,
    "UNCLASSIFIED": 9,
}


def gh_issue_page(endpoint: str) -> tuple[list[dict[str, Any]], str]:
    """Read one authenticated issue page and its server-provided next link."""
    result = subprocess.run(
        ["gh", "api", "--include", endpoint],
        text=True,
        capture_output=True,
        timeout=45,
        check=False,
    )
    if result.returncode:
        # Do not include raw CLI responses, which may contain private metadata.
        raise RuntimeError(f"GitHub issue page request failed ({result.returncode})")
    header, separator, body = result.stdout.partition("\n\n")
    if not separator or not re.match(r"HTTP/[^ ]+ 200(?: |$)", header):
        raise RuntimeError("Missing successful GitHub issue response headers")
    links = [
        line.split(":", 1)[1].strip()
        for line in header.splitlines()
        if line.lower().startswith("link:")
    ]
    payload = json.loads(body)
    if not isinstance(payload, list) or any(
        not isinstance(row, dict) for row in payload
    ):
        raise ValueError("Malformed GitHub issue page")
    return payload, ", ".join(links)


def issue_next_endpoint(link: str, original_path: str) -> str | None:
    if not link:
        return None
    matches = re.findall(r'<([^>]+)>\s*;\s*rel="([^"]+)"', link)
    if not matches:
        raise ValueError("Malformed GitHub pagination Link")
    next_urls = [url for url, relation in matches if relation == "next"]
    if not next_urls:
        return None
    if len(next_urls) != 1:
        raise ValueError("Ambiguous GitHub pagination Link")
    url = urlsplit(next_urls[0])
    query = parse_qs(url.query, keep_blank_values=True)
    filters = {
        "state": ["open"],
        "sort": ["created"],
        "direction": ["asc"],
        "per_page": ["100"],
    }
    if (
        url.scheme != "https"
        or url.netloc != "api.github.com"
        or url.fragment
        or url.path != original_path
        or any(query.get(key) != value for key, value in filters.items())
        or set(query) - (set(filters) | {"after", "before", "page"})
    ):
        raise ValueError("GitHub pagination Link changed repository or query scope")
    # Pass only validated API path/query, never an arbitrary external URL.
    return url.path.lstrip("/") + "?" + url.query


def issue_link_pages(endpoint: str, max_pages: int):
    """Use GitHub's opaque cursor links; never increment page numbers ourselves."""
    if max_pages < 1:
        raise ValueError("Issue page budget must be positive")
    original_path = "/" + endpoint.split("?", 1)[0].lstrip("/")
    endpoint += "&per_page=100"
    rows = []
    seen = {endpoint}
    for page in range(1, max_pages + 1):
        items, link = gh_issue_page(endpoint)
        if len(items) > 100:
            raise ValueError("GitHub issue page exceeds requested size")
        rows.extend(items)
        next_endpoint = issue_next_endpoint(link, original_path)
        if next_endpoint is None:
            return rows, {
                "complete": True,
                "items_returned": len(rows),
                "page_size": 100,
                "page_limit": max_pages,
                "pages_read": page,
                "pagination": "server_link",
            }
        if not items or next_endpoint in seen:
            raise ValueError("GitHub issue pagination did not advance")
        seen.add(next_endpoint)
        endpoint = next_endpoint
    return rows, {
        "complete": False,
        "items_returned": len(rows),
        "page_size": 100,
        "page_limit": max_pages,
        "pages_read": max_pages,
        "pagination": "server_link",
    }


def api_pages(endpoint: str, max_pages: int = MAX_PAGES, items_key: str | None = None):
    if "/issues?" in endpoint and items_key is None:
        return issue_link_pages(endpoint, max_pages)
    return gh_pages(endpoint, items_key=items_key, max_pages=max_pages)


def source_url(repo: str, path: str = "", ref: str = "main") -> str:
    suffix = f"/blob/{quote(ref, safe='')}/{path}" if path else ""
    return f"https://github.com/{repo}{suffix}"


def _read_github_json(repo: str, path: str) -> dict[str, Any]:
    payload = gh_json(f"repos/{repo}/contents/{path}")
    if (
        not isinstance(payload, dict)
        or payload.get("encoding") != "base64"
        or not isinstance(payload.get("content"), str)
    ):
        raise RuntimeError(f"GitHub content API did not return base64 JSON for {path}")
    try:
        value = json.loads(base64.b64decode(payload["content"]).decode("utf-8"))
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Invalid JSON source {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise TypeError(f"Expected JSON object in {path}")
    return value


def _central_evidence_summary(repo: str, tracked_paths: list[str]) -> dict[str, Any]:
    if repo != "DreamCo-Technologies/Dreamcobots":
        return {}
    tracked = set(tracked_paths)
    sources = {
        "model_fleet": "config/model-fleet-120-registry.json",
        "domain_fleet": "config/domain-55-training-registry.json",
        "production_ledger": "config/generated/production-evidence-ledger.json",
        "runtime_connections": "config/runtime-connection-evidence.json",
    }
    loaded = {}
    missing = []
    for key, path in sources.items():
        try:
            loaded[key] = _read_github_json(repo, path)
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            RuntimeError,
            AttributeError,
            IndexError,
            subprocess.SubprocessError,
        ):
            missing.append(
                {"source": path, "reason": "source_unavailable_or_unreadable"}
            )
    models = []
    model_source_counts = {}
    fleet = loaded.get("model_fleet", {})
    domains = loaded.get("domain_fleet", {})
    masterbots = (
        fleet.get("masterbot_models", [])
        if isinstance(fleet.get("masterbot_models"), list)
        else []
    )
    domain_models = (
        domains.get("domains", []) if isinstance(domains.get("domains"), list) else []
    )
    for model, model_class, source_path in (
        *((row, "masterbot", sources["model_fleet"]) for row in masterbots),
        *((row, "domain", sources["domain_fleet"]) for row in domain_models),
    ):
        artifact = (
            model.get("artifacts", {})
            if isinstance(model.get("artifacts"), dict)
            else {}
        )
        root = str(artifact.get("root", "")).strip("/")
        expected = {
            name: (
                f"{root}/{str(artifact.get(name, '')).lstrip('/')}"
                if root and artifact.get(name)
                else ""
            )
            for name in ("weights", "tokenizer", "training_receipt", "private_holdout")
        }
        presence = {
            name: bool(path and path in tracked) for name, path in expected.items()
        }
        status = str(model.get("model_status") or "UNKNOWN")
        model_source_counts[status] = model_source_counts.get(status, 0) + 1
        models.append(
            {
                "model_id": model.get("model_id"),
                "model_name": model.get("masterbot_name") or model.get("domain_name"),
                "model_class": model_class,
                "model_status": status,
                "parameter_count_target": model.get("parameter_count_target"),
                "training_scope": model.get("training_scope"),
                "shared_trainable_weights": model.get("shared_trainable_weights"),
                "adapter_only_qualifies": model.get("adapter_only_qualifies"),
                "source_path": source_path,
                "source_url": f"https://github.com/{repo}/blob/main/{source_path}",
                "artifact_presence": presence,
                "all_required_artifacts_present": all(presence.values()),
                "sandbox_receipt_status": "NOT_ESTABLISHED_BY_MODEL_REGISTRY",
            }
        )
    production = loaded.get("production_ledger", {})
    production_summary = (
        production.get("summary", {})
        if isinstance(production.get("summary"), dict)
        else {}
    )
    global_gates = (
        production.get("global_gates", [])
        if isinstance(production.get("global_gates"), list)
        else []
    )
    connection = loaded.get("runtime_connections", {})
    connection_rows = (
        connection.get("evidence", [])
        if isinstance(connection.get("evidence"), list)
        else []
    )
    connection_counts = {}
    for item in connection_rows:
        if isinstance(item, dict):
            status = str(item.get("status") or "UNKNOWN")
            connection_counts[status] = connection_counts.get(status, 0) + 1
    sandbox_history_path = "config/generated/sandbox-24h-history.json"
    sandbox_history_present = sandbox_history_path in tracked
    unique_ids = len({row.get("model_id") for row in models if row.get("model_id")})
    population_valid = (
        len(masterbots) == 65
        and len(domain_models) == 55
        and len(models) == 120
        and unique_ids == 120
        and fleet.get("canonical_model_count") == 120
        and all(
            row.get("parameter_count_target") == 45038208
            and row.get("training_scope") == "all_model_parameters_full_weight"
            and row.get("shared_trainable_weights") is False
            and row.get("adapter_only_qualifies") is False
            for row in models
        )
    )
    soak_status = (
        "VERIFIED_BY_PRODUCTION_LEDGER"
        if sandbox_history_present
        and production_summary.get("soak_24h_verified") is True
        else "NOT_VERIFIED"
    )
    return {
        "source_coverage_complete": not missing,
        "model_registry_population_valid": population_valid,
        "sources": {
            key: {
                "path": path,
                "url": f"https://github.com/{repo}/blob/main/{path}",
                "loaded": key in loaded,
            }
            for key, path in sources.items()
        },
        "missing_sources": missing,
        "model_fleet": {
            "registry_status": fleet.get("status"),
            "registry_source_url": f"https://github.com/{repo}/blob/main/{sources['model_fleet']}",
            "architecture_runtime_status": fleet.get("architecture_runtime_status"),
            "canonical_target_count": fleet.get("canonical_model_count"),
            "masterbot_registry_count": len(masterbots),
            "domain_registry_count": len(domain_models),
            "unique_model_ids": unique_ids,
            "registry_population_valid": population_valid,
            "model_status_counts": dict(sorted(model_source_counts.items())),
            "target_count_with_all_required_artifacts_present": sum(
                row["all_required_artifacts_present"] for row in models
            ),
            "target_count_with_weights_present": sum(
                row["artifact_presence"]["weights"] for row in models
            ),
            "target_count_with_training_receipt_present": sum(
                row["artifact_presence"]["training_receipt"] for row in models
            ),
            "targets": models,
        },
        "production_readiness": {
            "production_ready_divisions": production_summary.get(
                "production_ready_divisions"
            ),
            "trained_weight_artifacts": production_summary.get(
                "trained_weight_artifacts"
            ),
            "soak_24h_verified": production_summary.get("soak_24h_verified"),
            "professional_deployments_verified": production_summary.get(
                "professional_deployments_verified"
            ),
            "global_gates": [
                {
                    "id": row.get("id"),
                    "passed": row.get("passed"),
                    "source": row.get("evidence"),
                }
                for row in global_gates
            ],
            "source_url": f"https://github.com/{repo}/blob/main/config/generated/production-evidence-ledger.json",
        },
        "runtime_connections": {
            "evidence_record_count": len(connection_rows),
            "status_counts": dict(sorted(connection_counts.items())),
            "sandbox_verified_count": connection_counts.get("sandbox_verified", 0),
            "runtime_verified_count": connection_counts.get("runtime_verified", 0),
            "truth_rule": connection.get("truth_rule"),
            "source_url": f"https://github.com/{repo}/blob/main/config/runtime-connection-evidence.json",
        },
        "sandbox_soak": {
            "history_source": sandbox_history_path,
            "history_file_present": sandbox_history_present,
            "history_source_url": f"https://github.com/{repo}/blob/main/{sandbox_history_path}",
            "status": soak_status,
        },
    }


def tree_summary(repo: str, branch: str) -> dict[str, Any]:
    payload = gh_json(f"repos/{repo}/git/trees/{quote(branch, safe='')}?recursive=1")
    tree = payload.get("tree", []) if isinstance(payload, dict) else []
    if not isinstance(tree, list):
        raise TypeError("Git tree response did not contain a tree array")
    paths = sorted(
        str(x.get("path", ""))
        for x in tree
        if isinstance(x, dict) and x.get("type") == "blob" and x.get("path")
    )
    tests = [p for p in paths if TEST_PATH.search(p)]
    workflows = [p for p in paths if WORKFLOW_PATH.search(p)]
    sources = [p for p in paths if PurePosixPath(p).suffix.lower() in CODE_SUFFIXES]
    manifests = [p for p in paths if PurePosixPath(p).name in MANIFEST_NAMES]
    missing = []
    if not any(PurePosixPath(p).name.lower().startswith("readme") for p in paths):
        missing.append("README")
    if not any(PurePosixPath(p).name.lower().startswith("license") for p in paths):
        missing.append("LICENSE")
    if not tests:
        missing.append("test_files")
    if not workflows:
        missing.append("GitHub Actions workflows")
    if not any(p in {"SECURITY.md", ".github/SECURITY.md"} for p in paths):
        missing.append("security policy")
    if not manifests:
        missing.append("dependency manifest")
    return {
        "tree_complete": not bool(payload.get("truncated", False)),
        "tracked_file_count": len(paths),
        "source_file_count": len(sources),
        "test_file_count": len(tests),
        "workflow_file_count": len(workflows),
        "documentation_file_count": sum(bool(DOC_PATH.search(p)) for p in paths),
        "manifest_paths": manifests[:40],
        "test_paths_sample": tests[:30],
        "workflow_paths": workflows[:60],
        "missing_basics": missing,
        "secret_named_paths": [
            p
            for p in paths
            if SECRET_PATH.search(p) and PurePosixPath(p).name != ".env.example"
        ][:100],
        "sandbox_named_paths": [
            p
            for p in paths
            if "sandbox" in p.lower()
            and ("evidence" in p.lower() or "receipt" in p.lower())
        ][:30],
        "integration_named_paths": [
            p
            for p in paths
            if "integration" in p.lower()
            and ("evidence" in p.lower() or "receipt" in p.lower())
        ][:30],
        "source_path_sample": sources[:30],
        "tree_source": source_url(repo, ref=branch),
        "central_evidence": _central_evidence_summary(repo, paths),
    }


def scan_repository(
    meta: dict[str, Any],
    max_pages: int = MAX_PAGES,
    workflow_days: int = DEFAULT_WORKFLOW_DAYS,
    *,
    max_issue_pages: int | None = None,
) -> dict[str, Any]:
    if max_issue_pages is not None and (
        type(max_issue_pages) is not int
        or not 1 <= max_issue_pages <= MAX_ISSUE_PAGE_BUDGET
    ):
        raise ValueError("Open-issue page budget must be an integer from 1 to 50")
    repo = str(meta.get("full_name") or "")
    if "/" not in repo:
        raise ValueError("Repository record has no full_name")
    branch = str(meta.get("default_branch") or "main")
    pulls, pc = api_pages(
        f"repos/{repo}/pulls?state=open&sort=updated&direction=desc", max_pages
    )
    closed_pulls, mc = api_pages(
        f"repos/{repo}/pulls?state=closed&sort=updated&direction=desc", max_pages
    )
    # The REST issues endpoint contains both issues and pull requests. A busy
    # repository may exceed the general inventory bound even if the filtered
    # issue count is below it. Keep the independent budget explicit, stop
    # at the API's last page, and retain the incomplete marker at the cap.
    issue_budget = max_pages if max_issue_pages is None else max_issue_pages
    repo_id = meta.get("id")
    issue_repo = (
        f"repositories/{repo_id}"
        if type(repo_id) is int and repo_id > 0
        else f"repos/{repo}"
    )
    raw_issues, ic = api_pages(
        f"{issue_repo}/issues?state=open&sort=created&direction=asc", issue_budget
    )
    unique_issues = []
    seen = set()
    duplicate_rows = 0
    invalid_rows = 0
    for row in raw_issues:
        number = row.get("number") if isinstance(row, dict) else None
        if type(number) is not int or number < 1:
            invalid_rows += 1
            continue
        if number in seen:
            duplicate_rows += 1
            continue
        seen.add(number)
        unique_issues.append(row)
    if duplicate_rows or invalid_rows:
        ic = {
            **ic,
            "complete": False,
            "duplicate_rows": duplicate_rows,
            "invalid_rows": invalid_rows,
        }
    raw_issues = unique_issues
    end = datetime.now(UTC).date()
    start = end - timedelta(days=workflow_days)
    date_range = f"{start.isoformat()}..{end.isoformat()}"
    runs, rc = workflow_history_pages(
        repo, start, end, max_pages, fetch_pages=api_pages
    )
    tree = tree_summary(repo, branch)
    merged_pr_rows = []
    for pr in closed_pulls:
        merged_at = str(pr.get("merged_at") or "")
        if not merged_at or merged_at[:10] < start.isoformat():
            continue
        head = pr.get("head") or {}
        base = pr.get("base") or {}
        merged_pr_rows.append(
            {
                "repository": repo,
                "number": int(pr.get("number", 0)),
                "title": pr.get("title", ""),
                "url": pr.get("html_url", ""),
                "merged_at": merged_at,
                "merge_commit_sha": pr.get("merge_commit_sha"),
                "base_branch": base.get("ref"),
                "base_sha": base.get("sha"),
                "head_branch": head.get("ref"),
                "head_sha": head.get("sha"),
                "changed_files": pr.get("changed_files"),
                "source_type": "merged_pull_request_candidate_not_verified_fix",
            }
        )
    issue_rows = []
    for issue in raw_issues:
        if "pull_request" in issue:
            continue
        labels = [
            x.get("name", "") if isinstance(x, dict) else str(x)
            for x in issue.get("labels", [])
        ]
        issue_rows.append(
            {
                "repository": repo,
                "number": int(issue.get("number", 0)),
                "title": issue.get("title", ""),
                "url": issue.get("html_url", ""),
                "updated_at": issue.get("updated_at", ""),
                "labels": labels,
                **classify_issue({**issue, "labels": labels}),
            }
        )
    pr_rows = []
    for pr in pulls:
        head = pr.get("head") or {}
        base = pr.get("base") or {}
        pr_rows.append(
            {
                "repository": repo,
                "number": int(pr.get("number", 0)),
                "title": pr.get("title", ""),
                "url": pr.get("html_url", ""),
                "draft": bool(pr.get("draft")),
                "updated_at": pr.get("updated_at", ""),
                "base_branch": base.get("ref"),
                "base_sha": base.get("sha"),
                "head_branch": head.get("ref"),
                "head_sha": head.get("sha"),
                "head_repository": (head.get("repo") or {}).get("full_name"),
                "mergeable": pr.get("mergeable"),
                "mergeable_state": pr.get("mergeable_state"),
                "changed_files": pr.get("changed_files"),
                "status": "exact_head_checks_not_fetched_by_portfolio_fast_scan",
            }
        )
    run_rows = []
    for run in runs:
        conclusion = str(run.get("conclusion") or "in_progress")
        family_state = (
            ("failure", "sev2", "detected")
            if conclusion in {"failure", "timed_out", "action_required"}
            else (
                ("cancelled", "sev3", "needs_classification")
                if conclusion == "cancelled"
                else (
                    ("success", "info", "observed_success")
                    if conclusion == "success"
                    else ("pending", "info", "pending")
                )
            )
        )
        run_rows.append(
            {
                "repository": repo,
                "run_id": int(run.get("id", 0)),
                "name": run.get("name", ""),
                "workflow_path": run.get("path", ""),
                "branch": run.get("head_branch", ""),
                "head_sha": run.get("head_sha", ""),
                "event": run.get("event", ""),
                "status": run.get("status", ""),
                "conclusion": conclusion,
                "classification": {
                    "family": "workflow",
                    "severity": family_state[1],
                    "state": family_state[2],
                },
                "created_at": run.get("created_at", ""),
                "url": run.get("html_url", ""),
            }
        )
    failed = [
        x
        for x in run_rows
        if x["conclusion"] in {"failure", "timed_out", "action_required"}
    ]
    pending = [x for x in run_rows if x["status"] != "completed"]
    success = [x for x in run_rows if x["conclusion"] == "success"]
    coverage = {
        "open_pull_requests": pc,
        "recently_merged_pull_requests": {**mc, "merged_since": start.isoformat()},
        "open_issues": ic,
        "workflow_runs": {
            **rc,
            "created_range": date_range,
            "window_days": workflow_days,
        },
        "repository_tree": {
            "complete": tree["tree_complete"],
            "tracked_files": tree["tracked_file_count"],
        },
    }
    complete = all(
        [
            pc["complete"],
            mc["complete"],
            ic["complete"],
            rc["complete"],
            tree["tree_complete"],
        ]
    )
    working_observation = (
        "GREEN_WORKFLOW_RUNS_OBSERVED" if success else "NO_GREEN_WORKFLOW_RUN_OBSERVED"
    )
    failing_observation = (
        "FAILED_WORKFLOW_RUNS_OBSERVED"
        if failed
        else "NO_FAILURE_OBSERVED_IN_30_DAY_WINDOW"
    )
    return {
        "repository": repo,
        "visibility": meta.get("visibility", "unknown"),
        "archived": bool(meta.get("archived", False)),
        "default_branch": branch,
        "html_url": meta.get("html_url") or f"https://github.com/{repo}",
        "description": meta.get("description") or "",
        "language": meta.get("language"),
        "updated_at": meta.get("updated_at"),
        "pushed_at": meta.get("pushed_at"),
        "size_kb": meta.get("size"),
        "tree": tree,
        "coverage": coverage,
        "coverage_status": "COMPLETE" if complete else "INCOMPLETE",
        "open_issue_count": len(issue_rows),
        "open_pr_count": len(pr_rows),
        "failed_workflow_run_count": len(failed),
        "pending_workflow_run_count": len(pending),
        "successful_workflow_run_count": len(success),
        "recently_merged_pull_request_count": len(merged_pr_rows),
        "recently_merged_pull_requests": merged_pr_rows,
        "sandbox_status": "NOT_VERIFIED_BY_INVENTORY",
        "integration_status": "NOT_VERIFIED_BY_INVENTORY",
        "production_status": "NOT_VERIFIED_BY_INVENTORY",
        "status_board": {
            "working_observation": working_observation,
            "failing_observation": failing_observation,
            "missing_foundations": tree["missing_basics"],
            "needs_testing": "CURRENT_EXACT_SHA_TEST_RECEIPTS_NOT_FETCHED",
            "sandboxed": "NOT_VERIFIED_BY_INVENTORY",
            "integration_tested": "NOT_VERIFIED_BY_INVENTORY",
            "live_verified": "NOT_VERIFIED_BY_INVENTORY",
            "production_ready": "NOT_VERIFIED_BY_INVENTORY",
        },
        "issues": issue_rows,
        "pull_requests": pr_rows,
        "workflow_runs": run_rows,
    }


def build_portfolio(
    org: str,
    max_pages: int = MAX_PAGES,
    workflow_days: int = DEFAULT_WORKFLOW_DAYS,
    *,
    max_issue_pages: int | None = None,
) -> dict[str, Any]:
    repos, repo_cov = api_pages(f"orgs/{org}/repos?type=all&sort=updated", max_pages)
    records = []
    inaccessible = []
    for meta in sorted(repos, key=lambda x: str(x.get("full_name", "")).lower()):
        try:
            records.append(
                scan_repository(
                    meta, max_pages, workflow_days, max_issue_pages=max_issue_pages
                )
            )
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            RuntimeError,
            AttributeError,
            IndexError,
            subprocess.SubprocessError,
        ) as exc:
            inaccessible.append(
                {
                    "repository": str(meta.get("full_name") or "unknown"),
                    "reason": str(exc)[:500],
                    "source": meta.get("html_url") or "",
                    "status": "BLOCKED_INCOMPLETE_INVENTORY",
                }
            )
    issues = [x for r in records for x in r["issues"]]
    pulls = [x for r in records for x in r["pull_requests"]]
    merged_prs = [
        x for r in records for x in r.get("recently_merged_pull_requests", [])
    ]
    runs = [x for r in records for x in r["workflow_runs"]]
    completed = [x for x in runs if x["status"] == "completed"]
    completed_with_conclusion = [x for x in completed if x["conclusion"] is not None]
    pending = [x for x in runs if x["status"] != "completed"]
    success = [x for x in completed if x["conclusion"] == "success"]
    issue_counts_per_repo = [row["open_issue_count"] for row in records]
    pr_counts_per_repo = [row["open_pr_count"] for row in records]
    repos_with_tests = sum(row["tree"]["test_file_count"] > 0 for row in records)
    failures = [
        x
        for x in runs
        if x["conclusion"] in {"failure", "timed_out", "action_required"}
    ]
    family = Counter(x["failure_family"] for x in issues)
    severity = Counter(x["severity"] for x in issues)
    fail_repos = Counter(x["repository"] for x in failures)
    missing = Counter(x for r in records for x in r["tree"]["missing_basics"])
    central_evidence = next(
        (
            r["tree"].get("central_evidence", {})
            for r in records
            if r["repository"] == "DreamCo-Technologies/Dreamcobots"
        ),
        {},
    )
    central_source_complete = not central_evidence or (
        central_evidence.get("source_coverage_complete") is True
        and central_evidence.get("model_registry_population_valid") is True
    )
    central_repo_present = any(
        row["repository"] == "DreamCo-Technologies/Dreamcobots" for row in records
    )
    complete = (
        repo_cov["complete"]
        and len(records) == len(repos)
        and not inaccessible
        and all(x["coverage_status"] == "COMPLETE" for x in records)
        and central_repo_present
        and central_source_complete
    )
    queue = []

    def add_learning_task(
        task_type: str,
        repository: str,
        source_url: str,
        title: str,
        family_name: str,
        severity_name: str,
        source_key: str,
    ) -> None:
        identity = re.sub(
            r"[^a-z0-9]+", "-", f"{repository}-{source_key}-{family_name}".lower()
        ).strip("-")
        queue.append(
            {
                "task_id": "portfolio-" + identity,
                "task_type": task_type,
                "repository": repository,
                "source_url": source_url,
                "source_title": title,
                "failure_family": family_name,
                "severity": severity_name,
                "learning_objective": f"Diagnose and safely resolve a {family_name} problem using source-linked evidence.",
                "required_cycle": [
                    "observe",
                    "baseline",
                    "reproduce",
                    "root_cause",
                    "repair_candidate",
                    "focused_tests",
                    "regression",
                    "independent_verification",
                    "teach_back",
                    "record",
                ],
                "training_eligible": False,
                "rights_status": "REVIEW_REQUIRED",
                "status": "queued_for_buddy_bootcamp_triage",
            }
        )

    for row in issues:
        add_learning_task(
            "repository_failure_diagnosis",
            row["repository"],
            row["url"],
            row["title"],
            row["failure_family"],
            row["severity"],
            f"issue-{row['number']}",
        )
    for row in merged_prs:
        task = {
            "task_type": "merged_change_learning_candidate",
            "repository": row["repository"],
            "source_url": row["url"],
            "source_title": row["title"],
            "failure_family": "verified_fix_replay_candidate",
            "severity": "info",
            "learning_objective": "Inspect the merged diff and exact merge commit, reproduce the original behavior, rerun focused and regression tests, and extract a reusable lesson only after independent verification.",
            "required_cycle": [
                "inspect_merged_diff",
                "verify_merge_commit",
                "reproduce_behavior",
                "run_focused_tests",
                "run_regression_tests",
                "independent_verification",
                "teach_back",
                "record_lesson",
            ],
            "training_eligible": False,
            "rights_status": "REVIEW_REQUIRED",
            "status": "queued_for_buddy_bootcamp_triage",
            "merge_commit_sha": row.get("merge_commit_sha"),
            "merged_at": row["merged_at"],
            "source_type": row["source_type"],
            "merge_is_not_proof_of_success": True,
        }
        task["task_id"] = "portfolio-" + re.sub(
            r"[^a-z0-9]+", "-", f"{row['repository']}-merged-pr-{row['number']}".lower()
        ).strip("-")
        queue.append(task)
    for model in central_evidence.get("model_fleet", {}).get("targets", []):
        if model.get("model_status") != "TRAINED_VERIFIED" or not model.get(
            "all_required_artifacts_present"
        ):
            add_learning_task(
                "model_target_readiness_diagnosis",
                "DreamCo-Technologies/Dreamcobots",
                model.get(
                    "source_url", "https://github.com/DreamCo-Technologies/Dreamcobots"
                ),
                f"Model target readiness: {model.get('model_name') or model.get('model_id')}",
                "evidence",
                "sev2",
                f"model-{model.get('model_id')}",
            )
    for row in failures:
        add_learning_task(
            "workflow_failure_diagnosis",
            row["repository"],
            row["url"],
            row["name"],
            "workflow",
            row["classification"]["severity"],
            f"run-{row['run_id']}",
        )
    for blocked in inaccessible:
        blocked_repo = blocked["repository"]
        add_learning_task(
            "repository_access_blocker",
            blocked_repo,
            blocked.get("source") or f"https://github.com/{blocked_repo}",
            f"Repository scan blocked: {blocked['reason']}",
            "external_blocker",
            "sev2",
            "access-blocker",
        )
    for repo_row in records:
        for missing_item in repo_row["tree"]["missing_basics"]:
            add_learning_task(
                "repository_foundation_gap",
                repo_row["repository"],
                repo_row["tree"]["tree_source"],
                f"Repository foundation missing: {missing_item}",
                "traceability",
                "sev3",
                f"missing-{missing_item}",
            )
    failure_rate = (
        round(len(failures) / len(completed_with_conclusion), 4)
        if completed_with_conclusion
        else None
    )
    success_rate = (
        round(len(success) / len(completed_with_conclusion), 4)
        if completed_with_conclusion
        else None
    )
    test_presence_rate = round(repos_with_tests / len(records), 4) if records else None
    median_issues = median(issue_counts_per_repo) if issue_counts_per_repo else None
    median_prs = median(pr_counts_per_repo) if pr_counts_per_repo else None
    return {
        "schema": "dreamco.buddy.portfolio_scan.v1",
        "generated_at": datetime.now(UTC).isoformat(),
        "organization": org,
        "scan_mode": "read_only_metadata_tree_and_canonical_evidence_manifests",
        "source_policy": {
            "primary_sources": [
                "GitHub organization repository API",
                "GitHub issues API",
                "GitHub pull requests API",
                "GitHub Actions workflow-runs API",
                "Git trees API",
                "central Dreamcobots evidence JSON manifests",
            ],
            "central_evidence_files_read": [
                "config/model-fleet-120-registry.json",
                "config/domain-55-training-registry.json",
                "config/generated/production-evidence-ledger.json",
                "config/runtime-connection-evidence.json",
            ],
            "every_finding_has_source_url": True,
            "source_code_executed": False,
            "repository_contents_read": "only the four central JSON evidence manifests listed above",
            "automatic_source_mutation": False,
            "automatic_issue_or_pr_mutation": False,
        },
        "coverage": {
            "organization_repositories": repo_cov,
            "repositories_discovered": len(repos),
            "repositories_scanned": len(records),
            "repositories_inaccessible_or_failed": len(inaccessible),
            "complete": complete,
            "inaccessible": inaccessible,
            "workflow_window_days": workflow_days,
        },
        "summary": {
            "repository_count": len(records),
            "open_issue_count": len(issues),
            "open_pull_request_count": len(pulls),
            "recently_merged_pull_request_count": len(merged_prs),
            "recent_workflow_run_count": len(runs),
            "completed_workflow_run_count": len(completed),
            "completed_runs_with_conclusion": len(completed_with_conclusion),
            "failed_workflow_run_count": len(failures),
            "pending_workflow_run_count": len(pending),
            "successful_workflow_run_count": len(success),
            "workflow_failure_rate": failure_rate,
            "workflow_success_rate": success_rate,
            "workflow_rate_denominator": len(completed_with_conclusion),
            "repositories_with_recent_failures": len(fail_repos),
            "repositories_with_test_files": repos_with_tests,
            "repository_test_file_presence_rate": test_presence_rate,
            "repository_test_presence_denominator": len(records),
            "median_open_issues_per_repository": median_issues,
            "median_open_prs_per_repository": median_prs,
            "repositories_missing_test_files": sum(
                "test_files" in x["tree"]["missing_basics"] for x in records
            ),
            "repositories_missing_ci_workflows": sum(
                "GitHub Actions workflows" in x["tree"]["missing_basics"]
                for x in records
            ),
            "repositories_with_incomplete_tree": sum(
                not x["tree"]["tree_complete"] for x in records
            ),
            "central_evidence_source_coverage_complete": central_evidence.get(
                "source_coverage_complete"
            ),
            "central_model_registry_population_valid": central_evidence.get(
                "model_registry_population_valid"
            ),
            "central_repository_present": central_repo_present,
            "central_model_targets": central_evidence.get("model_fleet", {}).get(
                "canonical_target_count"
            ),
            "central_model_targets_with_weights": central_evidence.get(
                "model_fleet", {}
            ).get("target_count_with_weights_present"),
            "central_model_targets_with_training_receipts": central_evidence.get(
                "model_fleet", {}
            ).get("target_count_with_training_receipt_present"),
            "central_production_ready_divisions": central_evidence.get(
                "production_readiness", {}
            ).get("production_ready_divisions"),
            "central_sandbox_verified_connections": central_evidence.get(
                "runtime_connections", {}
            ).get("sandbox_verified_count"),
            "issues_by_family": dict(sorted(family.items())),
            "issues_by_severity": dict(
                sorted(severity.items(), key=lambda p: SEVERITY_ORDER.get(p[0], 99))
            ),
            "failed_runs_by_repository": dict(sorted(fail_repos.items())),
            "missing_basics_by_category": dict(sorted(missing.items())),
        },
        "repositories": records,
        "central_evidence": central_evidence,
        "recently_merged_pull_requests": merged_prs,
        "bootcamp_learning_queue": queue,
        "measurement_contract": {
            "unit_of_analysis": "repository for inventory metrics; individual issue, pull request, and workflow run for operational observations",
            "workflow_rate_denominator": "completed workflow runs with a non-null conclusion inside the configured date window",
            "test_presence_denominator": "repositories successfully scanned; test-file presence is not test pass rate",
            "missing_data_rule": "unknown or inaccessible is never converted to zero",
            "rate_precision": "rates are rounded to four decimal places and retain their denominator",
        },
        "truth_boundary": "Repository metadata and tree inventory do not prove code correctness, test execution, sandbox execution, integration, live behavior, model training, or production readiness.",
    }


def render_markdown(report: dict[str, Any]) -> str:
    s = report["summary"]
    c = report["coverage"]
    lines = [
        "# DreamCo Portfolio Health & Repair Queue",
        "",
        f"- Generated: {report['generated_at']}",
        f"- Organization: {report['organization']}",
        f"- Coverage: {c['repositories_scanned']}/{c['repositories_discovered']} repositories — {'COMPLETE' if c['complete'] else 'INCOMPLETE'}",
        "- Scope: read-only repository metadata, open issues/PRs, recent Actions outcomes, and Git-tree structure.",
        "",
        "## Portfolio summary",
        "",
        "| Measure | Count |",
        "|---|---:|",
        f"| Repositories | {s['repository_count']} |",
        f"| Open issues | {s['open_issue_count']} |",
        f"| Open pull requests | {s['open_pull_request_count']} |",
        f"| Recently merged PRs (learning candidates) | {s['recently_merged_pull_request_count']} |",
        f"| Recent workflow runs | {s['recent_workflow_run_count']} |",
        f"| Failed workflow runs | {s['failed_workflow_run_count']} |",
        f"| Workflow failure rate | {s['workflow_failure_rate']} (n={s['workflow_rate_denominator']}) |",
        f"| Workflow success rate | {s['workflow_success_rate']} (n={s['workflow_rate_denominator']}) |",
        f"| Pending workflow runs | {s['pending_workflow_run_count']} |",
        f"| Repositories missing test files | {s['repositories_missing_test_files']} |",
        f"| Repositories with test files | {s['repositories_with_test_files']}/{s['repository_test_presence_denominator']} ({s['repository_test_file_presence_rate']}) |",
        f"| Median open issues per repository | {s['median_open_issues_per_repository']} |",
        f"| Median open PRs per repository | {s['median_open_prs_per_repository']} |",
        f"| Repositories missing CI workflows | {s['repositories_missing_ci_workflows']} |",
        f"| Canonical model targets | {s.get('central_model_targets', 'unknown')} |",
        f"| Model targets with weights present | {s.get('central_model_targets_with_weights', 'unknown')} |",
        f"| Model targets with training receipts present | {s.get('central_model_targets_with_training_receipts', 'unknown')} |",
        f"| Production-ready divisions in canonical ledger | {s.get('central_production_ready_divisions', 'unknown')} |",
        f"| Runtime connections with sandbox receipts | {s.get('central_sandbox_verified_connections', 'unknown')} |",
        "",
        "## Canonical model, sandbox, and production evidence",
        "",
    ]
    evidence = report.get("central_evidence", {})
    model = evidence.get("model_fleet", {})
    production = evidence.get("production_readiness", {})
    connections = evidence.get("runtime_connections", {})
    soak = evidence.get("sandbox_soak", {})
    lines.extend(
        [
            f"- Model registry: {model.get('masterbot_registry_count', 'unknown')} MasterBots + {model.get('domain_registry_count', 'unknown')} domain models; unique IDs: {model.get('unique_model_ids', 'unknown')}; population valid: {model.get('registry_population_valid', 'unknown')}.",
            f"- Architecture runtime status: {model.get('architecture_runtime_status', 'unknown')}.",
            f"- Model weights present: {model.get('target_count_with_weights_present', 'unknown')}; training receipts present: {model.get('target_count_with_training_receipt_present', 'unknown')}; full required artifact sets: {model.get('target_count_with_all_required_artifacts_present', 'unknown')}.",
            f"- Production-ready divisions: {production.get('production_ready_divisions', 'unknown')}; trained weight artifacts: {production.get('trained_weight_artifacts', 'unknown')}.",
            f"- Runtime connection receipts: {connections.get('evidence_record_count', 'unknown')}; sandbox-verified: {connections.get('sandbox_verified_count', 'unknown')}; runtime-verified: {connections.get('runtime_verified_count', 'unknown')}.",
            f"- 24-hour sandbox soak: {soak.get('status', 'unknown')} (history file present: {soak.get('history_file_present', 'unknown')}).",
            f"- [120-model registry]({model.get('registry_source_url', 'https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/config/model-fleet-120-registry.json')}) · [runtime connection evidence]({connections.get('source_url', 'https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/config/runtime-connection-evidence.json')}) · [production ledger]({production.get('source_url', 'https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/config/generated/production-evidence-ledger.json')}).",
            "",
            "## All 120 canonical model targets",
            "",
            "| Model ID | Target | Class | Registry status | Parameters | Weights path | Training receipt path | Holdout path | Sandbox receipt | Source |",
            "|---|---|---|---|---:|---|---|---|---|---|",
        ]
    )
    for target in model.get("targets", []):
        artifacts = target.get("artifact_presence", {})
        lines.append(
            f"| {target.get('model_id', 'unknown')} | {target.get('model_name', 'unknown')} | {target.get('model_class', 'unknown')} | {target.get('model_status', 'unknown')} | {target.get('parameter_count_target', 'unknown')} | {artifacts.get('weights', False)} | {artifacts.get('training_receipt', False)} | {artifacts.get('private_holdout', False)} | {target.get('sandbox_receipt_status', 'unknown')} | [registry]({target.get('source_url', 'https://github.com/DreamCo-Technologies/Dreamcobots')}) |"
        )
    lines.extend(
        [
            "",
            "## Repository status",
            "",
            "| Repository | Language | Issues | PRs | Green runs | Failed runs | Missing foundations | Needs testing | Sandbox | Integration | Live | Production |",
            "|---|---|---:|---:|---:|---:|---|---|---|---|---|---|",
        ]
    )
    for r in report["repositories"]:
        board = r["status_board"]
        missing_text = ", ".join(board["missing_foundations"]) or "none observed"
        lines.append(
            f"| [{r['repository']}]({r['html_url']}) | {r['language'] or '—'} | {r['open_issue_count']} | {r['open_pr_count']} | {r['successful_workflow_run_count']} | {r['failed_workflow_run_count']} | {missing_text} | {board['needs_testing']} | {board['sandboxed']} | {board['integration_tested']} | {board['live_verified']} | {board['production_ready']} |"
        )
    lines.extend(["", "## Open issues requiring triage", ""])
    for x in sorted(
        (x for r in report["repositories"] for x in r["issues"]),
        key=lambda x: (
            SEVERITY_ORDER.get(x["severity"], 99),
            x["repository"],
            x["number"],
        ),
    ):
        lines.append(
            f"- [{x['repository']} #{x['number']}: {x['title']}]({x['url']}) — {x['failure_family']} / {x['severity']} / {x['priority']} / {x['triage_state']}"
        )
    lines.extend(["", "## Failed workflow runs", ""])
    for r in report["repositories"]:
        for x in r["workflow_runs"]:
            if x["conclusion"] in {"failure", "timed_out", "action_required"}:
                lines.append(
                    f"- [{r['repository']} · {x['name']} · run {x['run_id']}]({x['url']}) — {x['conclusion']} on {x['head_sha']}"
                )
    merged_rows = report.get("recently_merged_pull_requests", [])
    lines.extend(
        [
            "",
            "## Recently merged changes for Buddy to study",
            "",
            "A merge is a lesson candidate, not proof of success; each change must be reproduced and independently verified before Buddy can learn from it.",
            "",
        ]
    )
    if not merged_rows:
        lines.append(
            "No recently merged pull requests were observed in the configured time window."
        )
    for row in merged_rows:
        lines.append(
            f"- [{row['repository']} PR #{row['number']}: {row['title']}]({row['url']}) — "
            f"merge is a lesson candidate, not proof of success; merge commit: {row.get('merge_commit_sha') or 'unavailable'}."
        )
    lines.extend(["", "## Missing repository foundations", ""])
    for r in report["repositories"]:
        if r["tree"]["missing_basics"]:
            lines.append(
                f"- [{r['repository']}]({r['html_url']}): "
                + ", ".join(r["tree"]["missing_basics"])
            )
    lines.extend(["", "## Coverage gaps", ""])
    for x in c["inaccessible"]:
        lines.append(
            f"- [{x['repository']}]({x['source']}) — {x['status']}: {x['reason']}"
        )
    lines.extend(
        [
            "",
            "## Buddy Bootcamp learning queue",
            "",
            f"Queued learning tasks: {len(report['bootcamp_learning_queue'])}. Each task links to its originating issue and requires reproduction, baseline, bounded repair, focused tests, regression, independent verification, and teach-back. Tasks are not training-eligible until rights and data handling are reviewed.",
            "",
            "## Status truth",
            "",
            "Source files, test files, workflows, and historical green runs do not establish current sandbox, integration, live, or production verification. Those states remain NOT VERIFIED until exact-SHA receipts exist.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--org", default="DreamCo-Technologies")
    p.add_argument("--max-pages", type=int, default=MAX_PAGES)
    p.add_argument("--workflow-days", type=int, default=DEFAULT_WORKFLOW_DAYS)
    p.add_argument(
        "--max-issue-pages",
        type=int,
        default=None,
        help="Independent bounded open-issue page limit (1-50); defaults to --max-pages",
    )
    p.add_argument("--out-json", default="reports/dreamco-portfolio-scan.json")
    p.add_argument("--out-markdown", default="reports/DREAMCO_PORTFOLIO_HEALTH.md")
    p.add_argument(
        "--out-learning-queue", default="reports/buddy-portfolio-bootcamp-queue.json"
    )
    a = p.parse_args(argv)
    if a.max_pages < 1 or a.workflow_days < 1:
        p.error("--max-pages and --workflow-days must be positive")
    if (
        a.max_issue_pages is not None
        and not 1 <= a.max_issue_pages <= MAX_ISSUE_PAGE_BUDGET
    ):
        p.error("--max-issue-pages must be between 1 and 50")
    try:
        report = build_portfolio(
            a.org, a.max_pages, a.workflow_days, max_issue_pages=a.max_issue_pages
        )
        outputs = [
            (a.out_json, json.dumps(report, indent=2, sort_keys=True) + "\n"),
            (a.out_markdown, render_markdown(report)),
            (
                a.out_learning_queue,
                json.dumps(
                    {
                        "schema": "dreamco.buddy.portfolio_bootcamp_queue.v1",
                        "tasks": report["bootcamp_learning_queue"],
                    },
                    indent=2,
                    sort_keys=True,
                )
                + "\n",
            ),
        ]
        from pathlib import Path

        for name, content in outputs:
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError(
                    "Output paths must be repository-relative without traversal"
                )
            target = Path(*path.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        print(
            json.dumps(
                {
                    "coverage_complete": report["coverage"]["complete"],
                    "repositories_scanned": report["coverage"]["repositories_scanned"],
                    "repositories_discovered": report["coverage"][
                        "repositories_discovered"
                    ],
                    "summary": report["summary"],
                },
                indent=2,
            )
        )
        return 0 if report["coverage"]["complete"] else 2
    except (
        OSError,
        RuntimeError,
        ValueError,
        subprocess.SubprocessError,
        json.JSONDecodeError,
    ) as exc:
        print(f"PORTFOLIO_SCAN_BLOCKED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
