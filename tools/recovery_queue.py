"""Build a deterministic repair queue from the read-only GitHub inventory."""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
from typing import Any


def _task_id(kind: str, identity: str) -> str:
    digest = hashlib.sha256(f"{kind}:{identity}".encode()).hexdigest()[:16]
    return f"{kind.upper()}-{digest}"


def build_queue(snapshot: dict[str, Any]) -> dict[str, Any]:
    tasks: list[dict[str, Any]] = []
    runs = snapshot.get("workflow_runs", [])
    failure_conclusions = {"failure", "startup_failure", "timed_out", "action_required"}
    failure_occurrences = [
        run for run in runs if run.get("conclusion") in failure_conclusions
    ]
    cancelled_occurrences = [
        run for run in runs if run.get("conclusion") == "cancelled"
    ]
    canonical_incidents = [
        issue
        for issue in snapshot.get("open_issues", [])
        if str(issue.get("title") or "").startswith("[CI-ROOT-CAUSE]")
        or any(
            "ci-root-cause" in str(label).lower() for label in issue.get("labels", [])
        )
    ]

    # Workflow/job/step fingerprinting and canonical incident creation belong
    # to dreamco-ci-incident-triage.yml and buddy_failure_learning.py. This
    # queue links those existing issues; it never creates a second task per run.

    for issue in snapshot.get("open_issues", []):
        number = str(issue.get("number", "unknown"))
        tasks.append(
            {
                "id": _task_id("issue", number),
                "kind": "existing_issue",
                "priority": (
                    "high"
                    if any(
                        "security" in str(x).lower()
                        or "ci-root-cause" in str(x).lower()
                        for x in issue.get("labels", [])
                    )
                    else "normal"
                ),
                "status": "OPEN_NEEDS_TRIAGE",
                "title": issue.get("title") or f"Open issue #{number}",
                "source": {
                    "issue_number": issue.get("number"),
                    "updated_at": issue.get("updated_at"),
                    "url": issue.get("html_url"),
                },
                "next_action": "Match to an existing finding or PR; preserve occurrence history; assign a root cause, owner, and disposition.",
            }
        )

    for pr in snapshot.get("open_pull_requests", []):
        number = str(pr.get("number", "unknown"))
        tasks.append(
            {
                "id": _task_id("pr", number),
                "kind": "pull_request_review",
                "priority": "high" if pr.get("draft") is False else "normal",
                "status": "NEEDS_EXACT_HEAD_REVIEW",
                "title": pr.get("title") or f"Review pull request #{number}",
                "source": {
                    "pr_number": pr.get("number"),
                    "head_branch": pr.get("head_branch"),
                    "head_sha": pr.get("head_sha"),
                    "base_branch": pr.get("base_branch"),
                    "base_sha": pr.get("base_sha"),
                    "updated_at": pr.get("updated_at"),
                    "url": pr.get("html_url"),
                },
                "next_action": "Review diff, linked issues, dependencies, security findings, reviews, and required checks on the exact head SHA.",
            }
        )

    tasks.sort(
        key=lambda x: (
            {"critical": 0, "high": 1, "normal": 2}.get(x["priority"], 3),
            x["kind"],
            x["id"],
        )
    )
    collection = snapshot.get("collection", {})
    return {
        "schema_version": "1.0.0",
        "repository": snapshot.get("repository"),
        "source_commit_sha": snapshot.get("source_commit_sha"),
        "source_head_sha": snapshot.get("source_head_sha"),
        "source_tree_sha": snapshot.get("source_tree_sha"),
        "source_collected_at": snapshot.get("collected_at"),
        "source_completeness": collection,
        "summary": {
            "task_count": len(tasks),
            "open_issues": sum(t["kind"] == "existing_issue" for t in tasks),
            "open_pull_requests": sum(
                t["kind"] == "pull_request_review" for t in tasks
            ),
            "ci_failure_occurrences_in_window": len(failure_occurrences),
            "cancelled_run_occurrences_in_window": len(cancelled_occurrences),
            "canonical_open_ci_incidents": len(canonical_incidents),
            "ci_root_cause_status": (
                "LINKED_TO_CANONICAL_INCIDENT"
                if canonical_incidents
                else (
                    "NEEDS_ROOT_CAUSE"
                    if failure_occurrences
                    else "NO_FAILURES_IN_WINDOW"
                )
            ),
            "ci_incident_authority": ".github/workflows/dreamco-ci-incident-triage.yml + tools/buddy_failure_learning.py",
            "branch_count": collection.get("branches", {}).get("count", 0),
            "branch_graph_analysis": "owned by PR #20117; API branch heads alone are not ahead/behind evidence",
        },
        "tasks": tasks,
        "safety": {
            "generated_from_read_only_snapshot": True,
            "mutations_performed": False,
            "no_task_is_auto_closed": True,
            "no_branch_is_auto_modified": True,
            "no_pull_request_is_auto_merged": True,
            "no_production_deployment_is_triggered": True,
            "workflow_run_occurrences_are_not_separate_incidents": True,
            "ci_root_cause_engine_is_not_duplicated": True,
        },
    }


def render_markdown(queue: dict[str, Any]) -> str:
    summary = queue["summary"]
    lines = [
        "# Repository Recovery Queue",
        "",
        f"- Repository: {queue.get('repository')}",
        f"- Source snapshot: {queue.get('source_collected_at')}",
        f"- Tasks: {summary['task_count']} (open issues: {summary['open_issues']}; open PRs: {summary['open_pull_requests']})",
        f"- CI occurrences in window: {summary['ci_failure_occurrences_in_window']} failure/startup/timeout/action-required; {summary['cancelled_run_occurrences_in_window']} cancelled",
        f"- Canonical open CI root-cause incidents: {summary['canonical_open_ci_incidents']} ({summary['ci_root_cause_status']}; owned by {summary['ci_incident_authority']})",
        f"- Branches: {summary['branch_count']} (graph analysis: {summary['branch_graph_analysis']})",
        "",
        "| Priority | Kind | Status | Task | Source |",
        "|---|---|---|---|---|",
    ]
    for task in queue["tasks"]:
        source = task["source"]
        ref = (
            source.get("run_id")
            or source.get("issue_number")
            or source.get("pr_number")
            or ""
        )
        lines.append(
            f"| {task['priority']} | {task['kind']} | {task['status']} | {task['title'].replace('|', '/')} | {ref} |"
        )
    lines.extend(
        [
            "",
            "This queue is a triage artifact, not a completion report. Tasks remain open until exact-SHA repair and post-repair evidence are recorded.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--output-dir", default="artifacts/production-readiness")
    args = parser.parse_args()
    snapshot = json.loads(pathlib.Path(args.input).read_text(encoding="utf-8"))
    queue = build_queue(snapshot)
    out = pathlib.Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "recovery_queue.json").write_text(
        json.dumps(queue, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (out / "recovery_queue.md").write_text(render_markdown(queue), encoding="utf-8")
    print(json.dumps(queue["summary"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
