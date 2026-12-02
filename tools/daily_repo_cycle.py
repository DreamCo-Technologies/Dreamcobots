"""One daily cycle: repository scan, curriculum generation, and gated training plan.

Course scaffolds are generated and integrity-checked. Model training remains
blocked until a separate explicit, zero-cost authorization is validated.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from benchmarks.study_courses.catalog import catalog
from scripts.generate_original_courses import generate_all_courses
from tools.expert_section_scan import scan
from tools.build_bootcamp_coverage_scorecard import build_scorecard

TAXONOMY_PATH = ROOT / "data" / "sources" / "category_taxonomy.json"
GENERATED_COURSES_DIR = ROOT / "reports" / "generated_course_scaffolds"
COVERAGE_EVENTS_PATH = ROOT / "reports" / "bootcamp-coverage-events.jsonl"
COVERAGE_SCORECARD_PATH = ROOT / "reports" / "BOOTCAMP_COVERAGE_SCORECARD.json"


def cycle() -> dict:
    courses = catalog()
    review = scan()
    generated = generate_all_courses(TAXONOMY_PATH, GENERATED_COURSES_DIR)
    coverage = build_scorecard(COVERAGE_EVENTS_PATH, ROOT)
    return {
        "scan": review,
        "build": {"status": "planned", "erased": False},
        "train": {
            "status": "blocked_requires_explicit_zero_cost_authorization",
            "weights_downloaded": False,
            "training_started": False,
        },
        "coverage_scorecard": coverage,
        "bootcamp": {
            "courses": len(courses["courses"]),
            "ran": True,
            "certified": False,
            "original_course_scaffolds": generated,
        },
        "production": {
            "status": "external_config_required",
            "expert_approved": False,
            "green": False,
            "blocker": "live host secrets are not in the repo",
        },
        "green": False,
    }


def render(report: dict) -> str:
    lines = [
        "# Daily production scan",
        "",
        "Expert review only. This file does not mark the repository production ready.",
        "",
    ]
    lines.append(f"- Sections scanned: {len(report['scan']['sections'])}")
    lines.append(f"- Duplicate file names: {report['scan']['duplicate_names']}")
    lines.append(f"- Existing study catalog entries: {report['bootcamp']['courses']}")
    generated = report["bootcamp"]["original_course_scaffolds"]
    lines.append(f"- Original course scaffolds generated: {generated['total_courses_generated']}")
    lines.append(f"- Course catalog SHA-256: {generated['catalog_sha256']}")
    lines.append(f"- Provenance manifest SHA-256: {generated['manifest_sha256']}")
    lines.append(f"- Course status: {generated['course_status']}")
    lines.append(f"- Rights status: {generated['rights_status']}")
    lines.append(f"- Train: {report['train']['status']}")
    lines.append(f"- Production status: {report['production']['status']}")
    lines.append(f"- Blocker: {report['production']['blocker']}")
    lines.append("- Deleted files: 0")
    return "\n".join(lines) + "\n"


def main() -> int:
    report = cycle()
    reports_dir = ROOT / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    COVERAGE_SCORECARD_PATH.write_text(
        json.dumps(report["coverage_scorecard"], indent=2) + "\n", encoding="utf-8"
    )
    (reports_dir / "DAILY_REPO_CYCLE.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    (reports_dir / "DAILY_PRODUCTION_SCAN.md").write_text(
        render(report), encoding="utf-8"
    )
    page = ROOT / "website" / "data" / "daily-cycle.json"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(
        json.dumps(
            {
                "sections": len(report["scan"]["sections"]),
                "duplicate_names": report["scan"]["duplicate_names"],
                "bootcamp_courses": report["bootcamp"]["courses"],
                "original_course_scaffolds": report["bootcamp"]["original_course_scaffolds"]["total_courses_generated"],
                "course_catalog_sha256": report["bootcamp"]["original_course_scaffolds"]["catalog_sha256"],
                "coverage_measurement": report["coverage_scorecard"]["overall"]["measurement_status"],
                "coverage_percent": report["coverage_scorecard"]["overall"]["coverage_percent"],
                "train": report["train"]["status"],
                "production": report["production"]["status"],
                "expert_approved": False,
                "green": False,
            },
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "bootcamp_catalog_entries": report["bootcamp"]["courses"],
                "original_course_scaffolds": report["bootcamp"]["original_course_scaffolds"]["total_courses_generated"],
                "train": report["train"]["status"],
                "green": False,
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
