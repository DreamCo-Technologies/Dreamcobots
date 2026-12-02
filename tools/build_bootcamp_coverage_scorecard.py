#!/usr/bin/env python3
"""Build a four-category Bootcamp scorecard from hash-verified evidence events.

The producer verifies artifact bytes and event/artifact agreement. A trusted
upstream reviewer remains responsible for the truth of reviewer attestations.
"""
from __future__ import annotations

import argparse
import hashlib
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
    tasks: dict[tuple[str, str], set[str]] = defaultdict(set)
    approved_rights: set[tuple[str, str]] = set()
    for event in events:
        task_key = (event["category"], event["task_id"])
        tasks.setdefault(task_key, set())
        if event["verified"]:
            tasks[task_key].update(event["evidence_types"])
            if event["rights_approved"] and "rights_evidence" in event["evidence_types"]:
                approved_rights.add(task_key)
    task_ids = set(tasks)
    complete = {
        task_key for task_key, evidence in tasks.items()
        if REQUIRED_FOR_COVERAGE.issubset(evidence) and task_key in approved_rights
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


def _verified_event(event: Any, line_number: int, root: Path) -> dict[str, Any]:
    if not isinstance(event, dict):
        raise ValueError(f"Coverage event on line {line_number} must be an object")
    required = {
        "category", "task_id", "evidence_types", "rights_approved", "verified",
        "source_revision", "evidence_ref", "evidence_sha256",
    }
    if not required.issubset(event):
        raise ValueError(f"Coverage event on line {line_number} is missing required fields")
    if event["category"] not in CATEGORIES:
        raise ValueError(f"Unknown coverage category on line {line_number}")
    if not isinstance(event["task_id"], str) or not event["task_id"].strip():
        raise ValueError(f"Coverage event on line {line_number} has an empty task_id")
    if not isinstance(event["evidence_types"], list) or any(
        not isinstance(item, str) or item not in REQUIRED_FOR_COVERAGE for item in event["evidence_types"]
    ):
        raise ValueError(f"Coverage event on line {line_number} has invalid evidence_types")
    if type(event["verified"]) is not bool or type(event["rights_approved"]) is not bool:
        raise ValueError(f"Coverage event on line {line_number} requires boolean review states")
    for field in ("source_revision", "evidence_ref", "evidence_sha256"):
        if not isinstance(event[field], str) or not event[field].strip():
            raise ValueError(f"Coverage event on line {line_number} requires {field}")
    if len(event["evidence_sha256"]) != 64 or any(c not in "0123456789abcdef" for c in event["evidence_sha256"]):
        raise ValueError(f"Coverage event on line {line_number} has invalid evidence_sha256")
    if event["rights_approved"]:
        for field in ("reviewer_id", "reviewed_at", "approval_ref"):
            if not isinstance(event.get(field), str) or not event[field].strip():
                raise ValueError(f"Rights-approved event on line {line_number} requires {field}")

    root_resolved = root.resolve()
    artifact_path = (root_resolved / event["evidence_ref"]).resolve()
    try:
        artifact_path.relative_to(root_resolved)
    except ValueError as exc:
        raise PermissionError(f"Evidence path escapes repository root on line {line_number}") from exc
    if not artifact_path.is_file():
        raise FileNotFoundError(f"Evidence artifact missing on line {line_number}: {event['evidence_ref']}")
    digest = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
    if digest != event["evidence_sha256"]:
        raise ValueError(f"Evidence SHA-256 mismatch on line {line_number}")
    try:
        artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Evidence artifact must be valid JSON on line {line_number}") from exc
    if not isinstance(artifact, dict):
        raise ValueError(f"Evidence artifact must be a JSON object on line {line_number}")
    for field in ("category", "task_id", "evidence_types", "rights_approved", "verified", "source_revision"):
        if artifact.get(field) != event[field]:
            raise ValueError(f"Evidence artifact {field} does not match event on line {line_number}")
    return event


def build_scorecard(events_path: Path, root: Path | None = None) -> dict[str, Any]:
    repository_root = (root or Path.cwd()).resolve()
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
            verified = _verified_event(event, line_number, repository_root)
            grouped[verified["category"]].append(verified)
            revisions[verified["category"]].add(verified["source_revision"])

    categories = {category: _summary(items) for category, items in grouped.items()}
    all_events = [event for items in grouped.values() for event in items]
    return {
        "schema": "DREAMCO-BOOTCAMP-COVERAGE-v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_revisions": {key: ",".join(sorted(value)) for key, value in sorted(revisions.items())},
        "categories": categories,
        "overall": _summary(all_events),
        "limitations": [
            "Only hash-verified evidence artifacts matching their event records are counted.",
            "Reviewer identity and approval authority must be authenticated by the upstream governance system.",
            "Missing evidence means not_measured, not zero coverage.",
            "A hash proves integrity, not authorship, legal ownership, or professional competence.",
            "Coverage is not a learner mastery or model training score.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build DreamCo's four-category Bootcamp coverage scorecard.")
    parser.add_argument("--events", type=Path, default=Path("reports/bootcamp-coverage-events.jsonl"))
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, default=Path("reports/BOOTCAMP_COVERAGE_SCORECARD.json"))
    args = parser.parse_args()
    scorecard = build_scorecard(args.events, args.root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(scorecard, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "overall": scorecard["overall"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
