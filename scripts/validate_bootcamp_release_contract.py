#!/usr/bin/env python3
"""Cross-artifact release contract for DreamCo Bootcamp validation layers.

This is a pre-publication integrity check. It does not grant rights, publish
courses, award mastery, authorize training, or certify production readiness.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.build_dreamco_curriculum import SOURCE, build
from scripts.build_curriculum_ownership_manifest import build as build_ownership
from scripts.validate_120_division_education_contract import validate as validate_divisions
from scripts.validate_curriculum_completeness import validate as validate_curriculum
from scripts.validate_original_content import validate as validate_original

DIVISIONS = ROOT / "config" / "generated" / "canonical-120-division-catalog.json"
SHA256 = re.compile(r"^[0-9a-f]{64}$")


def validate_release(
    source: dict[str, Any],
    curriculum: dict[str, Any],
    divisions: dict[str, Any],
    ownership: dict[str, Any],
) -> list[str]:
    errors: list[str] = []
    errors.extend(f"curriculum: {item}" for item in validate_curriculum(curriculum))
    errors.extend(f"originality: {item}" for item in validate_original(curriculum))
    errors.extend(f"divisions: {item}" for item in validate_divisions(divisions))

    if curriculum.get("source_sha256") is None:
        errors.append("compiled curriculum is missing its source blueprint hash")
    if ownership.get("source_curriculum_sha256") != curriculum.get("source_sha256"):
        errors.append("ownership candidate manifest is not bound to the compiled curriculum hash")

    summary = curriculum.get("summary", {})
    if summary.get("mastery_awards") != 0:
        errors.append("curriculum compiler must never award mastery")
    if summary.get("training_permission_granted") is not False:
        errors.append("curriculum compiler must never grant training permission")
    if summary.get("publication_approved") is not False:
        errors.append("curriculum compiler must not self-approve publication")
    publication = curriculum.get("publication_gate", {})
    if publication.get("automatic_publication") is not False:
        errors.append("automatic curriculum publication must remain disabled")
    for requirement in (
        "requires_rights_manifest",
        "requires_originality_review",
        "requires_test_execution",
        "requires_signed_approval_receipt",
    ):
        if publication.get(requirement) is not True:
            errors.append(f"publication gate must require {requirement}")

    records = ownership.get("records")
    if not isinstance(records, list) or not records:
        errors.append("ownership manifest must contain candidate asset records")
        records = []
    asset_ids: set[str] = set()
    expected_asset_hashes: dict[str, str] = {}
    for course in curriculum.get("courses", []):
        expected_asset_hashes[str(course.get("course_id", ""))] = str(course.get("course_sha256", ""))
        for lesson in course.get("lessons", []):
            expected_asset_hashes[str(lesson.get("lesson_id", ""))] = str(lesson.get("content_sha256", ""))
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            errors.append(f"ownership record {index} must be an object")
            continue
        asset_id = record.get("asset_id")
        if not isinstance(asset_id, str) or not asset_id.strip():
            errors.append(f"ownership record {index} has no asset_id")
        elif asset_id in asset_ids:
            errors.append(f"duplicate ownership asset_id: {asset_id}")
        else:
            asset_ids.add(asset_id)
        if not isinstance(record.get("asset_sha256"), str) or not SHA256.fullmatch(record["asset_sha256"]):
            errors.append(f"ownership record {asset_id or index} has an invalid SHA-256")
        if isinstance(asset_id, str) and asset_id in expected_asset_hashes and record.get("asset_sha256") != expected_asset_hashes[asset_id]:
            errors.append(f"ownership asset {asset_id} hash does not match compiled curriculum")
        if record.get("ownership_status") != "CANDIDATE":
            errors.append(f"ownership record {asset_id or index} must remain CANDIDATE until independent review")
        if record.get("signed_provenance_receipt") is not None:
            errors.append(f"candidate ownership record {asset_id or index} must not fabricate a signed receipt")
        if record.get("rights_evidence_ref") is not None:
            errors.append(f"candidate ownership record {asset_id or index} must not imply completed rights review")

    ownership_summary = ownership.get("summary", {})
    if ownership_summary.get("asset_count") != len(records):
        errors.append("ownership asset_count does not match the records array")
    if ownership_summary.get("verified_ownership_count") != 0:
        errors.append("candidate manifest must not claim verified ownership")
    if ownership_summary.get("training_eligible_count") != 0:
        errors.append("candidate manifest must not claim training eligibility")

    expected_asset_count = len(expected_asset_hashes)
    if len(records) != expected_asset_count:
        errors.append(f"ownership manifest must cover every course and lesson asset ({expected_asset_count}); found {len(records)}")
    if asset_ids != set(expected_asset_hashes):
        errors.append("ownership manifest asset identities do not exactly match compiled course and lesson assets")

    source_levels = [row.get("id") for row in source.get("levels", [])]
    if source_levels != [f"G{i}" for i in range(7)]:
        errors.append("source blueprint must contain ordered G0-G6 levels")
    if len(source.get("colleges", [])) != 7:
        errors.append("source blueprint must contain exactly seven colleges")

    return sorted(set(errors))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--divisions", type=Path, default=DIVISIONS)
    parser.add_argument("--ownership", type=Path, default=ROOT / "artifacts/bootcamp/curriculum-ownership-candidates.json")
    args = parser.parse_args()

    source = json.loads(args.source.read_text(encoding="utf-8"))
    divisions = json.loads(args.divisions.read_text(encoding="utf-8"))
    curriculum = build(source)
    ownership = (
        json.loads(args.ownership.read_text(encoding="utf-8"))
        if args.ownership.exists()
        else build_ownership(curriculum)
    )
    errors = validate_release(source, curriculum, divisions, ownership)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(json.dumps({
        "status": "VALIDATION_PASS_CANDIDATES_ONLY",
        "colleges": 7,
        "levels": 7,
        "courses": curriculum["summary"]["course_count"],
        "lessons": curriculum["summary"]["lesson_count"],
        "independent_training_targets": 120,
        "ownership_candidates": ownership["summary"]["asset_count"],
        "verified_ownership": 0,
        "training_permission_granted": False,
        "mastery_awards": 0,
        "publication_approved": False,
        "production_ready": False,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
