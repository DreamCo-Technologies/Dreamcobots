"""Original synthetic exercises for source-grounded web learning.

No web retrieval, external text copying, model training, or rights approval.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections.abc import Callable
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "config/buddy-web-learning-curriculum.json"


def canonical(value: Any) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def modules() -> list[dict[str, Any]]:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    if data.get("schema") != "dreamco.web_learning_curriculum.v1":
        raise ValueError("unsupported curriculum schema")
    rows = data["modules"]
    if [(r["id"], r["metric"], r["threshold_percent"]) for r in rows] != [
        ("WEB-101", "entity_triple_precision", 92),
        ("WEB-102", "solution_accuracy", 88),
        ("WEB-103", "pairwise_order_accuracy", 90),
    ]:
        raise ValueError("unexpected web-learning assessment contract")
    for row in rows:
        if (
            row.get("content_status") != "authored_review_required"
            or row.get("learner_visible") is not False
            or row.get("review_status") != "review_required"
            or row.get("training_eligibility")
            != "blocked_pending_rights_and_dataset_approval"
            or row.get("rights_mode")
            != "original_synthetic_candidate_no_external_training_rights"
        ):
            raise ValueError("curriculum cannot approve its own rights or training")
    return rows


def _tokens(value: Any) -> list[str]:
    if (
        not isinstance(value, list)
        or not 1 <= len(value) <= 100
        or any(not isinstance(x, str) or not x or len(x) > 256 for x in value)
    ):
        raise ValueError("expected bounded nonempty string list")
    if len(set(value)) != len(value):
        raise ValueError("duplicate answers")
    return value


def _score(metric: str, expected: Any, answer: Any) -> Fraction:
    if metric == "entity_triple_precision":

        def triples(value: Any) -> set[tuple[str, ...]]:
            if not isinstance(value, list) or not 1 <= len(value) <= 100:
                raise ValueError("expected bounded nonempty triples")
            result = set()
            for row in value:
                if (
                    not isinstance(row, list)
                    or len(row) != 3
                    or any(not isinstance(x, str) or not x or len(x) > 256 for x in row)
                ):
                    raise ValueError("invalid entity triple")
                result.add(tuple(row))
            if len(result) != len(value):
                raise ValueError("duplicate triples")
            return result

        gold, actual = triples(expected), triples(answer)
        # Require full reference coverage in addition to precision; abstaining on
        # all but one easy fact must not pass a mastery threshold.
        if not gold <= actual:
            return Fraction(0)
        return Fraction(len(gold & actual), len(actual))
    if metric == "solution_accuracy":
        gold, actual = _tokens(expected), _tokens(answer)
        if len(gold) != len(actual):
            return Fraction(0)
        return Fraction(
            sum(a == b for a, b in zip(gold, actual, strict=True)), len(gold)
        )
    if metric == "pairwise_order_accuracy":
        gold, actual = _tokens(expected), _tokens(answer)
        if len(gold) < 2 or set(gold) != set(actual):
            return Fraction(0)
        positions = {step: i for i, step in enumerate(actual)}
        return Fraction(
            sum(
                positions[a] < positions[b]
                for i, a in enumerate(gold)
                for b in gold[i + 1 :]
            ),
            len(gold) * (len(gold) - 1) // 2,
        )
    raise ValueError("unknown metric")


def grade_example(module_id: str, example_id: str, answer: Any) -> dict[str, Any]:
    module = next((row for row in modules() if row["id"] == module_id), None)
    if module is None:
        raise ValueError("unknown module")
    example = next((row for row in module["examples"] if row["id"] == example_id), None)
    if example is None:
        raise ValueError("unknown example")
    score = _score(module["metric"], example["expected"], answer)
    return {
        "module_id": module_id,
        "example_id": example_id,
        "module_sha256": digest(module),
        "score_numerator": score.numerator,
        "score_denominator": score.denominator,
        "threshold_percent": module["threshold_percent"],
        "fixture_passed": score * 100 >= module["threshold_percent"],
        "evidence_scope": "public_synthetic_practice_not_independent_holdout",
        "mastery_awarded": False,
        "training_started": False,
    }


def export_jsonl() -> str:
    return "".join(
        canonical(
            {
                "schema": "dreamco.web_learning_module.v1",
                "module": row,
                "module_sha256": digest(row),
                "training_eligible": False,
                "review_status": "original_candidate_requires_owner_review",
                "mastery_awarded": False,
                "external_records_used": 0,
            }
        ).decode()
        + "\n"
        for row in modules()
    )


def public_summary() -> list[dict[str, Any]]:
    return [
        {
            "id": row["id"],
            "title": row["title"],
            "threshold_percent": row["threshold_percent"],
            "metric": row["metric"],
            "module_sha256": digest(row),
            "practice_examples": len(row["examples"]),
            "verified_mastery": None,
            "authorized_external_rows": None,
            "training_started": False,
        }
        for row in modules()
    ]


def review_training_candidate(
    module_id: str,
    receipt: dict[str, Any],
    *,
    trusted_review_verifier: Callable[[dict[str, Any]], bool] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Preflight only: independently reviewed receipt for a future gate submission."""
    blocked = {
        "status": "BLOCKED_REVIEW_OR_RIGHTS",
        "training_candidate_accepted": False,
        "training_started": False,
        "optimizer_authorized": False,
    }
    try:
        module = next(row for row in modules() if row["id"] == module_id)
        if not isinstance(receipt, dict) or len(canonical(receipt)) > 32_768:
            return blocked
        # Snapshot input before trusted verification; never export source or review prose.
        payload = json.loads(canonical(receipt))
        claimed = payload.pop("receipt_sha256")
        encoded = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode("ascii")
        if (
            not isinstance(claimed, str)
            or hashlib.sha256(encoded).hexdigest() != claimed
        ):
            return blocked
        for key in ("source_sha256", "rights_manifest_sha256", "review_sha256"):
            if not isinstance(payload.get(key), str) or not re.fullmatch(
                r"[0-9a-f]{64}", payload[key]
            ):
                return blocked
        rights = payload["rights"]
        expiration = datetime.fromisoformat(rights["expires_at"])
        if (
            payload.get("schema") != "dreamco.authorized_web_review.v1"
            or payload.get("provider") != module["provider"]
            or payload.get("split") != "train"
            or payload.get("training_candidate_eligible") is not True
            or payload.get("raw_content_exported") is not False
            or payload.get("production_ready") is not False
            or rights.get("rights_reviewed") is not True
            or rights.get("training_consent") is not True
            or rights.get("permitted_uses") != ["local_review", "training_candidate"]
            or expiration.tzinfo is None
            or expiration <= (now or datetime.now(UTC))
            or payload.get("overlap", {}).get("shared_fivegrams") != 0
            or payload.get("overlap", {}).get("ownership_proof") is not False
            or trusted_review_verifier is None
        ):
            return blocked
        # This callback must be supplied by the trusted host, never a user request.
        payload["receipt_sha256"] = claimed
        if trusted_review_verifier(payload) is not True:
            return blocked
        return {
            "status": "REVIEWED_CANDIDATE_PENDING_CANONICAL_TRAINING_GATE",
            "module_id": module_id,
            "module_sha256": digest(module),
            "receipt_sha256": claimed,
            "training_candidate_accepted": True,
            "training_started": False,
            "optimizer_authorized": False,
            "required_next_gate": "buddy.training.training_gate.TrainingReadinessGate",
        }
    except Exception:  # noqa: BLE001
        return blocked


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grade", nargs=2, metavar=("MODULE", "EXAMPLE"))
    parser.add_argument("--answer-json")
    args = parser.parse_args()
    if args.grade:
        if args.answer_json is None:
            parser.error("--answer-json required for grading")
        print(
            json.dumps(
                grade_example(*args.grade, json.loads(args.answer_json)), indent=2
            )
        )
    else:
        print(export_jsonl(), end="")


if __name__ == "__main__":
    main()
