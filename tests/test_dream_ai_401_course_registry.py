from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_course_manifest_is_review_gated_and_has_four_modules() -> None:
    course = json.loads((ROOT / "courses/dream_ai_401/course.json").read_text(encoding="utf-8"))
    assert course["course_id"] == "dream-ai-401"
    assert course["target_divisions"] == ["19_dream_artificial_intelligence", "12_dream_bootcamp"]
    assert course["masterbot_routing"]["status"] == "NOT_MAPPED"
    assert course["learner_visible"] is False
    assert course["training_eligible"] is False
    assert course["certification_enabled"] is False
    assert course["clean_room_status"] == "NOT_YET_VERIFIED"
    assert [module["id"] for module in course["modules"]] == [
        "M1-TEACHER-TRACE",
        "M2-REJECTION-SAMPLING",
        "M3-LOGIT-DISTILL",
        "M4-HOLDOUT-TEACHBACK",
    ]


def test_course_track_registry_routes_draft_to_owner_review_backlog() -> None:
    registry = json.loads(
        (ROOT / "config/buddy-course-track-registry.json").read_text(encoding="utf-8")
    )
    matches = [row for row in registry["tracks"] if row["id"] == "dream-ai-401-distillation"]
    assert len(matches) == 1
    track = matches[0]
    assert track["source"] == "courses/dream_ai_401/course.json"
    assert track["parser"] == "modules"
    assert track["delivery"] == "owner_review_backlog_only"
    assert track["learner_visible"] is False
    assert track["review_status"] == "review_required"


def test_curriculum_jsonl_contains_only_four_original_draft_modules() -> None:
    path = ROOT / "courses/dream_ai_401/curriculum.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(rows) == 4
    assert {row["module"] for row in rows} == {
        "M1-TEACHER-TRACE",
        "M2-REJECTION-SAMPLING",
        "M3-LOGIT-DISTILL",
        "M4-HOLDOUT-TEACHBACK",
    }
    assert all(row["clean_room_status"] == "draft_pending_review" for row in rows)
