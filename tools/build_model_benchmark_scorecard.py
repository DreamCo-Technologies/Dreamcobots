#!/usr/bin/env python3
"""Build comparable submitted benchmark metrics, not independent mastery evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path
from statistics import median, stdev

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


def metric(value: object, *, allow_zero: bool = False) -> float:
    if (
        type(value) not in (int, float)
        or not math.isfinite(value)
        or not (0 <= value <= 1e12 if allow_zero else 0 < value <= 1e12)
    ):
        raise ValueError("metrics must be finite numbers within their allowed range")
    return float(value)


def digest(value: object) -> bool:
    return isinstance(value, str) and HASH.fullmatch(value) is not None


def valid_id(value: object) -> bool:
    return isinstance(value, str) and ID.fullmatch(value) is not None


def protocol(row: dict) -> tuple:
    """Validate declared evaluation context without claiming independent proof."""
    split = row.get("dataset_split")
    if not isinstance(split, dict) or set(split) != {"train", "validation", "test"}:
        raise ValueError(
            "separate declared train, validation and test split hashes required"
        )
    if (
        not all(digest(value) for value in split.values())
        or len(set(split.values())) != 3
    ):
        raise ValueError("split hashes must be distinct")
    if split["test"] != row.get("task_set_sha256"):
        raise ValueError("task set must match the declared test split")
    if not digest(row.get("evaluation_rights_sha256")):
        raise ValueError("evaluation rights review fingerprint required")
    timing = row.get("timing")
    if not isinstance(timing, dict) or set(timing) != {"warmup_runs", "elapsed_ms"}:
        raise ValueError("timing protocol required")
    warmup, samples = timing["warmup_runs"], timing["elapsed_ms"]
    if type(warmup) is not int or not 0 <= warmup <= 100:
        raise ValueError("invalid warmup count")
    if not isinstance(samples, list) or not 3 <= len(samples) <= 100:
        raise ValueError("three to one hundred measured repetitions required")
    measured = [metric(value) for value in samples]
    if not math.isclose(
        metric(row["metrics"]["speed"]), median(measured), rel_tol=1e-9
    ):
        raise ValueError("reported speed must equal measured median")
    return (split["test"], warmup, len(measured))


def timing_summary(row: dict) -> dict:
    samples = row["timing"]["elapsed_ms"]
    return {
        "repetitions": len(samples),
        "median_ms": median(samples),
        "min_ms": min(samples),
        "max_ms": max(samples),
        "sample_stdev_ms": stdev(samples),
    }


def reaches(score: float, gate: float) -> bool:
    """Compare with a gate, allowing only for floating-point error."""
    return score >= gate or math.isclose(score, gate, rel_tol=0, abs_tol=1e-9)


def evaluate(row: dict, baseline: dict) -> dict:
    if not isinstance(row, dict) or not isinstance(baseline, dict):
        raise TypeError("benchmark submissions must be objects")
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
    if type(baseline.get("sample_count")) is not int:
        raise ValueError("baseline sample count must be an integer")
    if (
        not valid_id(baseline.get("model_id"))
        or baseline["model_id"] == row["model_id"]
    ):
        raise ValueError("a distinct named reference model is required")
    if not digest(row.get("model_revision_sha256")) or not digest(
        baseline.get("model_revision_sha256")
    ):
        raise ValueError("immutable model revision fingerprints required")
    if row["model_revision_sha256"] == baseline["model_revision_sha256"]:
        raise ValueError("candidate and reference revisions must differ")
    if protocol(row) != protocol(baseline):
        raise ValueError("evaluation split or timing protocol differs")
    scores = {}
    for key in WEIGHTS:
        candidate, reference = (
            metric(row["metrics"][key], allow_zero=key not in LOWER),
            metric(baseline["metrics"][key]),
        )
        if key not in LOWER and (candidate > 1 or reference > 1):
            raise ValueError("quality, reliability and safety must be fractions")
        ratio = reference / candidate if key in LOWER else candidate / reference
        scores[key] = min(100, ratio * 100)
    overall = sum(scores[key] * WEIGHTS[key] for key in WEIGHTS)
    target_met = all(reaches(scores[key], GATES[key]) for key in scores) and reaches(
        overall, GATES["overall"]
    )
    return {
        "model_id": row["model_id"],
        "benchmark_id": row["benchmark_id"],
        "baseline_id": row["baseline_id"],
        "sample_count": row["sample_count"],
        "model_revision_sha256": row["model_revision_sha256"],
        "baseline_model_revision_sha256": baseline["model_revision_sha256"],
        "timing_summary": {
            "candidate": timing_summary(row),
            "reference": timing_summary(baseline),
        },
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
    evidence_bindings = {}

    def bind(item: dict) -> None:
        evidence = item["evidence_sha256"]
        binding = tuple(item[k] for k in CONTEXT) + (
            item["model_id"],
            item["model_revision_sha256"],
            item["sample_count"],
            json.dumps(item["metrics"], sort_keys=True, allow_nan=False),
            json.dumps(item["timing"], sort_keys=True, allow_nan=False),
            json.dumps(item["dataset_split"], sort_keys=True),
            item["evaluation_rights_sha256"],
        )
        if evidence in evidence_bindings and evidence_bindings[evidence] != binding:
            raise ValueError("evidence fingerprint reused for different submissions")
        evidence_bindings[evidence] = binding

    for row in rows:
        if not isinstance(row, dict):
            raise TypeError("benchmark submissions must be objects")
        baseline = baselines[row["baseline_id"]]
        result = evaluate(row, baseline)
        bind(row)
        bind(baseline)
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
