#!/usr/bin/env python3
"""Deterministic failure-priority planner; never trains or promotes models."""
from __future__ import annotations
import argparse, json, math
from pathlib import Path
from typing import Any, Mapping

WEIGHTS = {"severity": 0.35, "recurrence": 0.25, "dependency": 0.25, "mastery_gap": 0.15}

def _identity(item: Mapping[str, Any]) -> str:
    scope = item.get("scope")
    if scope == "masterbot":
        value = item.get("masterbot_id")
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ValueError("masterbot queue item requires a positive integer masterbot_id")
        return f"masterbot:{value}"
    if scope == "domain_division":
        value = item.get("domain_id")
        if not isinstance(value, str) or not value.strip():
            raise ValueError("domain queue item requires a non-empty domain_id")
        return f"domain_division:{value}"
    raise ValueError(f"unsupported queue scope: {scope!r}")

def _number(value: Any, name: str, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric")
    number = float(value)
    if not math.isfinite(number) or not low <= number <= high:
        raise ValueError(f"{name} must be between {low} and {high}")
    return number

def build_priority_queue(training_queue: Mapping[str, Any],
                         failure_events: list[Mapping[str, Any]] | None = None,
                         dependency_impact: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Rank a benchmark queue using validated, explainable evidence."""
    if not isinstance(training_queue, Mapping) or not isinstance(training_queue.get("queue"), list):
        raise ValueError("training_queue.queue must be a list")
    events, impacts = failure_events or [], dependency_impact or {}
    if not isinstance(events, list) or not isinstance(impacts, Mapping):
        raise ValueError("failure_events and dependency_impact have invalid shapes")
    aggregated: dict[str, dict[str, float]] = {}
    for event in events:
        if not isinstance(event, Mapping):
            raise ValueError("each failure event must be an object")
        key = _identity(event)
        severity = _number(event.get("severity", 1), "severity", 1, 5)
        recurrence = _number(event.get("recurrence_count", 0), "recurrence_count", 0, 1000)
        failed = _number(event.get("failed_count", 0), "failed_count", 0, 1000)
        row = aggregated.setdefault(key, {"severity": 0.0, "recurrence": 0.0, "failed": 0.0})
        row["severity"] = max(row["severity"], severity)
        row["recurrence"] += recurrence
        row["failed"] += failed
    ranked, seen = [], set()
    for item in training_queue["queue"]:
        if not isinstance(item, Mapping):
            raise ValueError("each training queue item must be an object")
        key = _identity(item)
        if key in seen:
            raise ValueError(f"duplicate queue identity: {key}")
        seen.add(key)
        event = aggregated.get(key, {"severity": 0.0, "recurrence": 0.0, "failed": 0.0})
        severity_score = event["severity"] / 5.0
        recurrence_score = min(event["recurrence"], 1000.0) / 1000.0
        dependents = _number(impacts.get(key, 0), "dependency impact", 0, 1000)
        dependency_score = dependents / 1000.0
        score, target = item.get("score"), item.get("target")
        if score is None or target is None:
            gap_score, measurement_state = 0.0, "UNMEASURED"
        else:
            score = _number(score, "score", 0, 100)
            target = _number(target, "target", 0, 100)
            gap_score = max(0.0, min(1.0, (target - score) / max(target, 1.0)))
            measurement_state = "MEASURED"
        components = {"severity": round(severity_score, 6),
                      "recurrence": round(recurrence_score, 6),
                      "dependency": round(dependency_score, 6),
                      "mastery_gap": round(gap_score, 6)}
        priority = round(100 * sum(WEIGHTS[k] * v for k, v in components.items()), 4)
        ranked.append({**dict(item), "identity_key": key, "priority_score": priority,
                       "priority_components": components, "measurement_state": measurement_state,
                       "failure_evidence": {"severity": event["severity"],
                           "recurrence_count": min(event["recurrence"], 1000.0),
                           "failed_count": min(event["failed"], 1000.0)},
                       "downstream_dependency_count": int(dependents)})
    ranked.sort(key=lambda row: (-row["priority_score"], row["identity_key"],
                                 str(row.get("benchmark") or "")))
    for rank, row in enumerate(ranked, 1):
        row["priority_rank"] = rank
    return {"schema": "dreamco.evidence_priority_queue.v1", "observation_window_hours": 24,
            "weights": WEIGHTS, "queue": ranked,
            "summary": {"items": len(ranked),
                "items_with_failure_evidence": sum(bool(r["failure_evidence"]["failed_count"]) for r in ranked),
                "unmeasured_items": sum(r["measurement_state"] == "UNMEASURED" for r in ranked),
                "masterbot_items": sum(r.get("scope") == "masterbot" for r in ranked),
                "domain_division_items": sum(r.get("scope") == "domain_division" for r in ranked)},
            "execution_policy": "PLAN_ONLY_NO_MODEL_UPDATE_NO_CHECKPOINT_PROMOTION",
            "holdout_policy": "sealed holdouts are evaluation-only and must never enter replay or training inputs"}

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--queue", required=True)
    parser.add_argument("--failures")
    parser.add_argument("--dependencies")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    queue = json.loads(Path(args.queue).read_text(encoding="utf-8"))
    failures = json.loads(Path(args.failures).read_text(encoding="utf-8")) if args.failures else []
    dependencies = json.loads(Path(args.dependencies).read_text(encoding="utf-8")) if args.dependencies else {}
    result = build_priority_queue(queue, failures, dependencies)
    Path(args.out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))

if __name__ == "__main__":
    main()
