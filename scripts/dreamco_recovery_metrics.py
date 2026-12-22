#!/usr/bin/env python3
"""Read-only GitHub recovery inventory for Buddy and the DreamCo Command Center."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

REPOSITORIES = (
    "DreamCo-Technologies/Dreamcobots",
    "ireanjordan24/Dreamcobots-frontier-trust",
    "DreamCo-Technologies/dreamco-swift-platform",
)
API = "https://api.github.com"


class GitHub:
    """Small authenticated GitHub REST client."""

    def __init__(self, token: str) -> None:
        self.token = token

    def get(self, path: str) -> dict:
        request = urllib.request.Request(
            API + path,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "DreamCo-Buddy-Recovery-Audit",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:500]
            raise RuntimeError(
                f"GitHub API {exc.code} for {path}: {detail}"
            ) from exc

    def pages(self, path: str, per_page: int = 100):
        page = 1
        while True:
            separator = "&" if "?" in path else "?"
            values = self.get(
                f"{path}{separator}per_page={per_page}&page={page}"
            )
            if not isinstance(values, list):
                raise RuntimeError(f"Expected list from {path}")
            yield from values
            if len(values) < per_page:
                break
            page += 1


def check_state(api: GitHub, repo: str, sha: str) -> tuple[str, dict]:
    """Return fail-closed exact-SHA check state, including legacy statuses."""
    runs = []
    page = 1
    while True:
        payload = api.get(
            f"/repos/{repo}/commits/{sha}/check-runs?per_page=100&page={page}"
        )
        page_runs = payload.get("check_runs", [])
        runs.extend(page_runs)
        if len(page_runs) < 100:
            break
        page += 1

    status_payload = api.get(f"/repos/{repo}/commits/{sha}/status")
    statuses = status_payload.get("statuses", [])
    combined_state = status_payload.get("state", "unknown")
    counts = Counter(
        run.get("status", "unknown")
        if run.get("status") != "completed"
        else run.get("conclusion") or "unknown"
        for run in runs
    )
    counts.update(
        f"commit_status:{item.get('state', 'unknown')}" for item in statuses
    )

    if not runs and not statuses:
        return "no_check_runs", dict(counts)
    if any(run.get("status") != "completed" for run in runs):
        return "checks_pending", dict(counts)
    if (statuses and combined_state == "pending") or any(
        item.get("state") == "pending" for item in statuses
    ):
        return "checks_pending", dict(counts)

    # Only an explicit success is green. Neutral, skipped, cancelled, timed out,
    # action_required, stale, and unknown conclusions remain non-passing.
    if any(run.get("conclusion") != "success" for run in runs):
        return "checks_failing", dict(counts)
    if statuses and any(item.get("state") != "success" for item in statuses):
        return "checks_failing", dict(counts)
    if statuses and combined_state != "success":
        return "checks_failing", dict(counts)
    return "checks_completed_successfully_review_required", dict(counts)


def collect(api: GitHub) -> dict:
    repositories = []
    portfolio = Counter()
    errors = []

    for name in REPOSITORIES:
        try:
            metadata = api.get(f"/repos/{name}")
            pulls = list(api.pages(f"/repos/{name}/pulls?state=open"))
            branches = list(api.pages(f"/repos/{name}/branches"))

            runs = []
            page = 1
            while True:
                run_payload = api.get(
                    f"/repos/{name}/actions/runs?per_page=100&page={page}"
                )
                page_runs = run_payload.get("workflow_runs", [])
                runs.extend(page_runs)
                if len(page_runs) < 100:
                    break
                page += 1

            pr_rows = []
            for pr in pulls:
                sha = pr["head"]["sha"]
                try:
                    readiness, counts = check_state(api, name, sha)
                except RuntimeError as exc:
                    readiness, counts = "checks_unavailable", {}
                    errors.append(
                        {
                            "repository": name,
                            "pr": pr["number"],
                            "error": str(exc),
                        }
                    )

                pr_rows.append(
                    {
                        "number": pr["number"],
                        "title": pr["title"],
                        "html_url": pr["html_url"],
                        "draft": pr["draft"],
                        "head_branch": pr["head"]["ref"],
                        "base_branch": pr["base"]["ref"],
                        "head_sha": sha,
                        "updated_at": pr["updated_at"],
                        "readiness": readiness,
                        "check_counts": counts,
                    }
                )
                portfolio[readiness] += 1

            workflow_counts = Counter(
                run.get("conclusion") or run.get("status") or "unknown"
                for run in runs
            )
            repositories.append(
                {
                    "name": name,
                    "default_branch": metadata["default_branch"],
                    "open_pr_count": len(pulls),
                    "branch_count": len(branches),
                    "workflow_run_count": len(runs),
                    "workflow_counts": dict(workflow_counts),
                    "pull_requests": pr_rows,
                }
            )
            portfolio["repositories"] += 1
            portfolio["open_pull_requests"] += len(pulls)
            portfolio["branches"] += len(branches)
            portfolio["workflow_runs"] += len(runs)
        except RuntimeError as exc:
            errors.append({"repository": name, "error": str(exc)})
            repositories.append(
                {"name": name, "error": str(exc), "pull_requests": []}
            )

    return {
        "schema": "dreamco.buddy.repository_recovery.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "GitHub REST API",
        "mode": "read_only_inventory",
        "repositories": repositories,
        "summary": {
            "repository_count": portfolio["repositories"],
            "open_pull_requests": portfolio["open_pull_requests"],
            "branches": portfolio["branches"],
            "workflow_runs": portfolio["workflow_runs"],
            "checks_failing": portfolio["checks_failing"],
            "checks_pending": portfolio["checks_pending"],
            "checks_unavailable": portfolio["checks_unavailable"],
            "no_check_runs": portfolio["no_check_runs"],
            "checks_completed_successfully_review_required": portfolio[
                "checks_completed_successfully_review_required"
            ],
            "coverage_errors": len(errors),
            "merge_ready": 0,
            "merge_ready_note": (
                "Read-only inventory; merge eligibility requires separate "
                "policy, review, protection, conflict, and exact-head validation."
            ),
        },
        "coverage_errors": errors,
        "safety": {
            "mutations_performed": False,
            "automatic_merge": False,
            "branch_deletion": False,
            "secrets_in_output": False,
            "unknown_is_pass": False,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        default="website/data/recovery/repository-recovery-status.json",
    )
    args = parser.parse_args()
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("GITHUB_TOKEN is required; no data was written.", file=sys.stderr)
        return 2

    try:
        report = collect(GitHub(token))
    except (RuntimeError, OSError, ValueError) as exc:
        print(f"Recovery inventory failed: {exc}", file=sys.stderr)
        return 1

    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\\n",
        encoding="utf-8",
    )
    print(json.dumps(report["summary"], sort_keys=True))
    return 0 if report["summary"]["coverage_errors"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
