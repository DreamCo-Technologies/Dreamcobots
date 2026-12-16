#!/usr/bin/env python3
"""Verify an actual vision training receipt and checkpoint hash; never invent metrics."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def evaluate(receipt_path: Path, root: Path = ROOT) -> dict:
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    checkpoint = Path(receipt.get("checkpoint_path", ""))
    if not checkpoint.is_absolute():
        checkpoint = root / checkpoint
    if not checkpoint.is_file():
        raise ValueError("training checkpoint does not exist")
    actual_hash = digest(checkpoint)
    if receipt.get("checkpoint_sha256") != actual_hash:
        raise ValueError("checkpoint SHA-256 does not match the training receipt")
    metrics = receipt.get("private_holdout_evaluation")
    if not isinstance(metrics, dict) or metrics.get("evaluation_split") != "private_holdout":
        raise ValueError("a real private-holdout evaluation receipt is required")
    accuracy = metrics.get("accuracy")
    if isinstance(accuracy, bool) or not isinstance(accuracy, (int, float)) or not 0 <= accuracy <= 1:
        raise ValueError("holdout accuracy is missing or invalid")
    return {
        "schema": "dreamco.image_distillation_evaluation_report.v1",
        "status": "EVIDENCE_VERIFIED_NOT_RELEASE_APPROVED",
        "checkpoint_sha256": actual_hash,
        "examples_evaluated": metrics.get("examples"),
        "accuracy": accuracy,
        "evaluation_split": "private_holdout",
        "release_approved": False,
        "production_ready": False
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/vision/evaluation-report.json")
    args = parser.parse_args()
    payload = evaluate(args.receipt)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
