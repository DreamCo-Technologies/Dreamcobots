#!/usr/bin/env python3
"""Screen generated first-party course content for empty fields and exact duplicates.

This is an engineering quality screen, not a legal opinion or copyright clearance.
The separate clean-room rights workflow remains mandatory before publication/training.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.build_dreamco_curriculum import SOURCE, build


def validate(payload: dict) -> list[str]:
    errors = []
    lesson_hashes = defaultdict(list)
    for course in payload.get("courses", []):
        for lesson in course.get("lessons", []):
            for field in ("explanation", "worked_example", "exercise", "solution_and_answer_key"):
                value = lesson.get(field)
                if not isinstance(value, str) or len(value.strip()) < 80:
                    errors.append(f'{lesson.get("lesson_id")}: {field} is empty or too short')
            lesson_hashes[lesson.get("content_sha256")].append(lesson.get("lesson_id"))
    for digest, lesson_ids in lesson_hashes.items():
        if digest and len(lesson_ids) > 1:
            errors.append(f"exact duplicate lesson content hash {digest}: {lesson_ids}")
    if payload.get("summary", {}).get("mastery_awards") != 0:
        errors.append("content generation must not award mastery")
    if payload.get("summary", {}).get("training_permission_granted") is not False:
        errors.append("content generation must not grant model-training permission")
    return errors


def main() -> int:
    payload = build(json.loads(SOURCE.read_text(encoding="utf-8")))
    errors = validate(payload)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("PASS: original-content structure is complete with no exact duplicate lesson records; legal clearance remains separate.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
