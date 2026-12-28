#!/usr/bin/env python3
"""Evaluate evidence receipts without fabricating mastery or trusting unsigned claims."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "artifacts/bootcamp/mastery-evaluation-report.json"
REQUIRED = ("division_id", "course_id", "learner_id", "lesson_attempt_ref", "exercise_result_ref",
            "assessment_result_ref", "unseen_transfer_result_ref", "test_run_sha", "evidence_sha256",
            "signature_verification_ref", "review_status")


def evaluate(receipts: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    for receipt in receipts:
        missing = [key for key in REQUIRED if not receipt.get(key)]
        valid_hash = isinstance(receipt.get("evidence_sha256"), str) and len(receipt["evidence_sha256"]) == 64
        signature_verified = receipt.get("signature_verified_by_trusted_verifier") is True
        tests_passed = receipt.get("exercise_passed") is True and receipt.get("assessment_passed") is True
        transfer_passed = receipt.get("unseen_transfer_passed") is True
        human_ok = receipt.get("review_status") in {"approved", "not_required"}
        eligible = not missing and valid_hash and signature_verified and tests_passed and transfer_passed and human_ok
        # This tool only produces a candidate; a trusted evidence-ledger service
        # must make the final signed mastery event.
        rows.append({
            "division_id": receipt.get("division_id"),
            "course_id": receipt.get("course_id"),
            "eligible_for_trusted_mastery_verifier": eligible,
            "mastery_awarded": False,
            "missing_fields": missing,
            "signature_verification_present": signature_verified,
            "reason": "trusted_ledger_write_and_delayed_retention_verification_required"
        })
    return {
        "schema": "dreamco.bootcamp.mastery_evaluation_report.v1",
        "summary": {
            "receipts_reviewed": len(rows),
            "eligible_for_trusted_verifier": sum(row["eligible_for_trusted_mastery_verifier"] for row in rows),
            "mastery_awards": 0
        },
        "policy": "This evaluator never writes mastery. A trusted signer and evidence ledger must verify receipts and delayed retention before a separate mastery event is recorded.",
        "items": rows
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--receipts", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    receipts = json.loads(args.receipts.read_text(encoding="utf-8"))
    if not isinstance(receipts, list):
        raise SystemExit("receipts input must be a JSON array")
    payload = evaluate(receipts)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(payload["summary"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
