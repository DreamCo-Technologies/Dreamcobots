#!/usr/bin/env python3
"""Create candidate ownership records for DreamCo-authored curriculum assets.

The manifest records hashes and authorship declarations. It never asserts legal
ownership or training permission without independently verified assignments.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data/dreamco_training/bootcamp/proprietary_curriculum.v1.json"


def build(curriculum: dict[str, Any]) -> dict[str, Any]:
    records = []
    for course in curriculum.get("courses", []):
        assets = [{"asset_id": course["course_id"], "asset_sha256": course["course_sha256"], "asset_type": "course"}]
        assets.extend({
            "asset_id": lesson["lesson_id"],
            "asset_sha256": lesson["content_sha256"],
            "asset_type": "lesson"
        } for lesson in course.get("lessons", []))
        for asset in assets:
            records.append({
                **asset,
                "authorship_class": "DREAMCO_ORIGINAL",
                "creator": "DreamCo Technologies",
                "contributor_rights": [],
                "ownership_status": "CANDIDATE",
                "source_refs": ["config/dreamco-proprietary-education-curriculum.json"],
                "license_id": None,
                "attribution_text": None,
                "rights_evidence_ref": None,
                "signed_provenance_receipt": None,
                "signature_verification_ref": None,
                "human_reviewer": None,
                "created_at": datetime.now(timezone.utc).isoformat()
            })
    return {
        "schema": "dreamco.curriculum_ownership_manifest.v1",
        "owner": "DreamCo Technologies",
        "source_curriculum_sha256": curriculum.get("source_sha256"),
        "summary": {"asset_count": len(records), "verified_ownership_count": 0, "training_eligible_count": 0},
        "policy": "Candidate authorship declarations are not legal ownership verification. Contributor assignments, agreements, human review, and signed receipts are required before promotion.",
        "records": records
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/bootcamp/curriculum-ownership-candidates.json")
    args = parser.parse_args()
    curriculum = json.loads(args.input.read_text(encoding="utf-8"))
    payload = build(curriculum)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(payload["summary"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
