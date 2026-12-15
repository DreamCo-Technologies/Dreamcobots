#!/usr/bin/env python3
"""Generate original DreamCo project briefs and evidence requirements."""
from scripts.bootcamp_content_export import ROOT, compiled, export

if __name__ == "__main__":
    rows = [{"course_id": c["course_id"], "college": c["college"], "level": c["level"], **c["independent_project"]} for c in compiled()["courses"]]
    export("original_projects", rows, ROOT / "data/dreamco_training/bootcamp/generated/original-projects.v1.json")
    print(f"Generated {len(rows)} project briefs; project completion is not inferred.")
