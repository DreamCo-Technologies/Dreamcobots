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

def gh_api(path: str) -> Any:
    result = subprocess.run(["gh", "api", path], capture_output=True, text=True, check=False)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f"gh api failed for {path}")
    return json.loads(result.stdout) if result.stdout.strip() else []

def collect_issues(repo: str, api_call: Callable[[str], Any] = gh_api,
                   per_page: int = PER_PAGE, max_pages: int = MAX_PAGES) -> list[dict[str, Any]]:
    """Read every page; fail rather than silently publishing a truncated scan."""
    if not repo or "/" not in repo:
        raise ValueError("GITHUB_REPOSITORY must be owner/name")
    collected: dict[int, dict[str, Any]] = {}
    for page in range(1, max_pages + 1):
        path = (f"repos/{repo}/issues?state=all&per_page={per_page}"
                f"&page={page}&sort=updated&direction=desc")
        rows = api_call(path)
        if not isinstance(rows, list):
            raise RuntimeError(f"GitHub returned a non-list issue page: {page}")
        if not rows:
            return sorted(collected.values(), key=lambda x: (x["state"] != "open", -x["number"]))
        for row in rows:
            if "pull_request" in row:
                continue
            number = int(row["number"])
            labels = sorted({str(lb.get("name", "")).strip() for lb in (row.get("labels") or [])
                             if isinstance(lb, dict) and lb.get("name")})
            collected[number] = {
                "number": number, "title": clean_text(row.get("title", "")),
                "state": str(row.get("state", "open")), "html_url": str(row.get("html_url", "")),
                "created_at": str(row.get("created_at", "")), "updated_at": str(row.get("updated_at", "")),
                "labels": labels,
            }
        if len(rows) < per_page:
            return sorted(collected.values(), key=lambda x: (x["state"] != "open", -x["number"]))
    raise RuntimeError(f"Issue catalog exceeded safety limit of {max_pages} pages; refusing partial output")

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
        return "critical"
    if "severity:high" in labels or "priority:high" in labels or category == "security" or "status:blocked" in labels:
        return "high"
    if category in {"ci_workflow", "production_readiness", "tests_and_quality"}:
        return "medium"
    return "normal"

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

def build_catalog(rows: list[dict[str, Any]], generated_at: str | None = None) -> dict[str, Any]:
    generated_at = generated_at or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    issues, groups, counts = [], defaultdict(list), Counter()
    for row in rows:
        category, key = classify_issue(row), related_key(row.get("title", ""))
        item = {**row, "category": category, "priority": priority(row, category),
                "lifecycle": lifecycle(row), "related_group_key": key}
        issues.append(item); groups[key].append(int(row["number"])); counts[category] += 1
    for item in issues:
        item["related_issue_numbers"] = sorted(groups[item["related_group_key"]])
        item["related_issue_count"] = len(item["related_issue_numbers"])
    return {
        "schema": "dreamco.github_issue_catalog.v1", "generated_at": generated_at,
        "repository": os.environ.get("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots"),
        "scope": "all GitHub issues across every API page; pull requests excluded",
        "privacy": "Issue bodies, comments, assignees, and profile data are intentionally omitted.",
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
        f"**Repository:** [{catalog['repository']}](https://github.com/{catalog['repository']})  ",
        f"**Coverage:** {counts['total']} issues — {counts['open']} open, {counts['closed']} closed. Pull requests are excluded.",
        "",
        "This index is generated from every page of the GitHub Issues API and links to canonical public issue records. Search-engine crawling and indexing are not guaranteed.",
        "",
        "Related-title groups are triage hints only, not proof of a shared root cause or duplicate defect. This catalog never closes, relabels, edits, or comments on issues.",
        "",
        "Issue bodies, comments, assignees, and profile data are intentionally omitted.",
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
            url = item["html_url"] or f"https://github.com/{catalog['repository']}/issues/{item['number']}"
            related = f"; {item['related_issue_count']} related-title records" if item["related_issue_count"] > 1 else ""
            lines.append(f"- [#{item['number']} — {title}]({url}) ({item['state']}; {item['priority']}; {item['lifecycle']}{related})")
    lines += ["", "---", "", "Generated by tools/build_issue_catalog.py; see .github/workflows/issue-catalog.yml.", ""]
    return "\n".join(lines)

def main() -> int:
    repo = os.environ.get("GITHUB_REPOSITORY", "DreamCo-Technologies/Dreamcobots")
    catalog = build_catalog(collect_issues(repo))
    json_path = Path(os.environ.get("ISSUE_CATALOG_JSON", "reports/issue-catalog.json"))
    markdown_path = Path(os.environ.get("ISSUE_CATALOG_MARKDOWN", "docs/ISSUE_CATALOG.md"))
    json_path.parent.mkdir(parents=True, exist_ok=True); markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    markdown_path.write_text(render_markdown(catalog), encoding="utf-8")
    print(json.dumps(catalog["counts"], sort_keys=True))
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"issue catalog failed: {clean_text(exc)}", file=sys.stderr)
        raise SystemExit(1)
