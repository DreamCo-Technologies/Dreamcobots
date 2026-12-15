#!/usr/bin/env python3
"""Generate original DreamCo lesson records from the approved first-party blueprint."""
from pathlib import Path
from scripts.bootcamp_content_export import ROOT, compiled, export

if __name__ == "__main__":
    courses = compiled()["courses"]
    rows = [{"course_id": c["course_id"], **lesson} for c in courses for lesson in c["lessons"]]
    export("original_lessons", rows, ROOT / "data/dreamco_training/bootcamp/generated/original-lessons.v1.json")
    print(f"Generated {len(rows)} lesson records; publication remains gated.")
