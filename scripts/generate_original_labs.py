#!/usr/bin/env python3
"""Generate practical labs and independent sandbox contracts."""
from scripts.bootcamp_content_export import ROOT, compiled, export

if __name__ == "__main__":
    rows = [{"course_id": c["course_id"], "college": c["college"], "level": c["level"], **c["practical_exercise"]} for c in compiled()["courses"]]
    export("original_labs", rows, ROOT / "data/dreamco_training/bootcamp/generated/original-labs.v1.json")
    print(f"Generated {len(rows)} lab briefs; none were executed by this generator.")
