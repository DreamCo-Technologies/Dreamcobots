#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
API_ROOT = "https://api.github.com"
DEFAULT_REPOSITORY = "DreamCo-Technologies/Dreamcobots"
OUT = ROOT / "config/generated/daily-engineering-scan-latest.json"
REPORT = ROOT / "reports/DAILY_ENGINEERING_SCAN.md"
PAGE_SIZE = 100
MAX_PAGES = 10


class ScanError(RuntimeError):
    pass


class GitHubReader:
    def __init__(self, repository: str, token: str | None):
        self.repository = repository
        self.token = token
        self.sources: list[dict] = []
        self.errors: list[dict] = []

    def get(self, path: str) -> tuple[object, dict]:
        url = f"{API_ROOT}{path}" if path.startswith("/") else f"{API_ROOT}/{path}"
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "DreamCo-Daily-Engineering-Scan",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        request = Request(url, headers=headers, method="GET")
        try:
            with urlopen(request, timeout=30) as response:
                body = response.read()
                return json.loads(body.decode("utf-8")), dict(response.headers.items())
        except HTTPError as exc:
            message = f"GitHub API returned HTTP {exc.code}"
            if exc.code == 403:
                message += " (permission or rate limit)"
            raise ScanError(message) from None
        except (URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ScanError(f"GitHub API request failed: {type(exc).__name__}") from None

    def collection(self, path: str, key: str | None = None) -> list[dict]:
        records: list[dict] = []
        pages = 0
        for page in range(1, MAX_PAGES + 1):
            separator = "&" if "?" in path else "?"
            payload, _headers = self.get(f"{path}{separator}{urlencode({'per_page': PAGE_SIZE, 'page': page})}")
            if key:
                if not isinstance(payload, dict):
                    raise ScanError(f"unexpected response shape for {path}")
                items = payload.get(key, [])
            else:
                items = payload
            if not isinstance(items, list):
                raise ScanError(f"expected array from {path}")
            records.extend(item for item in items if isinstance(item, dict))
            pages += 1
            if len(items) < PAGE_SIZE:
                break
        self.sources.append({
            "url": f"{API_ROOT}{path}",
            "records": len(records),
            "pages": pages,
            "status": "complete" if pages < MAX_PAGES else "page_limit_reached",
        })
        return records

    def record_error(self, source: str, exc: Exception) -> None:
        self.errors.append({"source": source, "error": str(exc)})


def check_runs(reader: GitHubReader, sha: str) -> list[dict]:
    if not sha:
        return []
    path = f"/repos/{reader.repository}/commits/{quote(sha, safe='')}/check-runs"
    payload, _headers = reader.get(f"{path}?per_page=100")
    if not isinstance(payload, dict) or not isinstance(payload.get("check_runs"), list):
        raise ScanError("unexpected check-runs response")
    check_items = [item for item in payload["check_runs"] if isinstance(item, dict)]
    total_count = payload.get("total_count", len(check_items))
    status = "complete" if total_count <= len(check_items) else "truncated"
    reader.sources.append({"url": f"{API_ROOT}{path}", "records": len(check_items), "pages": 1, "status": status})
    if status != "complete":
        reader.errors.append({"source": f"check_runs:{sha}", "error": f"Only {len(check_items)} of {total_count} check-runs were returned."})
    return check_items


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def age_days(value: str | None) -> int | None:
    if not value:
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return max(0, (utc_now() - stamp).days)
    except ValueError:
        return None


def finding(finding_id: str, severity: str, category: str, summary: str, source_url: str, details: dict | None = None) -> dict:
    return {
        "id": finding_id,
        "severity": severity,
        "category": category,
        "summary": summary,
        "source_url": source_url,
        "details": details or {},
        "status": "observed_root_cause_not_yet_diagnosed",
    }


def run_scan() -> dict:
    repository = os.environ.get("GITHUB_REPOSITORY", DEFAULT_REPOSITORY)
    commit_sha = os.environ.get("GITHUB_SHA")
    workflow_run_id = os.environ.get("GITHUB_RUN_ID")
    branch = "main"
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    reader = GitHubReader(repository, token)
    findings: list[dict] = []
    source_status: dict[str, str] = {}
    data: dict[str, list[dict]] = {}

    endpoints = {
        "repository": (f"/repos/{repository}", None),
        "branches": (f"/repos/{repository}/branches", None),
        "pull_requests": (f"/repos/{repository}/pulls?state=open", None),
        "issues": (f"/repos/{repository}/issues?state=open", None),
        "workflow_runs": (f"/repos/{repository}/actions/runs?branch={branch}", "workflow_runs"),
    }

    for name, (path, key) in endpoints.items():
        try:
            if name == "repository":
                payload, _headers = reader.get(path)
                data[name] = [payload] if isinstance(payload, dict) else []
                reader.sources.append({"url": f"{API_ROOT}{path}", "records": len(data[name]), "pages": 1, "status": "complete"})
            else:
                data[name] = reader.collection(path, key)
                latest_source = reader.sources[-1]
                source_status[name] = "complete" if latest_source.get("status") == "complete" else "partial"
                continue
            source_status[name] = "complete"
        except ScanError as exc:
            data[name] = []
            source_status[name] = "unavailable"
            reader.record_error(name, exc)

    repo_record = data["repository"][0] if data["repository"] else {}
    default_branch = repo_record.get("default_branch", branch)
    if not commit_sha:
        try:
            latest, _headers = reader.get(f"/repos/{repository}/commits/{quote(default_branch, safe='')}")
            commit_sha = latest.get("sha") if isinstance(latest, dict) else None
        except ScanError as exc:
            reader.record_error("default_branch_commit", exc)

    prs = data["pull_requests"]
    issues = [item for item in data["issues"] if "pull_request" not in item]
    workflows = data["workflow_runs"]
    branches = data["branches"]

    for pr in prs:
        number = pr.get("number")
        url = pr.get("html_url") or f"https://github.com/{repository}/pull/{number}"
        pr_id = f"github.pr.{number}"
        state = pr.get("mergeable_state")
        if state == "dirty":
            findings.append(finding(f"{pr_id}.merge_conflict", "high", "pull_request", f"PR #{number} has merge conflicts.", url, {"head_sha": (pr.get("head") or {}).get("sha"), "base": (pr.get("base") or {}).get("ref")}))
        updated_age = age_days(pr.get("updated_at"))
        if updated_age is not None and updated_age >= 14:
            findings.append(finding(f"{pr_id}.stale", "medium", "pull_request", f"PR #{number} has not been updated for {updated_age} days.", url, {"updated_at": pr.get("updated_at"), "draft": pr.get("draft", False)}))

    for run in workflows:
        if run.get("head_branch") == default_branch and run.get("status") == "completed" and run.get("conclusion") == "failure":
            run_id = run.get("id")
            findings.append(finding(
                f"github.workflow_run.{run_id}.failure",
                "high",
                "github_actions",
                f"Workflow run {run.get('name') or run.get('workflow_id')} failed on {default_branch}.",
                run.get("html_url") or f"https://github.com/{repository}/actions",
                {"head_sha": run.get("head_sha"), "created_at": run.get("created_at"), "workflow_id": run.get("workflow_id")},
            ))

    pr_check_results = []
    check_scan_limit = min(len(prs), 100)
    for pr in prs[:check_scan_limit]:
        head = pr.get("head") or {}
        sha = head.get("sha")
        number = pr.get("number")
        if not sha:
            continue
        try:
            checks = check_runs(reader, sha)
            failures = [
                {
                    "name": item.get("name"),
                    "conclusion": item.get("conclusion"),
                    "details_url": item.get("details_url"),
                }
                for item in checks
                if item.get("status") == "completed" and item.get("conclusion") not in (None, "success", "neutral", "skipped")
            ]
            pr_check_results.append({"pr_number": number, "head_sha": sha, "check_count": len(checks), "failing_checks": failures})
            if not checks:
                findings.append(finding(
                    f"github.pr.{number}.checks_missing",
                    "medium",
                    "pull_request_checks",
                    f"No check-run records were returned for PR #{number}'s head SHA.",
                    pr.get("html_url") or f"https://github.com/{repository}/pull/{number}",
                    {"head_sha": sha, "check_count": 0},
                ))
            if failures:
                url = (pr.get("html_url") or f"https://github.com/{repository}/pull/{number}")
                findings.append(finding(
                    f"github.pr.{number}.failing_checks",
                    "high",
                    "pull_request_checks",
                    f"PR #{number} has {len(failures)} failing completed check(s).",
                    url,
                    {"head_sha": sha, "checks": failures},
                ))
        except ScanError as exc:
            if "HTTP 404" in str(exc):
                pr_check_results.append({"pr_number": number, "head_sha": sha, "status": "not_found"})
                findings.append(finding(
                    f"github.pr.{number}.checks_unavailable",
                    "medium",
                    "pull_request_checks",
                    f"GitHub returned no check-run resource for PR #{number}'s head SHA; verify required checks on the PR.",
                    pr.get("html_url") or f"https://github.com/{repository}/pull/{number}",
                    {"head_sha": sha, "check_status": "not_found"},
                ))
            else:
                reader.record_error(f"pr_{number}_checks", exc)
                pr_check_results.append({"pr_number": number, "head_sha": sha, "status": "unavailable", "error": str(exc)})

    if len(prs) > check_scan_limit:
        reader.errors.append({"source": "pull_request_check_coverage", "error": f"Only {check_scan_limit} of {len(prs)} open PR heads were inspected."})

    main_checks = []
    if commit_sha:
        try:
            checks = check_runs(reader, commit_sha)
            main_checks = [
                {"name": item.get("name"), "status": item.get("status"), "conclusion": item.get("conclusion"), "details_url": item.get("details_url")}
                for item in checks
            ]
            failed_main_checks = [item for item in main_checks if item.get("status") == "completed" and item.get("conclusion") not in (None, "success", "neutral", "skipped")]
            for item in failed_main_checks:
                findings.append(finding(
                    f"github.main.check.{item.get('name')}",
                    "high",
                    "main_checks",
                    f"Main commit has a failing check: {item.get('name')}.",
                    item.get("details_url") or f"https://github.com/{repository}/commit/{commit_sha}/checks",
                    {"commit_sha": commit_sha, "conclusion": item.get("conclusion")},
                ))
        except ScanError as exc:
            reader.record_error("main_check_runs", exc)

    status = "complete" if not reader.errors and all(value == "complete" for value in source_status.values()) else "partial"
    result = {
        "schema": "dreamco.daily_engineering_scan_result.v1",
        "scan_id": f"{workflow_run_id or 'local'}:{commit_sha or 'unknown'}",
        "generated_at": utc_now().isoformat(),
        "repository": repository,
        "default_branch": default_branch,
        "commit_sha": commit_sha,
        "workflow_run_id": workflow_run_id,
        "workflow_run_url": (
            f"https://github.com/{repository}/actions/runs/{workflow_run_id}"
            if workflow_run_id else None
        ),
        "mode": os.environ.get("RUN_EVERYTHING_MODE", "daily"),
        "source_status": source_status,
        "source_provenance": reader.sources,
        "counts": {
            "branches": len(branches),
            "open_pull_requests": len(prs),
            "open_issues": len(issues),
            "recent_main_workflow_runs": len(workflows),
            "failed_main_workflow_runs": sum(1 for run in workflows if run.get("head_branch") == default_branch and run.get("status") == "completed" and run.get("conclusion") == "failure"),
            "pull_requests_with_failing_checks": sum(1 for item in pr_check_results if item.get("failing_checks")),
            "pull_request_heads_checked": len(pr_check_results),
            "main_check_runs": len(main_checks),
            "findings": len(findings),
        },
        "pull_request_checks": pr_check_results,
        "main_checks": main_checks,
        "findings": findings,
        "errors": reader.errors,
        "external_sources_not_scanned_here": [
            {"source": "Gmail", "reason": "Requires a separately authorized Gmail connector; this GitHub Actions job does not receive Gmail credentials."},
            {"source": "Unblocked MCP", "reason": "Requires an authenticated Unblocked account and MCP connection."},
        ],
        "truth_boundary": "This is a read-only metadata scan. It identifies affected PRs and failed checks but does not diagnose complete root causes, change code, merge branches, read Gmail, or establish production readiness.",
    }
    return result


def write_outputs(result: dict) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    counts = result["counts"]
    lines = [
        "# Daily Engineering Scan",
        "",
        f"- Generated: {result['generated_at']}",
        f"- Repository: {result['repository']}",
        f"- Branch: {result['default_branch']}",
        f"- Exact commit: {result.get('commit_sha') or 'unavailable'}",
        f"- Workflow run: {result.get('workflow_run_url') or 'local run'}",
        f"- Result: {result['source_status']}",
        "",
        "## Inventory",
        "",
        f"- Branches: {counts['branches']}",
        f"- Open pull requests: {counts['open_pull_requests']}",
        f"- Open issues: {counts['open_issues']}",
        f"- Recent main workflow runs: {counts['recent_main_workflow_runs']}",
        f"- Failed main workflow runs: {counts['failed_main_workflow_runs']}",
        f"- PRs with failing checks: {counts['pull_requests_with_failing_checks']}",
        f"- PR heads checked: {counts['pull_request_heads_checked']}",
        f"- Main check-runs: {counts['main_check_runs']}",
        f"- Findings: {counts['findings']}",
        "",
        "## Findings",
        "",
    ]
    if result["findings"]:
        for item in result["findings"]:
            lines.append(f"- [{item['severity']}] {item['id']}: {item['summary']} — {item['source_url']}")
    else:
        lines.append("No findings were returned by the sources successfully scanned. This is not a production-readiness claim.")
    lines.extend(["", "## Source coverage", ""])
    for source, state in result["source_status"].items():
        lines.append(f"- {source}: {state}")
    if result["errors"]:
        lines.extend(["", "## Scan errors", ""])
        lines.extend(f"- {item['source']}: {item['error']}" for item in result["errors"])
    lines.extend(["", "## External sources", ""])
    lines.extend(f"- {item['source']}: {item['reason']}" for item in result["external_sources_not_scanned_here"])
    lines.extend(["", "## Evidence boundary", "", result["truth_boundary"], ""])
    REPORT.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    try:
        result = run_scan()
        write_outputs(result)
    except Exception as exc:
        print(f"daily engineering scan failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({
        "status": "success" if result["source_status"] and all(v == "complete" for v in result["source_status"].values()) and not result["errors"] else "partial",
        "counts": result["counts"],
        "output": str(OUT.relative_to(ROOT)),
    }, indent=2))
    return 0 if result["source_status"] and all(v == "complete" for v in result["source_status"].values()) and not result["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
