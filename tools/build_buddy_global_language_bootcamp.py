"""Build Buddy's language-by-language bootcamp lessons from the canonical catalog.

This is a deterministic curriculum generator. It does not install packages,
execute third-party code, fetch external sources, train weights, or grant mastery.
"""

from __future__ import annotations

import argparse
import json
import re
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "config/buddy-global-programming-language-catalog.json"
DEFAULT_OUTPUT = ROOT / "data/buddy-global-language-bootcamp"
SCHEMA = "dreamco.buddy_global_programming_language_catalog.v1"


def load_catalog(path: Path = CATALOG) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA:
        raise ValueError("unsupported global programming language catalog schema")
    languages = data.get("languages")
    if not isinstance(languages, list) or data.get("language_count") != len(languages):
        raise ValueError("language_count must match the language inventory")
    ids: set[str] = set()
    for language in languages:
        required = {
            "id",
            "name",
            "language_kind",
            "paradigm",
            "core_ecosystem",
            "capability_summaries",
            "strengths",
            "limitations",
            "division_candidates",
        }
        if not required.issubset(language):
            raise ValueError(
                f"language profile missing fields: {language.get('id', '<unknown>')}"
            )
        if not isinstance(language["id"], str) or not re.fullmatch(
            r"[a-z0-9][a-z0-9_-]{0,79}", language["id"]
        ):
            raise ValueError("language ID must be a safe filename token")
        if (
            language.get("training_eligibility") != "not_authorized_by_catalog_entry"
            or language.get("capability_evidence_status")
            != "catalog_summary_unverified_for_mastery"
        ):
            raise ValueError("catalog cannot grant training or mastery")
        if language["id"] in ids:
            raise ValueError(f"duplicate language id: {language['id']}")
        ids.add(language["id"])
        for field in (
            "core_ecosystem",
            "strengths",
            "limitations",
            "division_candidates",
        ):
            values = language[field]
            if (
                not isinstance(values, list)
                or not values
                or any(not isinstance(item, str) for item in values)
            ):
                raise ValueError(
                    f"language {field} must be a nonempty string list: {language['id']}"
                )
        summaries = language["capability_summaries"]
        for lane in (
            "ai",
            "robotics_and_hardware",
            "human_professionals",
            "future_directions",
        ):
            if len(str(summaries.get(lane, "")).strip()) < 20:
                raise ValueError(
                    f"missing substantive {lane} summary: {language['id']}"
                )
    return data


def lesson_rows(language: dict[str, Any]) -> list[dict[str, Any]]:
    caps = language["capability_summaries"]
    base = language["id"]
    return [
        {
            "id": f"{base}-01-foundations",
            "level": "foundations",
            "title": f"{language['name']} foundations and execution model",
            "objective": f"Explain {language['name']}, its {language['paradigm']} model, syntax, runtime, memory model and core ecosystem.",
            "practice": f"Create an original small {language['name']} program, document setup, inputs, outputs and error handling.",
            "triad": {
                "ai": caps["ai"],
                "robotics_and_hardware": caps["robotics_and_hardware"],
                "human_professionals": caps["human_professionals"],
            },
        },
        {
            "id": f"{base}-02-ecosystem",
            "level": "applied_practice",
            "title": f"{language['name']} libraries and production patterns",
            "objective": f"Evaluate and use appropriate ecosystem components: {', '.join(language['core_ecosystem'])}.",
            "practice": "Build an original integration using a reviewed library version; pin dependencies and record license and security metadata.",
            "triad": {
                "ai": caps["ai"],
                "robotics_and_hardware": caps["robotics_and_hardware"],
                "human_professionals": caps["human_professionals"],
            },
        },
        {
            "id": f"{base}-03-specialization",
            "level": "advanced_specialization",
            "title": f"{language['name']} advanced applications, limits and future directions",
            "objective": f"Compare strengths ({'; '.join(language['strengths'])}) against limitations ({'; '.join(language['limitations'])}) and evaluate future projections.",
            "practice": f"Design a bounded project for {language['name']}; define a baseline, threat model, failure modes and an alternative-language comparison.",
            "future_directions": caps["future_directions"],
        },
        {
            "id": f"{base}-04-triad-capstone",
            "level": "mastery_and_transfer",
            "title": f"{language['name']} AI + robotics + human capstone",
            "objective": "Partition work between AI software, physical robotics/hardware and accountable human professionals.",
            "practice": "Produce an original artifact, isolated tests, a task-specific benchmark, an unseen transfer task and regression evidence.",
            "triad": {
                "ai": caps["ai"],
                "robotics_and_hardware": caps["robotics_and_hardware"],
                "human_professionals": caps["human_professionals"],
            },
            "human_review_required_for_hardware_or_high_impact_actions": True,
        },
        {
            "id": f"{base}-05-task-fit-and-usefulness",
            "level": "task_fit_and_usefulness",
            "title": f"When to use {language['name']}: task fit, usefulness and alternatives",
            "objective": f"Identify where {language['name']} is useful, where it is a poor fit, and how it compares with alternatives. Strengths: {'; '.join(language['strengths'])}. Limitations: {'; '.join(language['limitations'])}.",
            "practice": "Select a real task, map required platform/runtime/ecosystem constraints, propose at least two alternatives, and design an equivalent-task benchmark measuring correctness, security, latency, throughput, memory, cost and maintainability.",
            "triad": {
                "ai": caps["ai"],
                "robotics_and_hardware": caps["robotics_and_hardware"],
                "human_professionals": caps["human_professionals"],
            },
            "future_directions": caps["future_directions"],
            "human_review_required_for_hardware_or_high_impact_actions": True,
        },
    ]


def build(output_dir: Path = DEFAULT_OUTPUT) -> dict[str, Any]:
    catalog = load_catalog()
    output_dir.mkdir(parents=True, exist_ok=True)
    courses = []
    for language in catalog["languages"]:
        course = {
            "schema": "dreamco.buddy_language_course.v1",
            "language_id": language["id"],
            "language": language["name"],
            "language_kind": language["language_kind"],
            "paradigm": language["paradigm"],
            "core_ecosystem": language["core_ecosystem"],
            "strengths": language["strengths"],
            "limitations": language["limitations"],
            "division_candidates": language["division_candidates"],
            "division_routing_status": language["division_routing_status"],
            "source_review_status": language["source_review_status"],
            "training_eligibility": language["training_eligibility"],
            "status": "queued_not_studied",
            "mastery": False,
            "lessons": lesson_rows(language),
            "required_evidence": catalog["learning_contract"][
                "required_learning_evidence"
            ],
        }
        (output_dir / f"{language['id']}.json").write_text(
            json.dumps(course, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        display_path = f"{language['id']}.json"
        courses.append(
            {
                "language_id": language["id"],
                "language": language["name"],
                "path": display_path,
                "lesson_count": len(course["lessons"]),
                "status": course["status"],
            }
        )
    task_catalog_path = ROOT / "config/buddy-language-task-selection-curriculum.json"
    task_catalog = json.loads(task_catalog_path.read_text(encoding="utf-8"))
    if (
        task_catalog.get("schema")
        != "dreamco.buddy_language_task_selection_curriculum.v1"
    ):
        raise ValueError("unsupported language task-selection curriculum")
    task_lessons = []
    for task_id, language_ids, rationale in task_catalog.get("task_families", []):
        task_lessons.append(
            {
                "id": f"task-{task_id}",
                "level": "task_selection_and_usefulness",
                "title": f"Choose languages for {task_id.replace('_', ' ')}",
                "recommended_languages": language_ids,
                "objective": rationale,
                "practice": "Build equivalent implementations or adapters where feasible; pin versions and record platform, compiler, runtime, hardware, permissions and dependencies.",
                "assessment": "Pass correctness, security, latency, memory, cost, unseen holdout and regression checks. Recommendations are not measured winners.",
                "status": "queued_not_studied",
                "mastery": False,
            }
        )
    clone = task_catalog.get("clone_repository_lessons", {})
    task_lessons.append(
        {
            "id": "repository-cloning-and-benchmark-labs",
            "level": "repository_engineering",
            "title": clone.get("title", "Repository cloning and benchmark labs"),
            "objectives": clone.get("objectives", []),
            "policy": clone.get("policy", []),
            "suggested_repo_families": clone.get("suggested_repo_families", []),
            "efficiency_metrics": clone.get("efficiency_metrics", []),
            "assessment": "Demonstrate pinned provenance, license review, isolated sandbox and reproducible benchmark adapters.",
            "status": "queued_not_studied",
            "mastery": False,
        }
    )
    task_course = {
        "schema": "dreamco.buddy_language_task_selection_course.v1",
        "status": "queued_not_studied",
        "mastery": False,
        "lessons": task_lessons,
        "selection_policy": task_catalog.get("selection_policy", {}),
        "default_architecture": task_catalog.get("default_architecture", []),
    }
    (output_dir / "task-selection.json").write_text(
        json.dumps(task_course, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    index = {
        "schema": "dreamco.buddy_global_language_bootcamp_index.v1",
        "catalog": "config/buddy-global-programming-language-catalog.json",
        "language_count": len(courses),
        "language_lesson_count": sum(row["lesson_count"] for row in courses),
        "task_lesson_count": len(task_lessons),
        "lesson_count": sum(row["lesson_count"] for row in courses) + len(task_lessons),
        "courses": courses,
        "status": "generated_curriculum_not_evidence_of_study_or_mastery",
        "shared_scope": "all_55_canonical_divisions_and_65_masterbot_lanes",
        "specialty_routing": "recommendation_only_reviewed_crosswalk_authoritative",
    }
    (output_dir / "index.json").write_text(
        json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return index


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        with tempfile.TemporaryDirectory() as scratch:
            generated = Path(scratch)
            index = build(generated)
            expected = {
                file.name: file.read_bytes() for file in generated.glob("*.json")
            }
            actual = {
                file.name: file.read_bytes() for file in args.output.glob("*.json")
            }
            if actual != expected:
                raise SystemExit("generated curriculum is stale; regenerate explicitly")
    else:
        index = build(args.output)
    print(
        json.dumps(
            {
                "language_count": index["language_count"],
                "lesson_count": index["lesson_count"],
                "output": str(args.output),
                "check_mode": args.check,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
