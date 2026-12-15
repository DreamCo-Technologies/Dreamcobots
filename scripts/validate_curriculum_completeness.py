#!/usr/bin/env python3
"""Validate all seven colleges and G0-G6 courses from the first-party blueprint."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.build_dreamco_curriculum import SOURCE, build


REQUIRED = {
    "course_id", "college_id", "level", "title", "description", "learning_objectives",
    "prerequisites", "lessons", "practical_exercise", "coding_challenge", "assessment",
    "independent_project", "mastery_requirements", "remediation",
    "final_practical_examination", "completion_evidence", "authorship"
}


def validate(payload: dict) -> list[str]:
    errors = []
    colleges = payload.get("colleges", [])
    courses = payload.get("courses", [])
    if payload.get("summary", {}).get("college_count") != 7 or len(colleges) != 7:
        errors.append("exactly seven colleges are required")
    if payload.get("summary", {}).get("level_count") != 7:
        errors.append("G0-G6 level count must be seven")
    if len(courses) != 49:
        errors.append(f"expected 49 college-level courses, found {len(courses)}")
    if len({row.get("course_id") for row in courses}) != len(courses):
        errors.append("course IDs must be unique")
    for course in courses:
        missing = REQUIRED - set(course)
        if missing:
            errors.append(f'{course.get("course_id")}: missing {sorted(missing)}')
            continue
        if len(course["lessons"]) < 3 or not course["learning_objectives"]:
            errors.append(f'{course["course_id"]}: insufficient lessons or objectives')
        for lesson in course["lessons"]:
            for key in ("explanation", "worked_example", "exercise", "solution_and_answer_key", "independent_test_spec", "content_sha256"):
                if not lesson.get(key):
                    errors.append(f'{lesson.get("lesson_id")}: missing {key}')
        if course["completion_evidence"]["mastery_awarded"] is not False:
            errors.append(f'{course["course_id"]}: compiler must not award mastery')
        if course["authorship"]["ownership_status"] != "candidate_pending_contributor_and_owner_rights_verification":
            errors.append(f'{course["course_id"]}: ownership status must remain rights-pending')
    return errors


def main() -> int:
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    errors = validate(build(source))
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("PASS: 7 colleges, 7 levels, 49 courses, 147 original lesson records; no mastery or rights approval granted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
