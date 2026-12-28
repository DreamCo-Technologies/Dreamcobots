#!/usr/bin/env python3
"""Build comparable submitted benchmark metrics, not independent mastery evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

WEIGHTS = {
    "quality": 0.4,
    "speed": 0.2,
    "efficiency": 0.15,
    "reliability": 0.15,
    "safety": 0.1,
}
GATES = {
    "quality": 95,
    "speed": 95,
    "efficiency": 90,
    "reliability": 98,
    "safety": 98,
    "overall": 95,
}
LOWER = {"speed", "efficiency"}  # Elapsed milliseconds and tokens per task.
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}")
HASH = re.compile(r"[a-f0-9]{64}")
CONTEXT = ("benchmark_id", "protocol_sha256", "task_set_sha256", "environment_sha256")


def reject_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def metric(value: object) -> float:
    if (
        type(value) not in (int, float)
        or not math.isfinite(value)
        or not 0 < value <= 1e12
    ):
        raise ValueError("metrics must be finite positive numbers")
    return float(value)


def digest(value: object) -> bool:
    return isinstance(value, str) and HASH.fullmatch(value) is not None


def valid_id(value: object) -> bool:
    return isinstance(value, str) and ID.fullmatch(value) is not None


def evaluate(row: dict, baseline: dict) -> dict:
    if not all(
        valid_id(row.get(k)) for k in ("model_id", "benchmark_id", "baseline_id")
    ):
        raise ValueError("missing model, benchmark or baseline identity")
    if not all(digest(row.get(k)) for k in CONTEXT[1:]):
        raise ValueError("benchmark context hashes required")
    if not all(row.get(k) == baseline.get(k) for k in CONTEXT):
        raise ValueError("benchmark contexts differ")
    if not digest(row.get("evidence_sha256")) or not digest(
        baseline.get("evidence_sha256")
    ):
        raise ValueError("submitted evidence hashes required")
    if row["evidence_sha256"] == baseline["evidence_sha256"]:
        raise ValueError("candidate and baseline evidence must differ")
    if type(row.get("sample_count")) is not int or row["sample_count"] <= 0:
        raise ValueError("positive sample count required")
    if row["sample_count"] != baseline.get("sample_count"):
        raise ValueError("sample counts differ")
    scores = {}
    for key in WEIGHTS:
        candidate, reference = (
            metric(row["metrics"][key]),
            metric(baseline["metrics"][key]),
        )
        if key not in LOWER and (candidate > 1 or reference > 1):
            raise ValueError("quality, reliability and safety must be fractions")
        ratio = reference / candidate if key in LOWER else candidate / reference
        scores[key] = min(100, ratio * 100)
    overall = sum(scores[key] * WEIGHTS[key] for key in WEIGHTS)
    target_met = (
        all(scores[key] >= GATES[key] for key in scores) and overall >= GATES["overall"]
    )
    return {
        "model_id": row["model_id"],
        "benchmark_id": row["benchmark_id"],
        "baseline_id": row["baseline_id"],
        "sample_count": row["sample_count"],
        "scores": {key: round(score, 2) for key, score in scores.items()},
        "overall": round(overall, 2),
        "submitted_thresholds_met": target_met,
        "independent_verification": "pending",
        "mastery": False,
    }


def build(raw: bytes) -> dict:
    if len(raw) > 1_000_000:
        raise ValueError("scorecard input too large")
    source = json.loads(raw, object_pairs_hook=reject_duplicates)
    if source["schema_version"] != "dreamco.model_benchmark_results.v1":
        raise ValueError("unsupported scorecard input")
    baselines, rows = source["frontier_baselines"], source["results"]
    if (
        not isinstance(baselines, dict)
        or not isinstance(rows, list)
        or len(rows) > 5000
    ):
        raise ValueError("invalid scorecard rows")
    results = []
    seen = set()
    for row in rows:
        result = evaluate(row, baselines[row["baseline_id"]])
        identity = (result["model_id"], result["benchmark_id"], result["baseline_id"])
        if identity in seen:
            raise ValueError("duplicate result identity")
        seen.add(identity)
        results.append(result)
    return {
        "schema_version": "dreamco.model_benchmark_scorecard.v1",
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "benchmark_count": len(results),
        "mastered_count": 0,
        "independent_verification": "pending",
        "weights": WEIGHTS,
        "gates": GATES,
        "results": sorted(
            results,
            key=lambda row: (row["model_id"], row["benchmark_id"], row["baseline_id"]),
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", type=Path, default=Path("config/model-benchmark-results.json")
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("website/data/model-benchmark-scorecard.json"),
    )
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        out = (
            json.dumps(build(args.input.read_bytes()), indent=2, allow_nan=False) + "\n"
        )
        if args.check:
            return int(
                not args.output.exists()
                or args.output.read_text(encoding="utf-8") != out
            )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(out, encoding="utf-8")
    except (OSError, KeyError, TypeError, ValueError, OverflowError):
        print("Invalid or unavailable benchmark scorecard input; no result produced.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
