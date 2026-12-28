"""Build a paginated public issue catalog without disclosing private repository metadata."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

PER_PAGE = 100
MAX_PUBLISH_BYTES = 80 * 1024 * 1024
MAX_EVIDENCE_PER_KIND = 32
MAX_PAGES = int(os.environ.get("ISSUE_CATALOG_MAX_PAGES", "10000"))
PUBLIC_VISIBILITY = {"public"}
PRIVATE_VISIBILITY = {"private", "internal"}
VALID_VISIBILITY = PUBLIC_VISIBILITY | PRIVATE_VISIBILITY
CATEGORY_RULES = (
    (
        "security",
        ("security", "secret", "credential", "vulnerability", "codeql", "gitleaks"),
    ),
    (
        "ci_workflow",
        ("actions run", "workflow", "github actions", "ci failure", "ci-failure"),
    ),
    (
        "dependencies",
        ("dependency", "dependencies", "npm", "pip", "package", "lockfile"),
    ),
    (
        "tests_and_quality",
        ("test", "pytest", "benchmark", "quality gate", "lint", "typecheck"),
    ),
    (
        "production_readiness",
        (
            "production",
            "readiness",
            "certification",
            "release gate",
            "rollback",
            "live verification",
        ),
    ),
    (
        "division_learning",
        (
            "division",
            "masterbot",
            "curriculum",
            "learning path",
            "bootcamp",
            "training",
            "mastery",
        ),
    ),
    (
        "runtime_integrations",
        (
            "runtime",
            "integration",
            "dispatch",
            "api",
            "provider",
            "database",
            "sandbox",
        ),
    ),
    ("documentation", ("docs", "documentation", "markdown", "readme", "catalog")),
)


def clean_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


GRAPHQL_ISSUES_QUERY = """
query DreamCoIssueCatalog($owner: String!, $name: String!, $first: Int!, $after: String) {
  repository(owner: $owner, name: $name) {
    issues(first: $first, after: $after, states: [OPEN, CLOSED], orderBy: {field: UPDATED_AT, direction: DESC}) {
      nodes {
        __typename
        number
        title
        body
        state
        url
        createdAt
        updatedAt
        labels(first: 100) { nodes { name } pageInfo { hasNextPage } }
      }
      pageInfo { hasNextPage endCursor }
    }
  }
}
"""


def gh_api(owner: str, name: str, after: str | None, per_page: int) -> Any:
    """Fetch one GraphQL cursor page from GitHub's issue connection."""
    command = [
        "gh",
        "api",
        "graphql",
        "-f",
        f"query={GRAPHQL_ISSUES_QUERY}",
        "-F",
        f"owner={owner}",
        "-F",
        f"name={name}",
        "-F",
        f"first={per_page}",
    ]
    if after is not None:
        command.extend(["-F", f"after={after}"])
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "GitHub GraphQL issue query failed")
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("GitHub GraphQL returned invalid JSON") from exc
    if payload.get("errors"):
        raise RuntimeError("GitHub GraphQL issue query returned errors")
    return payload


def collect_issues(
    repo: str,
    api_call: Callable[[str, str, str | None, int], Any] = gh_api,
    per_page: int = PER_PAGE,
    max_pages: int = MAX_PAGES,
    retain_body: bool = True,
    public_details: bool = True,
) -> list[dict[str, Any]]:
    """Follow GitHub GraphQL cursors until exhausted; never publish partial scans."""
    if not repo or "/" not in repo or repo.startswith("/") or repo.endswith("/"):
        raise ValueError("repository must be owner/name")
    if per_page < 1 or per_page > 100 or max_pages < 1:
        raise ValueError("per_page must be 1..100 and max_pages must be positive")
    owner, name = repo.split("/", 1)
    collected: dict[int, dict[str, Any]] = {}
    cursor: str | None = None
    seen_cursors: set[str] = set()
    for page in range(1, max_pages + 1):
        payload = api_call(owner, name, cursor, per_page)
        if not isinstance(payload, dict) or payload.get("errors"):
            raise RuntimeError(
                f"GitHub returned an invalid GraphQL response on page {page}"
            )
        data = payload.get("data")
        repository = data.get("repository") if isinstance(data, dict) else None
        connection = repository.get("issues") if isinstance(repository, dict) else None
        if not isinstance(connection, dict):
            raise TypeError(f"GitHub returned no issue connection on page {page}")
        rows = connection.get("nodes")
        page_info = connection.get("pageInfo")
        if not isinstance(rows, list) or not isinstance(page_info, dict):
            raise TypeError(
                f"GitHub returned malformed issue pagination on page {page}"
            )
        for row in rows:
            if not isinstance(row, dict) or row.get("__typename") not in (
                None,
                "Issue",
            ):
                continue
            try:
                number = int(row["number"])
            except (KeyError, TypeError, ValueError) as exc:
                raise RuntimeError(
                    f"GitHub returned an issue without a valid number on page {page}"
                ) from exc
            labels_connection = row.get("labels") or {}
            if not isinstance(labels_connection, dict):
                raise TypeError(f"GitHub returned malformed labels for issue #{number}")
            label_page_info = labels_connection.get("pageInfo")
            if (
                not isinstance(label_page_info, dict)
                or label_page_info.get("hasNextPage") is not False
            ):
                raise RuntimeError(
                    f"GitHub returned incomplete label pagination for issue #{number}"
                )
            label_nodes = labels_connection.get("nodes", [])
            if not isinstance(label_nodes, list):
                raise TypeError(f"GitHub returned malformed labels for issue #{number}")
            labels = sorted(
                {
                    clean_text(lb.get("name"))
                    for lb in label_nodes
                    if isinstance(lb, dict) and clean_text(lb.get("name"))
                }
            )
            state = str(row.get("state", "")).lower()
            if state not in {"open", "closed"}:
                raise RuntimeError(
                    f"GitHub returned an unsupported issue state for #{number}"
                )
            if not public_details:
                collected[number] = {"number": number, "state": state}
                continue
            body = str(row.get("body") or "")
            collected[number] = {
                "number": number,
                "title": clean_text(row.get("title", "")),
                **({"body": body} if retain_body and public_details else {}),
                **(
                    bounded_evidence(body, repo)
                    if not retain_body and public_details
                    else {}
                ),
                "state": state,
                "html_url": str(row.get("url", "")),
                "created_at": str(row.get("createdAt", "")),
                "updated_at": str(row.get("updatedAt", "")),
                "labels": labels,
            }
        has_next = page_info.get("hasNextPage")
        next_cursor = page_info.get("endCursor")
        if has_next is False:
            return sorted(
                collected.values(), key=lambda x: (x["state"] != "open", -x["number"])
            )
        if has_next is not True or not isinstance(next_cursor, str) or not next_cursor:
            raise RuntimeError(
                f"GitHub returned incomplete cursor metadata on page {page}; refusing partial output"
            )
        if next_cursor in seen_cursors or next_cursor == cursor:
            raise RuntimeError(
                f"GitHub repeated an issue cursor on page {page}; refusing partial output"
            )
        seen_cursors.add(next_cursor)
        cursor = next_cursor
    raise RuntimeError(
        f"Issue catalog exceeded safety limit of {max_pages} cursor pages; refusing partial output"
    )


def gh_repositories_api(org: str, page: int, per_page: int) -> Any:
    """Fetch one REST page of repositories visible to the workflow token."""
    visibility_scope = (
        "all"
        if os.environ.get("ISSUE_CATALOG_PRIVATE_COVERAGE_VERIFIED", "true").lower()
        == "true"
        else "public"
    )
    endpoint = (
        f"orgs/{org}/repos?type={visibility_scope}&per_page={per_page}&page={page}"
    )
    result = subprocess.run(
        ["gh", "api", endpoint], capture_output=True, text=True, check=False
    )
    if result.returncode:
        raise RuntimeError(
            result.stderr.strip() or "GitHub organization repository discovery failed"
        )
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            "GitHub returned invalid JSON for organization repositories"
        ) from exc
    if not isinstance(payload, list):
        raise TypeError("GitHub returned a malformed organization repository page")
    return payload


def collect_organization_issues(
    org: str,
    repositories_api: Callable[[str, int, int], Any] = gh_repositories_api,
    issues_api: Callable[[str, str, str | None, int], Any] = gh_api,
    per_page: int = PER_PAGE,
    max_pages: int = MAX_PAGES,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Discover all visible repositories and scan issues while retaining visibility in memory."""
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", org or ""):
        raise ValueError("GITHUB_ORGANIZATION must be a valid organization login")
    if per_page < 1 or per_page > 100 or max_pages < 1:
        raise ValueError("per_page must be 1..100 and max_pages must be positive")
    repositories: list[dict[str, Any]] = []
    seen_repositories: set[str] = set()
    for page in range(1, max_pages + 1):
        page_rows = repositories_api(org, page, per_page)
        if not isinstance(page_rows, list):
            raise TypeError(
                f"GitHub returned malformed repository inventory page {page}"
            )
        for item in page_rows:
            if not isinstance(item, dict):
                raise TypeError(
                    f"GitHub returned malformed repository metadata on page {page}"
                )
            full_name = clean_text(item.get("full_name"))
            if not full_name or full_name.split("/", 1)[0].casefold() != org.casefold():
                raise RuntimeError(
                    f"GitHub returned a repository outside {org} or without full_name"
                )
            if full_name.casefold() in seen_repositories:
                raise RuntimeError(
                    f"GitHub repeated repository {full_name}; refusing ambiguous inventory"
                )
            visibility = clean_text(item.get("visibility")).lower()
            if visibility not in VALID_VISIBILITY:
                raise RuntimeError(
                    "GitHub repository visibility is missing or unsupported; refusing public publication"
                )
            seen_repositories.add(full_name.casefold())
            repositories.append(
                {
                    "full_name": full_name,
                    "archived": bool(item.get("archived", False)),
                    "visibility": visibility,
                }
            )
        if len(page_rows) < per_page:
            break
    else:
        raise RuntimeError(
            f"Organization repository inventory exceeded {max_pages} pages; refusing partial scan"
        )

    private_coverage_verified = (
        os.environ.get("ISSUE_CATALOG_PRIVATE_COVERAGE_VERIFIED", "true").lower()
        == "true"
    )
    rows: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    repository_results: list[dict[str, Any]] = []
    for repository in repositories:
        full_name = repository["full_name"]
        try:
            found = collect_issues(
                full_name,
                api_call=issues_api,
                per_page=per_page,
                max_pages=max_pages,
                retain_body=False,
                public_details=repository["visibility"] == "public",
            )
            for issue in found:
                rows.append(
                    {
                        **issue,
                        "repository_full_name": full_name,
                        "repository_visibility": repository["visibility"],
                    }
                )
            repository_results.append(
                {
                    "repository_full_name": full_name,
                    "visibility": repository["visibility"],
                    "archived": repository["archived"],
                    "status": "complete",
                    "issue_count": len(found),
                    "open_count": sum(x["state"] == "open" for x in found),
                    "closed_count": sum(x["state"] == "closed" for x in found),
                }
            )
        except (OSError, RuntimeError, TypeError, ValueError, KeyError) as exc:
            failures.append(
                {
                    "repository_full_name": full_name,
                    "visibility": repository["visibility"],
                    "error": clean_text(exc)[:500],
                }
            )
            repository_results.append(
                {
                    "repository_full_name": full_name,
                    "visibility": repository["visibility"],
                    "archived": repository["archived"],
                    "status": "incomplete",
                    "error": clean_text(exc)[:500],
                }
            )

    public_repositories = [x for x in repository_results if x["visibility"] == "public"]
    private_repositories = [
        x for x in repository_results if x["visibility"] in PRIVATE_VISIBILITY
    ]
    public_failures = [x for x in failures if x["visibility"] == "public"]
    private_failures = [x for x in failures if x["visibility"] in PRIVATE_VISIBILITY]
    coverage = {
        "organization": org,
        "inventory_source": "GitHub organization repositories REST API; repositories visible to the configured token",
        "repositories_discovered": len(repositories),
        "repositories_scanned": len(repositories) - len(failures),
        "repositories_failed": len(failures),
        "organization_scan_complete": bool(repositories)
        and not failures
        and private_coverage_verified,
        "private_coverage_verified": private_coverage_verified,
        "public_repositories": public_repositories,
        "public_failures": public_failures,
        "public_repositories_discovered": len(public_repositories),
        "public_repositories_scanned": sum(
            x["status"] == "complete" for x in public_repositories
        ),
        "public_repositories_failed": len(public_failures),
        "public_catalog_complete": bool(public_repositories) and not public_failures,
        "private_repositories": private_repositories,
        "private_failures": private_failures,
        "private_repositories_discovered": len(private_repositories),
        "private_repositories_scanned": sum(
            x["status"] == "complete" for x in private_repositories
        ),
        "private_repositories_failed": len(private_failures),
    }
    return rows, coverage


def classify_issue(issue: dict[str, Any]) -> str:
    text = (" ".join(issue.get("labels", [])) + " " + issue.get("title", "")).lower()
    for category, terms in CATEGORY_RULES:
        if any(term in text for term in terms):
            return category
    if any(
        term in text for term in ("feature", "enhancement", "build", "create", "add ")
    ):
        return "feature_requests"
    return "other"


def priority(issue: dict[str, Any], category: str) -> str:
    labels = [x.lower() for x in issue.get("labels", [])]
    explicit_priority = next(
        (
            level.upper()
            for level in ("p0", "p1", "p2", "p3")
            if f"priority:{level}" in labels
        ),
        None,
    )
    if explicit_priority:
        return explicit_priority
    if "priority:critical" in labels or "severity:critical" in labels:
        return "P0"
    if (
        "severity:high" in labels
        or "priority:high" in labels
        or category == "security"
        or "status:blocked" in labels
    ):
        return "P1"
    if category in {"ci_workflow", "production_readiness", "tests_and_quality"}:
        return "P2"
    return "P3"


def lifecycle(issue: dict[str, Any]) -> str:
    for label in issue.get("labels", []):
        if label.lower().startswith("status:"):
            return label.split(":", 1)[1]
    return "untriaged"


def label_value(labels: list[str], prefixes: tuple[str, ...], default: str) -> str:
    for label in labels:
        lowered = label.lower()
        for prefix in prefixes:
            if lowered.startswith(prefix):
                return clean_text(label[len(prefix) :]) or default
    return default


def extract_evidence(body: str) -> dict[str, list[str]]:
    run_urls = sorted(
        set(
            re.findall(
                r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/actions/runs/\d+(?:/jobs/\d+)?",
                body,
            )
        )
    )
    run_ids = sorted(
        set(
            re.findall(
                r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/actions/runs/(\d+)",
                body,
            )
        )
    )
    commit_shas = sorted(
        set(
            re.findall(
                r"\b(?:commit|sha|head|merge commit)\s*(?:[:=#]|\bis\b)\s*([0-9a-f]{7,40})\b",
                body,
                re.IGNORECASE,
            )
        )
    )
    file_paths = sorted(
        {
            path.rstrip(".,:;)")
            for path in re.findall(
                r"(?<![A-Za-z0-9_./-])((?:\.github/workflows|tools|tests|config|scripts|src|website|docs|reports|artifacts)/[A-Za-z0-9_./-]+)",
                body,
            )
        }
    )
    return {
        "workflow_run_ids": run_ids,
        "workflow_log_urls": run_urls,
        "commit_shas": commit_shas,
        "file_paths": file_paths,
    }


def extract_related_prs(body: str, repository: str) -> list[str]:
    urls = set(
        re.findall(
            r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/pull/\d+",
            body,
        )
    )
    numbers = set(re.findall(r"\b(?:PR|pull request)\s*#(\d+)\b", body, re.IGNORECASE))
    urls.update(f"https://github.com/{repository}/pull/{number}" for number in numbers)
    return sorted(urls)


def bounded_evidence(body: str, repository: str) -> dict[str, Any]:
    evidence = extract_evidence(body)
    related_prs = extract_related_prs(body, repository)
    counts = {name: len(values) for name, values in evidence.items()}
    counts["related_prs"] = len(related_prs)
    return {
        "evidence": {
            name: values[:MAX_EVIDENCE_PER_KIND] for name, values in evidence.items()
        },
        "related_prs": related_prs[:MAX_EVIDENCE_PER_KIND],
        "evidence_reference_counts": counts,
    }


def related_key(title: str) -> str:
    """Conservative title grouping; a group is not proof of a shared defect."""
    title = title.strip().lower()
    match = re.match(r"actions run\s+\d+\s+failed:\s*(.+)$", title)
    if match:
        title = "actions failure: " + match.group(1)
    title = re.sub(r"\([0-9a-f]{8,40}\)", "", title)
    title = re.sub(r"\b(?:run|commit|sha)\s*[#:=]?\s*[0-9a-f]{7,40}\b", "", title)
    title = re.sub(r"\s+", " ", title).strip(" -:[]")
    return hashlib.sha256(title.encode("utf-8")).hexdigest()[:16]


def public_coverage(coverage: dict[str, Any] | None) -> dict[str, Any]:
    if not coverage:
        return {
            "complete": False,
            "public_catalog_complete": False,
            "organization_scan_complete": False,
            "private_repositories_redacted": 0,
            "private_details_persisted": False,
            "private_detail_persistence_blocker": "organization coverage was not supplied",
            "repositories": [],
            "failures": [],
        }
    public_repositories = coverage.get("public_repositories", [])
    private_repositories = coverage.get("private_repositories", [])
    public_failures = coverage.get("public_failures", [])
    private_failures = coverage.get("private_failures", [])
    public_complete = bool(coverage.get("public_catalog_complete", False))
    private_coverage_verified = bool(coverage.get("private_coverage_verified", True))
    private_details_persisted = private_coverage_verified and not private_repositories
    return {
        "organization": coverage.get("organization"),
        "inventory_source": coverage.get("inventory_source"),
        "repositories_discovered": len(public_repositories),
        "repositories_scanned": sum(
            x.get("status") == "complete" for x in public_repositories
        ),
        "repositories_failed": len(public_failures),
        "complete": public_complete
        and bool(coverage.get("organization_scan_complete"))
        and private_coverage_verified
        and private_details_persisted,
        "public_catalog_complete": public_complete,
        "organization_scan_complete": bool(coverage.get("organization_scan_complete"))
        and private_coverage_verified,
        "private_coverage_verified": private_coverage_verified,
        "repositories": public_repositories,
        "failures": public_failures,
        "private_repositories_redacted": (
            len(private_repositories) if private_coverage_verified else "unverified"
        ),
        "private_repositories_scanned": (
            sum(x.get("status") == "complete" for x in private_repositories)
            if private_coverage_verified
            else None
        ),
        "private_scan_failures": (
            len(private_failures) if private_coverage_verified else None
        ),
        "private_details_persisted": private_details_persisted,
        "private_detail_persistence_blocker": (
            "private_catalog_sink_not_configured"
            if private_repositories
            else (
                "organization_read_token_missing_private_coverage_unverified"
                if not private_coverage_verified
                else None
            )
        ),
    }


def build_catalog(
    rows: list[dict[str, Any]],
    generated_at: str | None = None,
    coverage: dict[str, Any] | None = None,
) -> dict[str, Any]:
    generated_at = generated_at or datetime.now(UTC).replace(microsecond=0).isoformat()
    issues, groups, counts = [], defaultdict(list), Counter()
    for row in rows:
        if row.get("repository_visibility") != "public":
            continue
        category = classify_issue(row)
        key = related_key(row.get("title", ""))
        repository = clean_text(
            row.get("repository_full_name")
            or os.environ.get("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots")
        )
        labels = list(row.get("labels", []))
        body = str(row.get("body") or "")
        projection = (
            {
                name: row[name]
                for name in ("evidence", "related_prs", "evidence_reference_counts")
            }
            if "evidence_reference_counts" in row
            else bounded_evidence(body, repository)
        )
        evidence = projection["evidence"]
        item = {
            "number": int(row["number"]),
            "title": clean_text(row.get("title", "")),
            "state": row["state"],
            "html_url": row.get("html_url", ""),
            "created_at": row.get("created_at", ""),
            "updated_at": row.get("updated_at", ""),
            "labels": labels,
            "repository_full_name": repository,
            "repository_visibility": "public",
            "category": category,
            "priority": priority(row, category),
            "lifecycle": lifecycle(row),
            "root_cause_family": label_value(
                labels, ("root-cause:", "cause:"), "untriaged"
            ),
            "affected_subsystem": label_value(
                labels, ("subsystem:", "component:"), "unclassified"
            ),
            "affected_division": label_value(
                labels, ("division:", "div:"), "DIV-UNASSIGNED"
            ),
            "failure_type": label_value(labels, ("failure:", "type:"), "unclassified"),
            **projection,
            "next_action": (
                "inspect_exact_workflow_run_and_failed_step"
                if evidence["workflow_run_ids"]
                else (
                    "reproduce_from_linked_commit_and_files"
                    if evidence["commit_shas"] or evidence["file_paths"]
                    else (
                        "verify_merged_fix_and_post_merge_evidence"
                        if row["state"] == "closed"
                        else "triage_issue_and_collect_exact_evidence"
                    )
                )
            ),
            "root_cause_verified": False,
            "related_group_key": key,
            "related_group_basis": "normalized_title_only_candidate",
        }
        issues.append(item)
        groups[key].append((repository, int(row["number"])))
        counts[category] += 1
    # Normalize memberships once. Repeating every group member on every
    # issue made a recurring CI family quadratic in both memory and disk.
    group_index = {
        key: [
            {"repository": repository, "number": number}
            for repository, number in sorted(members)
        ]
        for key, members in sorted(groups.items())
    }
    for item in issues:
        item["related_issue_count"] = len(group_index[item["related_group_key"]])

    sanitized_coverage = public_coverage(coverage)
    return {
        "schema": "dreamco.github_issue_catalog.v3",
        "related_groups": group_index,
        "evidence_reference_limit_per_kind": MAX_EVIDENCE_PER_KIND,
        "generated_at": generated_at,
        "repository": os.environ.get(
            "GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots"
        ),
        "organization": sanitized_coverage.get("organization"),
        "coverage": sanitized_coverage,
        "scope": (
            "Detailed issue records from every scanned public organization repository; "
            "related memberships are normalized by group key; private repositories are scanned for coverage but their names and issue details "
            "are withheld from this public artifact; pull requests are excluded."
        ),
        "privacy": (
            "Issue bodies and comments are parsed only for public evidence references and are not stored. "
            "Private repository names, issue titles, labels, URLs, bodies, and per-repository errors are never published."
        ),
        "counts": {
            "total": len(issues),
            "open": sum(x["state"] == "open" for x in issues),
            "closed": sum(x["state"] == "closed" for x in issues),
            "categories": dict(sorted(counts.items())),
        },
        "issues": sorted(
            issues,
            key=lambda x: (
                x["state"] != "open",
                x["category"],
                x["repository_full_name"],
                -x["number"],
            ),
        ),
    }


def render_markdown(catalog: dict[str, Any]) -> str:
    counts = catalog["counts"]
    coverage = catalog["coverage"]
    lines = [
        "# DreamCo public GitHub issue catalog",
        "",
        f"**Generated:** {catalog['generated_at']}  ",
        f"**Organization:** [{catalog.get('organization') or catalog['repository'].split('/', 1)[0]}](https://github.com/{catalog.get('organization') or catalog['repository'].split('/', 1)[0]})  ",
        f"**Public issues:** {counts['total']} — {counts['open']} open, {counts['closed']} closed. Pull requests are excluded.  ",
        f"**Public repository scan:** {coverage.get('repositories_scanned', 0)}/{coverage.get('repositories_discovered', 0)}; complete = {str(coverage.get('public_catalog_complete', False)).lower()}.  ",
        f"**Organization scan:** complete = {str(coverage.get('organization_scan_complete', False)).lower()}; overall detail catalog complete = {str(coverage.get('complete', False)).lower()}.  ",
        f"**Private repositories:** {coverage.get('private_repositories_redacted', 0)} redacted; coverage verified = {str(coverage.get('private_coverage_verified', False)).lower()}; issue details persisted = {str(coverage.get('private_details_persisted', False)).lower()}.",
        "",
        "Private repository names, issue titles, labels, URLs, bodies, and per-repository errors are intentionally withheld. Without DREAMCO_ORG_READ_TOKEN, only public repositories are enumerated and private coverage is explicitly unverified; the overall organization catalog remains incomplete. A private detail catalog remains blocked until an approved private storage destination is configured.",
        "",
        "This index links only to canonical public GitHub issue records. Search-engine crawling and indexing are not guaranteed.",
        "",
        "Related-title groups are triage candidates only, not proof of a shared root cause or duplicate defect. Root-cause verification remains false until exact workflow, failed step, commit, logs, and source are reviewed.",
        "",
        "Issue bodies and comments are not stored. Public evidence references are bounded samples (up to 32 per kind); exact distinct counts and the original canonical issue link preserve discoverability. Related-title memberships are stored once in the JSON group index.",
        "",
        "## Category totals",
        "",
        "| Category | Total | Open | Closed |",
        "|---|---:|---:|---:|",
    ]
    categories = sorted({x["category"] for x in catalog["issues"]})
    for category in categories:
        subset = [x for x in catalog["issues"] if x["category"] == category]
        opened = sum(x["state"] == "open" for x in subset)
        lines.append(
            f"| {category.replace('_', ' ').title()} | {len(subset)} | {opened} | {len(subset) - opened} |"
        )
    for category in categories:
        lines += ["", f"## {category.replace('_', ' ').title()}", ""]
        for item in (x for x in catalog["issues"] if x["category"] == category):
            title = (
                item["title"]
                .replace("\\", "\\\\")
                .replace("[", "\\[")
                .replace("]", "\\]")
            )
            related = (
                f"; {item['related_issue_count']} related-title candidates"
                if item["related_issue_count"] > 1
                else ""
            )
            lines.append(
                f"- [{item['repository_full_name']} #{item['number']} — {title}]({item['html_url']}) "
                f"({item['state']}; {item['priority']}; {item['lifecycle']}; "
                f"{item['root_cause_family']}; {item['affected_subsystem']}; {item['affected_division']}{related})"
            )
            evidence = item["evidence"]
            if evidence["workflow_log_urls"]:
                lines.append("  - Runs: " + ", ".join(evidence["workflow_run_ids"]))
                lines.append("  - Logs: " + ", ".join(evidence["workflow_log_urls"]))
            if evidence["commit_shas"]:
                lines.append("  - Commits: " + ", ".join(evidence["commit_shas"]))
            if evidence["file_paths"]:
                lines.append("  - Files: " + ", ".join(evidence["file_paths"]))
            if item["related_prs"]:
                lines.append("  - Related PRs: " + ", ".join(item["related_prs"]))
            counts = item["evidence_reference_counts"]
            if any(count > MAX_EVIDENCE_PER_KIND for count in counts.values()):
                lines.append(
                    "  - Evidence sample truncated; inspect canonical issue for complete references."
                )
            lines.append(
                f"  - Next action: {item['next_action']}; root cause verified = false."
            )
    lines += [
        "",
        "---",
        "",
        "Generated by tools/build_issue_catalog.py; see .github/workflows/issue-catalog.yml.",
        "",
    ]
    return "\n".join(lines)


def write_catalog(
    catalog: dict[str, Any],
    json_path: Path,
    markdown_path: Path,
    max_bytes: int = MAX_PUBLISH_BYTES,
) -> None:
    """Bound encoded output before replacing either existing artifact."""
    if max_bytes <= 0 or max_bytes > MAX_PUBLISH_BYTES or json_path == markdown_path:
        raise ValueError("invalid catalog publication limit or output paths")
    pending: list[tuple[Path, Path]] = []
    try:
        for destination, chunks in (
            (
                json_path,
                json.JSONEncoder(ensure_ascii=False, separators=(",", ":")).iterencode(
                    catalog
                ),
            ),
            (markdown_path, (render_markdown(catalog),)),
        ):
            destination.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                dir=destination.parent, delete=False
            ) as output:
                temporary = Path(output.name)
                pending.append((temporary, destination))
                size = 0
                for chunk in chunks:
                    encoded = chunk.encode("utf-8")
                    size += len(encoded)
                    if size + 1 > max_bytes:
                        raise RuntimeError(
                            "issue catalog exceeds safe publication size; previous artifacts retained"
                        )
                    output.write(encoded)
                output.write(b"\n")
        for temporary, destination in pending:
            temporary.replace(destination)
    finally:
        for temporary, _ in pending:
            temporary.unlink(missing_ok=True)


def main() -> int:
    repo = os.environ.get("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots")
    org = os.environ.get("GITHUB_ORGANIZATION", repo.split("/", 1)[0])
    rows, coverage = collect_organization_issues(org)
    catalog = build_catalog(rows, coverage=coverage)
    json_path = Path(os.environ.get("ISSUE_CATALOG_JSON", "reports/issue-catalog.json"))
    markdown_path = Path(
        os.environ.get("ISSUE_CATALOG_MARKDOWN", "docs/ISSUE_CATALOG.md")
    )
    if not catalog["coverage"].get("public_catalog_complete", False):
        print(
            "public issue catalog is incomplete; refusing to publish partial public coverage as complete",
            file=sys.stderr,
        )
        return 1
    write_catalog(catalog, json_path, markdown_path)
    summary = {
        "counts": catalog["counts"],
        "coverage": {
            key: catalog["coverage"].get(key)
            for key in (
                "repositories_discovered",
                "repositories_scanned",
                "repositories_failed",
                "public_catalog_complete",
                "organization_scan_complete",
                "private_coverage_verified",
                "private_repositories_redacted",
                "private_repositories_scanned",
                "private_scan_failures",
                "private_details_persisted",
                "complete",
            )
        },
    }
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, TypeError, ValueError, KeyError) as exc:
        print(f"issue catalog failed: {clean_text(exc)}", file=sys.stderr)
        raise SystemExit(1)
