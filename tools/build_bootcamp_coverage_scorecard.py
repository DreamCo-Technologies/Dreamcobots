#!/usr/bin/env python3
"""Build a truthful four-category Bootcamp coverage scorecard from evidence events.

Events are JSON Lines. Missing inputs produce NOT_MEASURED/null coverage, never
an invented zero-percent or complete score. Only verified evidence is counted.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CATEGORIES = ("software", "ai", "human", "robot")
REQUIRED_FOR_COVERAGE = {
    "playbook", "capability_contract", "sandbox", "target_benchmark",
    "holdout_benchmark", "regression_benchmark", "rights_evidence",
}
COUNTS = {
    "playbook": "playbook_count",
    "capability_contract": "capability_contract_count",
    "sandbox": "sandbox_count",
    "target_benchmark": "target_benchmark_count",
    "holdout_benchmark": "holdout_benchmark_count",
    "regression_benchmark": "regression_benchmark_count",
}


def _summary(events: list[dict[str, Any]]) -> dict[str, Any]:
    tasks: dict[str, set[str]] = defaultdict(set)
    approved_rights: set[str] = set()
    for event in events:
        if not event.get("verified"):
            continue
        task_id = event["task_id"]
        tasks[task_id].update(event["evidence_types"])
        if event.get("rights_approved") and "rights_evidence" in event["evidence_types"]:
            approved_rights.add(task_id)

    task_ids = set(tasks)
    complete = {
        task_id for task_id, evidence in tasks.items()
        if REQUIRED_FOR_COVERAGE.issubset(evidence) and task_id in approved_rights
    }
    summary: dict[str, Any] = {
        "task_count": len(task_ids),
        "rights_reviewed_count": len(approved_rights),
        "coverage_percent": round(100 * len(complete) / len(task_ids), 2) if task_ids else None,
        "measurement_status": "not_measured" if not task_ids else (
            "measured" if len(complete) == len(task_ids) else "partial"
        ),
    }
    for evidence_type, field in COUNTS.items():
        summary[field] = sum(evidence_type in evidence for evidence in tasks.values())
    return summary


def build_scorecard(events_path: Path) -> dict[str, Any]:
    grouped: dict[str, list[dict[str, Any]]] = {category: [] for category in CATEGORIES}
    revisions: dict[str, set[str]] = defaultdict(set)
    if events_path.exists():
        for line_number, raw in enumerate(events_path.read_text(encoding="utf-8").splitlines(), 1):
            if not raw.strip():
                continue
            try:
                event = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid coverage event JSON on line {line_number}") from exc
            if not isinstance(event, dict):
                raise ValueError(f"Coverage event on line {line_number} must be an object")
            category = event.get("category")
            if category not in grouped:
                raise ValueError(f"Unknown coverage category on line {line_number}: {category!r}")
            required = {"task_id", "evidence_types", "rights_approved", "verified", "source_revision", "evidence_ref"}
            if not required.issubset(event):
                raise ValueError(f"Coverage event on line {line_number} is missing required fields")
            if not isinstance(event["task_id"], str) or not event["task_id"].strip():
                raise ValueError(f"Coverage event on line {line_number} has an empty task_id")
            if not isinstance(event["evidence_types"], list):
                raise ValueError(f"Coverage event on line {line_number} evidence_types must be a list")
            allowed = REQUIRED_FOR_COVERAGE
            if any(item not in allowed for item in event["evidence_types"]):
                raise ValueError(f"Coverage event on line {line_number} has an unknown evidence type")
            if type(event["verified"]) is not bool or type(event["rights_approved"]) is not bool:
                raise ValueError(f"Coverage event on line {line_number} requires boolean review states")
            grouped[category].append(event)
            revisions[category].add(str(event["source_revision"]))

    categories = {category: _summary(items) for category, items in grouped.items()}
    all_events = [event for items in grouped.values() for event in items]
    return {
        "schema": "DREAMCO-BOOTCAMP-COVERAGE-v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_revisions": {key: ",".join(sorted(value)) for key, value in sorted(revisions.items())},
        "categories": categories,
        "overall": _summary(all_events),
        "limitations": [
            "Only verified, explicitly referenced evidence events are counted.",
            "A missing evidence file means not_measured, not zero coverage.",
            "A hash proves integrity, not authorship, legal ownership, or professional competence.",
            "Coverage is not a learner mastery or model training score.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build DreamCo's four-category Bootcamp coverage scorecard.")
    parser.add_argument("--events", type=Path, default=Path("reports/bootcamp-coverage-events.jsonl"))
    parser.add_argument("--output", type=Path, default=Path("reports/BOOTCAMP_COVERAGE_SCORECARD.json"))
    args = parser.parse_args()
    scorecard = build_scorecard(args.events)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(scorecard, indent=2, ensure_ascii=False) + "\\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "overall": scorecard["overall"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
