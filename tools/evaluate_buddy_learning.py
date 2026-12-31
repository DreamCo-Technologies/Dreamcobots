#!/usr/bin/env python3
"""Grade Buddy only from recorded, versioned learning evidence; never synthesize scores."""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from buddy.teaching.adaptive_learning import LearningAssessment, assess_and_adapt

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "config" / "model-fleet-120-registry.json"
DEFAULT_INPUT = ROOT / "artifacts" / "learning" / "assessments.jsonl"
SHA256 = re.compile(r"^[0-9a-f]{64}$")


def load_jsonl(path: Path) -> tuple[list[dict], list[dict]]:
    rows, errors = [], []
    if not path.is_file():
        return rows, errors
    for line_number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), 1
    ):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
            if not isinstance(item, dict):
                raise ValueError("record must be a JSON object")  # noqa: TRY004
            rows.append(item)
        except (json.JSONDecodeError, ValueError) as exc:
            errors.append({"line": line_number, "reason": str(exc)})
    return rows, errors


def evaluate(registry_path: Path, evidence_path: Path) -> dict:
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    masterbots = registry.get("masterbot_models", [])
    domains = registry.get("domain_models", [])
    if len(masterbots) != 65 or len(domains) != 55:
        raise ValueError(
            "canonical registry must contain 65 MasterBots and 55 domain models"
        )
    expected = [row["model_id"] for row in masterbots + domains]
    if len(set(expected)) != 120:
        raise ValueError("canonical model IDs must be unique")
    records, parse_errors = load_jsonl(evidence_path)
    by_model = defaultdict(list)
    human_records = []
    for row in records:
        if row.get("audience") == "human":
            human_records.append(row)
        elif row.get("audience") == "ai_model" and row.get("learner_id") in expected:
            by_model[row["learner_id"]].append(row)

    model_results = []
    for model_id in expected:
        candidates = by_model.get(model_id, [])
        if not candidates:
            model_results.append(
                {
                    "model_id": model_id,
                    "status": "NOT_MEASURED",
                    "reason": "No independent learning assessment receipt.",
                }
            )
            continue
        row = candidates[-1]
        holdout_sha = row.get("holdout_dataset_sha256")
        checkpoint_sha = row.get("checkpoint_sha256")
        evaluator_version = row.get("evaluator_version")
        if (
            row.get("holdout_evaluated") is not True
            or not isinstance(holdout_sha, str)
            or not SHA256.fullmatch(holdout_sha)
        ):
            model_results.append(
                {
                    "model_id": model_id,
                    "status": "BLOCKED",
                    "reason": "Independent holdout flag and SHA-256 dataset identity are required.",
                }
            )
            continue
        if (
            not isinstance(checkpoint_sha, str)
            or not SHA256.fullmatch(checkpoint_sha)
            or not evaluator_version
        ):
            model_results.append(
                {
                    "model_id": model_id,
                    "status": "BLOCKED",
                    "reason": "Checkpoint SHA-256 and evaluator version are required.",
                }
            )
            continue
        try:
            assessment = LearningAssessment(
                learner_id=model_id,
                capability_id=str(row["capability_id"]),
                audience="ai_model",
                accuracy=float(row["accuracy"]),
                retention=float(row["retention"]),
                transfer=float(row["transfer"]),
                hints_used=int(row.get("hints_used", 0)),
                attempts=int(row["attempts"]),
                holdout_evaluated=True,
            )
            decision = assess_and_adapt(assessment)
        except (KeyError, TypeError, ValueError) as exc:
            model_results.append(
                {
                    "model_id": model_id,
                    "status": "BLOCKED",
                    "reason": f"Invalid assessment: {exc}",
                }
            )
            continue
        model_results.append(
            {
                "model_id": model_id,
                "status": "MASTERED" if decision.mastery_verified else "NEEDS_WORK",
                "score": decision.score,
                "confidence": decision.confidence,
                "next_action": decision.next_action,
                "checkpoint_sha256": checkpoint_sha,
                "holdout_dataset_sha256": holdout_sha,
                "evaluator_version": evaluator_version,
            }
        )

    human_results = []
    for row in human_records:
        try:
            assessment = LearningAssessment(
                learner_id=str(row["learner_id"]),
                capability_id=str(row["capability_id"]),
                audience="human",
                accuracy=float(row["accuracy"]),
                retention=float(row["retention"]),
                transfer=float(row["transfer"]),
                hints_used=int(row.get("hints_used", 0)),
                attempts=int(row["attempts"]),
            )
            decision = assess_and_adapt(assessment)
            human_results.append(
                {
                    "learner_id": decision.learner_id,
                    "capability_id": decision.capability_id,
                    "score": decision.score,
                    "confidence": decision.confidence,
                    "next_action": decision.next_action,
                    "mastery_verified": decision.mastery_verified,
                }
            )
        except (KeyError, TypeError, ValueError) as exc:
            human_results.append(
                {"status": "BLOCKED", "reason": f"Invalid human assessment: {exc}"}
            )

    measured = [row for row in model_results if row.get("score") is not None]
    mastered = sum(row["status"] == "MASTERED" for row in model_results)
    status = (
        "NOT_MEASURED"
        if not measured
        else ("COMPLETE" if len(measured) == 120 else "PARTIAL")
    )
    return {
        "schema": "dreamco.buddy_learning_evaluation.v1",
        "generated_at": datetime.now(UTC).isoformat(),
        "status": status,
        "canonical_model_count": 120,
        "measured_model_count": len(measured),
        "not_measured_model_count": sum(
            row["status"] == "NOT_MEASURED" for row in model_results
        ),
        "blocked_model_count": sum(row["status"] == "BLOCKED" for row in model_results),
        "mastered_model_count": mastered,
        "average_verified_score": (
            round(sum(row["score"] for row in measured) / len(measured), 4)
            if measured
            else None
        ),
        "human_assessment_count": len(human_records),
        "human_results": human_results,
        "human_assessment_parse_errors": parse_errors,
        "models": model_results,
        "truth_boundary": "Only assessments with independent holdout dataset SHA-256, checkpoint SHA-256, evaluator version, and valid scores are measured. Missing evidence is NOT_MEASURED, never zero or PASS.",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "config" / "generated" / "buddy-learning-evaluation.json",
    )
    args = parser.parse_args()
    report = evaluate(args.registry, args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                key: report[key]
                for key in (
                    "status",
                    "canonical_model_count",
                    "measured_model_count",
                    "not_measured_model_count",
                    "blocked_model_count",
                    "mastered_model_count",
                    "average_verified_score",
                    "human_assessment_count",
                )
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
