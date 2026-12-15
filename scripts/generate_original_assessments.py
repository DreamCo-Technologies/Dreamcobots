#!/usr/bin/env python3
"""Generate original DreamCo assessment and rubric records."""
from scripts.bootcamp_content_export import ROOT, compiled, export

if __name__ == "__main__":
    rows = [{"course_id": c["course_id"], "college": c["college"], "level": c["level"], **c["assessment"], "final_practical_examination": c["final_practical_examination"]} for c in compiled()["courses"]]
    export("original_assessments", rows, ROOT / "data/dreamco_training/bootcamp/generated/original-assessments.v1.json")
    print(f"Generated {len(rows)} assessment records; no learner mastery was awarded.")
