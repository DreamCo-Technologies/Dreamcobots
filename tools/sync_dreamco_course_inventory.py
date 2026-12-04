"""Synchronize counts for the DreamCo-owned canonical course registry."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
POLICY = ROOT / "config/buddy-continuous-study-policy.json"
TRACKS = ROOT / "config/buddy-course-track-registry.json"


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_policy(root: Path = ROOT) -> dict[str, Any]:
    policy = read_json(root / POLICY.relative_to(ROOT))
    registry = read_json(root / TRACKS.relative_to(ROOT))
    from buddy.learning.course_track_registry import load_course_lessons
    lessons = load_course_lessons(root)
    study_assets = policy.setdefault("study_assets", {})
    track_count = len(registry.get("tracks", []))
    lesson_count = len(lessons)
    if track_count != 10:
        raise ValueError(f"expected 10 DreamCo canonical course tracks, found {track_count}")
    if any("huggingface" in row.get("parser", "").casefold() or "freecodecamp" in row.get("parser", "").casefold()
           for row in registry.get("tracks", []) if isinstance(row, dict)):
        raise ValueError("external provider parsers cannot enter the canonical course registry")
    counts_changed = (
        study_assets.get("course_track_count") != track_count
        or study_assets.get("course_lesson_count") != lesson_count
    )
    study_assets["course_track_count"] = track_count
    study_assets["course_lesson_count"] = lesson_count
    if counts_changed or not study_assets.get("course_lesson_count_updated_at"):
        study_assets["course_lesson_count_updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return policy


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if the canonical course counts are stale")
    args = parser.parse_args()
    expected = json.dumps(build_policy(), ensure_ascii=False, indent=2) + "\n"
    actual = POLICY.read_text(encoding="utf-8") if POLICY.is_file() else ""
    if args.check:
        if actual != expected:
            expected_assets = json.loads(expected).get("study_assets", {})
            actual_assets = json.loads(actual).get("study_assets", {}) if actual else {}
            for key in ("course_track_count", "course_lesson_count", "course_lesson_count_updated_at"):
                if expected_assets.get(key) != actual_assets.get(key):
                    print(f"stale study_assets.{key}: checked_in={actual_assets.get(key)!r}; generated={expected_assets.get(key)!r}")
            raise SystemExit("DreamCo canonical course inventory is stale")
        print("DreamCo canonical course inventory: PASS")
        return 0
    POLICY.write_text(expected, encoding="utf-8")
    print("DreamCo canonical course inventory synchronized")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
