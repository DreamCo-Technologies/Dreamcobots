"""Buddy scheduler adapter for AI College course-authoring work.

This adapter exposes the 65 canonical course shells as work resources. It does
not mark courses complete, assign unreviewed occupational tasks, train models,
or award mastery.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Iterable, Any

from buddy.learning.study_resource_scheduler import Capability, Resource, choose_next, study_plan
from tools.build_ai_college_task_routing import (
    DEFAULT_ASSIGNMENTS,
    DEFAULT_DOMAIN_CROSSWALK,
    DEFAULT_REGISTRY,
    build_manifest,
    load_assignments,
    load_domain_crosswalk,
    load_registry,
)

ROOT = Path(__file__).resolve().parents[2]
AUTHORING_METHODS = (
    "map_authorized_onet_tasks",
    "classify_four_execution_tiers",
    "author_original_lesson_and_workflow",
    "build_sandbox_and_holdout_tests",
    "complete_authorized_reverse_engineering_lab",
    "build_professional_vibe_coding_tool",
    "prepare_rights_cleared_distillation_plan",
    "complete_three_division_swarm_capstone",
    "record_reviewable_evidence",
)


def _resource_id(course_id: str) -> int:
    digest = hashlib.sha256(course_id.encode("utf-8")).digest()
    return (int.from_bytes(digest[:8], "big") & 0x7FFFFFFFFFFFFFFF) or 1


def load_ai_college_courses(root: Path = ROOT) -> list[dict[str, Any]]:
    registry_path = root / DEFAULT_REGISTRY.relative_to(ROOT)
    assignments_path = root / DEFAULT_ASSIGNMENTS.relative_to(ROOT)
    crosswalk_path = root / DEFAULT_DOMAIN_CROSSWALK.relative_to(ROOT)
    lanes = load_registry(registry_path)
    assignments = load_assignments(assignments_path)
    crosswalk = load_domain_crosswalk(crosswalk_path) if crosswalk_path.is_file() else {}
    return [build_manifest(lane, assignments, crosswalk) for lane in lanes]


def onet_task_index_status(root: Path = ROOT) -> dict[str, Any]:
    """Summarize the imported task index without treating it as approved lane assignments."""
    path = root / "data/onet/onet-task-index.json"
    if not path.is_file():
        return {
            "available": False,
            "complete": False,
            "task_count": 0,
            "release": None,
            "source_file_sha256": None,
            "lane_assignments_approved": False,
            "execution_tier_assignments_approved": False,
            "training_eligible": False,
        }
    document = json.loads(path.read_text(encoding="utf-8"))
    tasks = document.get("tasks", [])
    inventory = document.get("inventory", {})
    source = document.get("source", {})
    return {
        "available": True,
        "complete": inventory.get("complete") is True,
        "task_count": len(tasks) if isinstance(tasks, list) else 0,
        "release": source.get("version"),
        "source_file_sha256": source.get("source_file_sha256"),
        "lane_assignments_approved": False,
        "execution_tier_assignments_approved": False,
        "training_eligible": False,
    }


def resources_for_masterbot(masterbot: str, root: Path = ROOT) -> list[Resource]:
    courses = load_ai_college_courses(root)
    selected = [course for course in courses if course["canonical_name"] == masterbot]
    if not selected:
        raise ValueError(f"unknown canonical MasterBot lane: {masterbot}")
    course = selected[0]
    return [
        Resource(
            id=_resource_id(course["course_id"]),
            name=f"AI College course authoring: {course['canonical_name']}",
            category="ai_college_course_authoring",
            url="",
            methods=AUTHORING_METHODS,
        )
    ]


def plan_next_for_masterbot(
    masterbot: str,
    gaps: Iterable[Capability],
    root: Path = ROOT,
    *,
    recent: set[int] | None = None,
) -> dict[str, Any] | None:
    courses = load_ai_college_courses(root)
    course = next((row for row in courses if row["canonical_name"] == masterbot), None)
    if course is None:
        raise ValueError(f"unknown canonical MasterBot lane: {masterbot}")
    resources = resources_for_masterbot(masterbot, root)
    gap_list = list(gaps)
    chosen = choose_next(resources, gap_list, recent=recent)
    if chosen is None:
        return None
    capability = next(
        (gap for gap in gap_list if gap.category.lower() == chosen.category.lower()),
        gap_list[0] if gap_list else Capability(name=masterbot, category=chosen.category),
    )
    plan = study_plan(chosen, capability)
    plan.update({
        "track_id": "ai-college-four-tier",
        "course_id": course["course_id"],
        "lane_id": course["lane_id"],
        "masterbot": masterbot,
        "lane_role": course["lane_role"],
        "domain_mapping": course["domain_mapping"],
        "task_pipeline": course["task_pipeline"],
        "onet_task_index": onet_task_index_status(root),
        "course_status": course["course_status"],
        "graduation_gate": course["graduation_gate"],
        "required_authoring_methods": list(AUTHORING_METHODS),
        "completion_status": "queued_for_course_authoring",
        "mastery_awarded": False,
        "model_weight_training_authorized": False,
        "paid_compute_authorized": False,
    })
    return plan
