#!/usr/bin/env python3
"""Compile DreamCo's approved seven-college, G0-G6 curriculum into auditable course records.

The compiler never imports third-party lesson prose. It expands DreamCo-authored
college blueprints into original instruction, exercises, assessment contracts,
projects, and review requirements. It does not execute generated code or grant
training rights, mastery, or ownership clearance.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "config" / "dreamco-proprietary-education-curriculum.json"
OUTPUT = ROOT / "data" / "dreamco_training" / "bootcamp" / "proprietary_curriculum.v1.json"


def canonical(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")


def _lesson(college: dict[str, Any], level: dict[str, Any], module: str, index: int) -> dict[str, Any]:
    name = college["name"]
    level_name = level["name"]
    lesson_id = f'{college["id"]}-{level["id"].lower()}-lesson-{index:02d}'
    objective = (
        f"Given a {level['id']} {module.lower()} task in {name}, the learner will "
        f"explain the governing concepts, apply a repeatable method, and justify the result "
        "using observable evidence."
    )
    explanation = (
        f"This lesson studies {module.lower()} as an applied discipline within {name}. "
        f"At {level['id']}, the learner must {level['outcome'].lower()} "
        "Start by stating the system boundary, inputs, outputs, assumptions, and constraints. "
        "Then choose a method that can be checked independently; record intermediate decisions "
        "so another learner can reproduce the result. Separate measured observations from "
        "interpretations, and state what evidence would change the conclusion."
    )
    example = (
        f"Worked example: take a small, explicitly bounded {module.lower()} problem. "
        "Write down the initial conditions, identify two plausible approaches, choose one "
        "against the stated constraints, and record the expected result before execution. "
        "After execution, compare the observation with the expectation and explain any difference."
    )
    exercise = (
        f"Complete a new {module.lower()} task using the same method on different input data. "
        "Submit the problem statement, assumptions, working, result, and a short explanation "
        "of one failure mode that your method does not cover."
    )
    solution = (
        "A satisfactory solution makes assumptions explicit, follows a reproducible sequence, "
        "checks the result against an independent criterion, and identifies limitations. "
        "The answer key is a rubric rather than a single memorized output so unseen valid "
        "solutions can be evaluated fairly."
    )
    return {
        "lesson_id": lesson_id,
        "title": f'{level["id"]}: {module}',
        "learning_objective": objective,
        "explanation": explanation,
        "worked_example": example,
        "exercise": exercise,
        "solution_and_answer_key": solution,
        "independent_test_spec": {
            "test_type": "unseen_input_transfer",
            "assertions": [
                "the learner identifies all material inputs and constraints",
                "the method produces a reproducible result",
                "the result is checked against an independent criterion",
                "the learner explains at least one limitation"
            ],
            "execution": "not_run_by_curriculum_compiler",
            "sandbox_profile": "network_disabled_ephemeral_workspace_no_production_secrets"
        },
        "difficulty": level["id"],
        "authorship": "DreamCo-authored original instruction generated from the approved DreamCo blueprint",
        "rights_state": "candidate_pending_contributor_and_owner_rights_review",
        "content_sha256": sha256(canonical({"objective": objective, "explanation": explanation, "example": example, "exercise": exercise, "solution": solution}))
    }


def build(source: dict[str, Any]) -> dict[str, Any]:
    levels = source.get("levels", [])
    colleges = source.get("colleges", [])
    if [row.get("id") for row in levels] != [f"G{i}" for i in range(7)]:
        raise ValueError("curriculum must define ordered G0-G6 levels")
    if len(colleges) != 7 or len({row.get("id") for row in colleges}) != 7:
        raise ValueError("exactly seven uniquely identified colleges are required")

    courses = []
    for college in colleges:
        modules = college.get("modules", [])
        if len(modules) < 5:
            raise ValueError(f'{college["id"]} requires at least five authored modules')
        for level_index, level in enumerate(levels):
            # Progress through the college's own subject modules; never reuse a generic
            # placeholder course across colleges.
            selected = [
                modules[(level_index + offset) % len(modules)]
                for offset in range(3)
            ]
            lessons = [_lesson(college, level, module, index + 1) for index, module in enumerate(selected)]
            course_id = f'{college["id"]}-{level["id"].lower()}'
            prerequisites = [] if level_index == 0 else [f'{college["id"]}-g{level_index - 1}']
            course = {
                "course_id": course_id,
                "college_id": college["id"],
                "college": college["name"],
                "level": level["id"],
                "title": f'{college["name"]}: {level["name"]}',
                "description": college["description"] + " " + level["outcome"],
                "prerequisites": prerequisites,
                "learning_objectives": [
                    f"Explain the central ideas in {selected[0].lower()} and relate them to {college['name']}.",
                    f"Apply a documented method to a practical {selected[1].lower()} problem.",
                    f"Evaluate a result in {selected[2].lower()} using independent evidence and limitations."
                ],
                "lessons": lessons,
                "practical_exercise": {
                    "brief": f'Complete a bounded applied task spanning {", ".join(selected)}.',
                    "deliverables": ["problem definition", "assumptions and method", "working artifact or analysis", "verification evidence", "limitations"],
                    "automated_test_contract": {"required": True, "test_source": "DreamCo-authored independent test specification", "execution_status": "not_run"}
                },
                "coding_challenge": {
                    "required": bool(college["code"]),
                    "brief": f'Implement and test a small {selected[1].lower()} component.' if college["code"] else None,
                    "solution_policy": "Provide a rubric and independent tests; do not grade solely by matching a reference string." if college["code"] else None
                },
                "assessment": {
                    "questions": [
                        f"Explain the assumptions and constraints that govern {selected[0].lower()}.",
                        f"Compare two approaches to {selected[1].lower()} and justify the selected method.",
                        f"Identify a failure mode in {selected[2].lower()} and design an independent check."
                    ],
                    "grading": {"minimum_score": level["mastery"]["minimum_score"], "rubric_dimensions": ["conceptual_accuracy", "method", "verification", "reasoning", "limitations"]},
                    "human_review_required": level["mastery"].get("requires_human_review", False)
                },
                "independent_project": {
                    "brief": college["capstone"] if level["id"] == "G6" else f'Create a small, original {selected[0].lower()} artifact that demonstrates {level["outcome"].lower()}',
                    "evidence": ["versioned artifact", "reproducible steps", "test or evaluation results", "reflection and limitations"]
                },
                "mastery_requirements": {
                    **level["mastery"],
                    "required": ["lesson_retrieval", "practical_exercise_pass", "automated_assessment_pass", "unseen_transfer_pass"],
                    "reading_alone_is_never_mastery": True
                },
                "remediation": {
                    "method": "Identify the failed rubric dimension, assign the prerequisite lesson, provide a new worked example, and issue a different unseen task.",
                    "retest_policy": "A retest must use different inputs and retain both failure and recovery evidence."
                },
                "final_practical_examination": {
                    "brief": f"Independently solve and explain a new {college['name']} problem using the competencies of {level['id']}.",
                    "requires_unseen_inputs": True,
                    "requires_reproducible_evidence": True,
                    "human_review_required": level["mastery"].get("requires_human_review", False)
                },
                "completion_evidence": {
                    "required_receipts": ["lesson_attempts", "exercise_result", "assessment_result", "unseen_transfer_result", "review_receipt_if_required"],
                    "status": "not_started",
                    "mastery_awarded": False
                },
                "authorship": {
                    "author": "DreamCo Technologies",
                    "method": "first_party_blueprint_compilation",
                    "ownership_status": "candidate_pending_contributor_and_owner_rights_verification",
                    "source_blueprint": "config/dreamco-proprietary-education-curriculum.json"
                }
            }
            course["course_sha256"] = sha256(canonical(course))
            courses.append(course)

    payload = {
        "schema": "dreamco.proprietary_curriculum_compiled.v1",
        "version": source["version"],
        "title": source["title"],
        "owner": source["owner"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_blueprint": "config/dreamco-proprietary-education-curriculum.json",
        "source_sha256": sha256(canonical(source)),
        "summary": {
            "college_count": len(colleges),
            "level_count": len(levels),
            "course_count": len(courses),
            "lesson_count": sum(len(row["lessons"]) for row in courses),
            "mastery_awards": 0,
            "training_permission_granted": False,
            "publication_approved": False
        },
        "levels": levels,
        "colleges": colleges,
        "courses": courses,
        "content_policy": source["content_policy"],
        "mastery_policy": source["mastery_policy"],
        "publication_gate": {
            "requires_rights_manifest": True,
            "requires_originality_review": True,
            "requires_test_execution": True,
            "requires_human_review_when_specified": True,
            "requires_signed_approval_receipt": True,
            "automatic_publication": False
        }
    }
    return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source = json.loads(args.source.read_text(encoding="utf-8"))
    payload = build(source)
    rendered = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if not args.output.exists() or args.output.read_text(encoding="utf-8") != rendered:
            raise SystemExit("compiled curriculum is missing or stale")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(f'Compiled {payload["summary"]["course_count"]} courses and {payload["summary"]["lesson_count"]} original lesson records; no mastery or training permission granted.')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
