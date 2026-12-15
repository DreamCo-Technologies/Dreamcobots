"""Convert source-linked portfolio findings into Buddy's existing Bootcamp execution packets.

This adapter prepares learning requests only. The normal FleetExecutor remains the
execution authority; this module never mutates repositories, runs code, or trains weights.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from buddy.bootcamp.live_learning_bridge import prepare_learning_execution
from buddy.bootcamp.task_learning_router import LearningResource, TaskRequest

SKILLS = (
    "software debugging",
    "root cause analysis",
    "repository inventory",
    "CI workflow diagnosis",
    "automated testing",
    "regression testing",
    "evidence provenance",
    "safe code repair",
)


def _request_id(task_id: str) -> str:
    return "portfolio-learning-" + hashlib.sha256(task_id.encode("utf-8")).hexdigest()[:20]


def build_learning_requests(queue: dict[str, Any]) -> dict[str, Any]:
    if queue.get("schema") != "dreamco.buddy.portfolio_bootcamp_queue.v1":
        raise ValueError("unsupported portfolio Bootcamp queue schema")
    tasks = queue.get("tasks")
    if not isinstance(tasks, list):
        raise ValueError("portfolio Bootcamp queue tasks must be an array")
    packets = []
    seen = set()
    for task in tasks:
        if not isinstance(task, dict):
            raise ValueError("portfolio Bootcamp task must be an object")
        task_id = task.get("task_id")
        source_url = task.get("source_url") or task.get("source_issue")
        repository = task.get("repository")
        if not isinstance(task_id, str) or not task_id or task_id in seen:
            raise ValueError("task IDs must be non-empty and unique")
        seen.add(task_id)
        if not isinstance(repository, str) or "/" not in repository:
            raise ValueError(f"{task_id}: canonical repository identity is required")
        parsed = urlparse(str(source_url or ""))
        if parsed.scheme != "https" or parsed.netloc != "github.com":
            raise ValueError(f"{task_id}: a source-linked GitHub HTTPS URL is required")
        if task.get("training_eligible") is not False:
            raise ValueError(f"{task_id}: portfolio observations cannot self-authorize training")
        family = str(task.get("failure_family") or "UNCLASSIFIED")
        title = str(task.get("source_title") or task.get("learning_objective") or task_id)
        skills = tuple(dict.fromkeys((*SKILLS, family)))
        resource = LearningResource(
            id=f"repository-source:{repository}",
            name=f"{repository} source and issue evidence",
            url=str(source_url),
            skills=skills,
            modes=("read", "practice"),
            access="free",
            quality=0.8,
            supports_execution=False,
            license_review_required=True,
            provider_kind="repository_evidence",
        )
        request = TaskRequest(
            request=f"Diagnose {family} issue in {repository}: {title}",
            skills=skills,
            preferred_mode="practice",
            max_cost_per_hour_usd=0.0,
            allow_paid=False,
            allow_external_access=False,
        )
        packet = prepare_learning_execution(
            request,
            [resource],
            request_id=_request_id(task_id),
            task_id=task_id,
            sandbox_profile="repository-read-only-diagnosis",
            allowed_tools=[],
            source_rights_refs=[str(source_url)],
            practice_task_ids=[task_id],
            approval_requirements=[
                "owner_review_required_before_source_mutation",
                "pull_request_review_and_owner_merge_required",
                "rights_review_required_before_shared_training",
            ],
            compute_budget_usd=0.0,
            time_budget_seconds=300,
        )
        packet["portfolio_source"] = {
            "repair_execution_status": "DIAGNOSIS_PLAN_ONLY",
            "execution_blocker": "The AgenticWorkbench currently reports PLANNED_NOT_EXECUTED because no reasoning adapter is configured. This intake does not bind its deterministic write/test tools to the portfolio tasks; existing Stage 06 remains limited to its exact generated-artifact allowlist.",
            "agentic_workbench_reasoning_status": "NOT_CONFIGURED",
            "agentic_workbench_available_tools": ["symbol_map", "search_repo", "read_file", "apply_patch", "write_file", "run_terminal", "load_instructions", "review_diff"],
            "repository": repository,
            "source_url": str(source_url),
            "failure_family": family,
            "severity": task.get("severity", "UNCLASSIFIED"),
            "priority": task.get("priority", "UNCLASSIFIED"),
            "training_eligible": False,
            "rights_status": task.get("rights_status", "REVIEW_REQUIRED"),
        }
        packets.append(packet)
    return {
        "schema": "dreamco.buddy.portfolio_learning_requests.v1",
        "request_count": len(packets),
        "execution_started": False,
        "training_started": False,
        "weights_trained": False,
        "requests": packets,
        "truth_boundary": "These are prepared Bootcamp requests, not executed tasks or completed learning evidence. FleetExecutor must enforce approval, read-only permissions, sandbox isolation, and evidence capture.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, default=Path("reports/buddy-portfolio-bootcamp-queue.json"))
    parser.add_argument("--out", type=Path, default=Path("reports/buddy-portfolio-learning-requests.json"))
    args = parser.parse_args()
    queue = json.loads(args.queue.read_text(encoding="utf-8"))
    report = build_learning_requests(queue)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"request_count": report["request_count"], "execution_started": False, "training_started": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
