#!/usr/bin/env python3
"""Build a complete, privacy-minimized GitHub issue catalog."""
from __future__ import annotations
import hashlib, json, os, re, subprocess, sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

PER_PAGE = 100
MAX_PAGES = int(os.environ.get("ISSUE_CATALOG_MAX_PAGES", "10000"))
CATEGORY_RULES = (
    ("security", ("security", "secret", "credential", "vulnerability", "codeql", "gitleaks")),
    ("ci_workflow", ("actions run", "workflow", "github actions", "ci failure", "ci-failure")),
    ("dependencies", ("dependency", "dependencies", "npm", "pip", "package", "lockfile")),
    ("tests_and_quality", ("test", "pytest", "benchmark", "quality gate", "lint", "typecheck")),
    ("production_readiness", ("production", "readiness", "certification", "release gate", "rollback", "live verification")),
    ("division_learning", ("division", "masterbot", "curriculum", "learning path", "bootcamp", "training", "mastery")),
    ("runtime_integrations", ("runtime", "integration", "dispatch", "api", "provider", "database", "sandbox")),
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
        "gh", "api", "graphql",
        "-f", f"query={GRAPHQL_ISSUES_QUERY}",
        "-F", f"owner={owner}",
        "-F", f"name={name}",
        "-F", f"first={per_page}",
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

def collect_issues(repo: str, api_call: Callable[[str, str, str | None, int], Any] = gh_api,
                   per_page: int = PER_PAGE, max_pages: int = MAX_PAGES) -> list[dict[str, Any]]:
    """Follow GitHub GraphQL cursors until exhausted; never publish partial scans."""
    if not repo or "/" not in repo or repo.startswith("/") or repo.endswith("/"):
        raise ValueError("GITHUB_REPOSITORY must be owner/name")
    if per_page < 1 or per_page > 100 or max_pages < 1:
        raise ValueError("per_page must be 1..100 and max_pages must be positive")
    owner, name = repo.split("/", 1)
    collected: dict[int, dict[str, Any]] = {}
    cursor: str | None = None
    seen_cursors: set[str] = set()
    for page in range(1, max_pages + 1):
        payload = api_call(owner, name, cursor, per_page)
        if not isinstance(payload, dict) or payload.get("errors"):
            raise RuntimeError(f"GitHub returned an invalid GraphQL response on page {page}")
        data = payload.get("data")
        repository = data.get("repository") if isinstance(data, dict) else None
        connection = repository.get("issues") if isinstance(repository, dict) else None
        if not isinstance(connection, dict):
            raise RuntimeError(f"GitHub returned no issue connection on page {page}")
        rows = connection.get("nodes")
        page_info = connection.get("pageInfo")
        if not isinstance(rows, list) or not isinstance(page_info, dict):
            raise RuntimeError(f"GitHub returned malformed issue pagination on page {page}")
        for row in rows:
            if not isinstance(row, dict) or row.get("__typename") not in (None, "Issue"):
                continue
            try:
                number = int(row["number"])
            except (KeyError, TypeError, ValueError) as exc:
                raise RuntimeError(f"GitHub returned an issue without a valid number on page {page}") from exc
            labels_connection = row.get("labels") or {}
            if not isinstance(labels_connection, dict):
                raise RuntimeError(f"GitHub returned malformed labels for issue #{number}")
            label_page_info = labels_connection.get("pageInfo")
            if not isinstance(label_page_info, dict) or label_page_info.get("hasNextPage") is not False:
                raise RuntimeError(f"GitHub returned incomplete label pagination for issue #{number}")
            label_nodes = labels_connection.get("nodes", [])
            if not isinstance(label_nodes, list):
                raise RuntimeError(f"GitHub returned malformed labels for issue #{number}")
            labels = sorted({
                clean_text(lb.get("name")) for lb in label_nodes
                if isinstance(lb, dict) and clean_text(lb.get("name"))
            })
            state = str(row.get("state", "")).lower()
            if state not in {"open", "closed"}:
                raise RuntimeError(f"GitHub returned an unsupported issue state for #{number}")
            collected[number] = {
                "number": number,
                "title": clean_text(row.get("title", "")),
                "state": state,
                "html_url": str(row.get("url", "")),
                "created_at": str(row.get("createdAt", "")),
                "updated_at": str(row.get("updatedAt", "")),
                "labels": labels,
            }
        has_next = page_info.get("hasNextPage")
        next_cursor = page_info.get("endCursor")
        if has_next is False:
            return sorted(collected.values(), key=lambda x: (x["state"] != "open", -x["number"]))
        if has_next is not True or not isinstance(next_cursor, str) or not next_cursor:
            raise RuntimeError(f"GitHub returned incomplete cursor metadata on page {page}; refusing partial output")
        if next_cursor in seen_cursors or next_cursor == cursor:
            raise RuntimeError(f"GitHub repeated an issue cursor on page {page}; refusing partial output")
        seen_cursors.add(next_cursor)
        cursor = next_cursor
    raise RuntimeError(f"Issue catalog exceeded safety limit of {max_pages} cursor pages; refusing partial output")

def gh_repositories_api(org: str, page: int, per_page: int) -> Any:
    """Fetch one REST page of repositories visible to the workflow token."""
    endpoint = f"orgs/{org}/repos?type=all&per_page={per_page}&page={page}"
    result = subprocess.run(["gh", "api", endpoint], capture_output=True, text=True, check=False)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "GitHub organization repository discovery failed")
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("GitHub returned invalid JSON for organization repositories") from exc
    if not isinstance(payload, list):
        raise RuntimeError("GitHub returned a malformed organization repository page")
    return payload


def collect_organization_issues(
    org: str,
    repositories_api: Callable[[str, int, int], Any] = gh_repositories_api,
    issues_api: Callable[[str, str, str | None, int], Any] = gh_api,
    per_page: int = PER_PAGE,
    max_pages: int = MAX_PAGES,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Discover the live organization inventory and scan each visible repository."""
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", org or ""):
        raise ValueError("GITHUB_ORGANIZATION must be a valid organization login")
    if per_page < 1 or per_page > 100 or max_pages < 1:
        raise ValueError("per_page must be 1..100 and max_pages must be positive")
    repositories: list[dict[str, Any]] = []
    seen_repositories: set[str] = set()
    for page in range(1, max_pages + 1):
        page_rows = repositories_api(org, page, per_page)
        if not isinstance(page_rows, list):
            raise RuntimeError(f"GitHub returned malformed repository inventory page {page}")
        for item in page_rows:
            if not isinstance(item, dict):
                raise RuntimeError(f"GitHub returned malformed repository metadata on page {page}")
            full_name = clean_text(item.get("full_name"))
            if not full_name or full_name.split("/", 1)[0].casefold() != org.casefold():
                raise RuntimeError(f"GitHub returned a repository outside {org} or without full_name")
            if full_name.casefold() in seen_repositories:
                raise RuntimeError(f"GitHub repeated repository {full_name}; refusing ambiguous inventory")
            seen_repositories.add(full_name.casefold())
            private = item.get("private")
            if not isinstance(private, bool):
                raise RuntimeError(f"GitHub repository metadata omitted visibility for {full_name}; refusing public catalog generation")
            repositories.append({
                "full_name": full_name,
                "archived": bool(item.get("archived", False)),
                "private": private,
            })
        if len(page_rows) < per_page:
            break
    else:
        raise RuntimeError(f"Organization repository inventory exceeded {max_pages} pages; refusing partial scan")

    rows: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    repository_results: list[dict[str, Any]] = []
    public_repositories = [repository for repository in repositories if not repository["private"]]
    private_repositories_excluded = sum(1 for repository in repositories if repository["private"])
    # This artifact is public. Never query or serialize issue metadata from private repositories.
    for repository in public_repositories:
        full_name = repository["full_name"]
        try:
            found = collect_issues(full_name, api_call=issues_api, per_page=per_page, max_pages=max_pages)
            for issue in found:
                rows.append({**issue, "repository_full_name": full_name})
            repository_results.append({
                "repository_full_name": full_name,
                "archived": repository["archived"],
                "visibility": "public",
                "status": "complete",
                "issue_count": len(found),
                "open_count": sum(x["state"] == "open" for x in found),
                "closed_count": sum(x["state"] == "closed" for x in found),
            })
        except Exception as exc:
            message = clean_text(exc)[:500]
            failures.append({"repository_full_name": full_name, "error": message})
            repository_results.append({
                "repository_full_name": full_name,
                "archived": repository["archived"],
                "visibility": "public",
                "status": "incomplete",
                "error": message,
            })
    coverage = {
        "organization": org,
        "inventory_source": "GitHub organization repositories REST API; public repositories only are scanned for this public catalog",
        "repositories_discovered": len(repositories),
        "public_repositories_discovered": len(public_repositories),
        "private_repositories_excluded": private_repositories_excluded,
        "repositories_scanned": len(public_repositories) - len(failures),
        "repositories_failed": len(failures),
        "complete": bool(repositories) and not failures,
        "repositories": repository_results,
        "failures": failures,
    }
    return rows, coverage


def classify_issue(issue: dict[str, Any]) -> str:
    text = (" ".join(issue.get("labels", [])) + " " + issue.get("title", "")).lower()
    for category, terms in CATEGORY_RULES:
        if any(term in text for term in terms):
            return category
    if any(term in text for term in ("feature", "enhancement", "build", "create", "add ")):
        return "feature_requests"
    return "other"

def priority(issue: dict[str, Any], category: str) -> str:
    labels = [x.lower() for x in issue.get("labels", [])]
    if any(x in {"priority:critical", "severity:critical", "priority:p0"} for x in labels):
        return "P0"
    if "severity:high" in labels or "priority:high" in labels or category == "security" or "status:blocked" in labels:
        return "P1"
    if category in {"ci_workflow", "production_readiness", "tests_and_quality"}:
        return "P2"
    return "P3"

def lifecycle(issue: dict[str, Any]) -> str:
    for label in issue.get("labels", []):
        if label.lower().startswith("status:"):
            return label.split(":", 1)[1]
    return "untriaged"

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

def build_catalog(rows: list[dict[str, Any]], generated_at: str | None = None, coverage: dict[str, Any] | None = None) -> dict[str, Any]:
    generated_at = generated_at or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    issues, groups, counts = [], defaultdict(list), Counter()
    for row in rows:
        category, key = classify_issue(row), related_key(row.get("title", ""))
        repository = clean_text(row.get("repository_full_name") or os.environ.get("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots"))
        item = {**row, "repository_full_name": repository, "category": category,
                "priority": priority(row, category), "lifecycle": lifecycle(row),
                "related_group_key": key}
        issues.append(item); groups[key].append((repository, int(row["number"]))); counts[category] += 1
    for item in issues:
        related = sorted(groups[item["related_group_key"]])
        item["related_issue_numbers"] = [number for _, number in related]
        item["related_issue_urls"] = [f"https://github.com/{repository}/issues/{number}" for repository, number in related]
        item["related_issue_count"] = len(related)
    return {
        "schema": "dreamco.github_issue_catalog.v1", "generated_at": generated_at,
        "repository": os.environ.get("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots"),
        "organization": (coverage or {}).get("organization"),
        "coverage": coverage or {"complete": False, "reason": "organization-wide coverage was not supplied"},
        "scope": "issues in public repositories discovered in the organization; private repositories are excluded from this public catalog; pull requests excluded",
        "privacy": "Private repositories are excluded before issue queries; issue bodies, comments, assignees, and profile data are omitted.",
        "counts": {"total": len(issues), "open": sum(x["state"] == "open" for x in issues),
                   "closed": sum(x["state"] == "closed" for x in issues),
                   "categories": dict(sorted(counts.items()))},
        "issues": sorted(issues, key=lambda x: (x["state"] != "open", x["category"], -x["number"])),
    }

def render_markdown(catalog: dict[str, Any]) -> str:
    counts = catalog["counts"]
    lines = [
        "# DreamCo GitHub issue catalog", "",
        f"**Generated:** {catalog['generated_at']}  ",
        f"**Organization:** [{catalog.get('organization') or catalog['repository'].split('/', 1)[0]}](https://github.com/{catalog.get('organization') or catalog['repository'].split('/', 1)[0]})  ",
        f"**Coverage:** {counts['total']} issues — {counts['open']} open, {counts['closed']} closed. Pull requests are excluded.  ",
        f"**Repository scan:** {catalog['coverage'].get('repositories_scanned', 0)}/{catalog['coverage'].get('public_repositories_discovered', catalog['coverage'].get('repositories_discovered', 0))} public repositories; {catalog['coverage'].get('private_repositories_excluded', 0)} private repositories excluded; complete = {str(catalog['coverage'].get('complete', False)).lower()}.",
        "",
        "This index is generated from every page of the GitHub Issues API and links to canonical public issue records. Search-engine crawling and indexing are not guaranteed.",
        "",
        "Related-title groups are triage hints only, not proof of a shared root cause or duplicate defect. This catalog never closes, relabels, edits, or comments on issues.",
        "",
        "Private repositories are excluded from this public catalog. Issue bodies, comments, assignees, and profile data are omitted.",
        "", "## Category totals", "", "| Category | Total | Open | Closed |", "|---|---:|---:|---:|",
    ]
    categories = sorted({x["category"] for x in catalog["issues"]})
    for category in categories:
        subset = [x for x in catalog["issues"] if x["category"] == category]
        opened = sum(x["state"] == "open" for x in subset)
        lines.append(f"| {category.replace('_', ' ').title()} | {len(subset)} | {opened} | {len(subset)-opened} |")
    for category in categories:
        lines += ["", f"## {category.replace('_', ' ').title()}", ""]
        for item in (x for x in catalog["issues"] if x["category"] == category):
            title = item["title"].replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
            url = item["html_url"] or f"https://github.com/{item['repository_full_name']}/issues/{item['number']}"
            related = f"; {item['related_issue_count']} related-title records" if item["related_issue_count"] > 1 else ""
            lines.append(f"- [{item['repository_full_name']} #{item['number']} — {title}]({url}) ({item['state']}; {item['priority']}; {item['lifecycle']}{related})")
    lines += ["", "---", "", "Generated by tools/build_issue_catalog.py; see .github/workflows/issue-catalog.yml.", ""]
    return "\n".join(lines)

def main() -> int:
    repo = os.environ.get("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots")
    org = os.environ.get("GITHUB_ORGANIZATION", repo.split("/", 1)[0])
    rows, coverage = collect_organization_issues(org)
    catalog = build_catalog(rows, coverage=coverage)
    json_path = Path(os.environ.get("ISSUE_CATALOG_JSON", "reports/issue-catalog.json"))
    markdown_path = Path(os.environ.get("ISSUE_CATALOG_MARKDOWN", "docs/ISSUE_CATALOG.md"))
    json_path.parent.mkdir(parents=True, exist_ok=True); markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    markdown_path.write_text(render_markdown(catalog), encoding="utf-8")
    print(json.dumps({"counts": catalog["counts"], "coverage": {
        "repositories_discovered": coverage["repositories_discovered"],
        "repositories_scanned": coverage["repositories_scanned"],
        "repositories_failed": coverage["repositories_failed"],
        "complete": coverage["complete"],
    }}, sort_keys=True))
    if not coverage["complete"]:
        print("organization issue catalog is incomplete; refusing to publish partial coverage as complete", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"issue catalog failed: {clean_text(exc)}", file=sys.stderr)
        raise SystemExit(1)
