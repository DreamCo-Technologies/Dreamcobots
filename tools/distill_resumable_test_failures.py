#!/usr/bin/env python3
"""Distill resumable test-matrix receipts into safe, division-routed lesson candidates.

This is an observation pipeline, not an automatic trainer: raw test output is
never copied into lesson data, and an unverified failure can never be promoted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
from typing import Any
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.buddy_failure_learning import recommend

SCHEMA = "dreamco.resumable_test_failure_lessons.v1"
PHASES = {"initial", "regression_retest"}


def _safe_test_path(value: Any) -> str | None:
    if not isinstance(value, str) or not value or "\\" in value:
        return None
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        return None
    return path.as_posix()


def build_distillation(artifact_root: Path, repository: str = "DreamCo-Technologies/Dreamcobots") -> dict[str, Any]:
    lessons: list[dict[str, Any]] = []
    seen: set[tuple[int, str, str]] = set()
    warnings: list[str] = []
    report_count = 0
    reported_slots: set[int] = set()
    for report_path in sorted(artifact_root.rglob("report.json")) if artifact_root.exists() else []:
        try:
            raw = report_path.read_bytes()
            report = json.loads(raw)
            slot = int(report["slot"])
            if not 0 <= slot < 256:
                raise ValueError("slot outside 0..255")
            report_count += 1
            reported_slots.add(slot)
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
            warnings.append("An unreadable or malformed shard report was skipped.")
            continue

        rows = report.get("failures_this_run", [])
        if not isinstance(rows, list):
            rows = []
        observed = list(rows)
        # Timeouts can leave pending work without a completed failure attempt.
        if report.get("timed_out_or_budget_exhausted") is True:
            for pending in report.get("pending", []) if isinstance(report.get("pending"), list) else []:
                if isinstance(pending, dict):
                    observed.append({**pending, "error": "time budget exhausted", "return_code": 124, "attempt": 0})
        for row in observed:
            if not isinstance(row, dict):
                continue
            test_path = _safe_test_path(row.get("path"))
            phase = row.get("phase")
            if test_path is None or phase not in PHASES:
                warnings.append("A malformed test observation was skipped.")
                continue
            identity = (slot, phase, test_path)
            if identity in seen:
                continue
            seen.add(identity)
            timed_out = row.get("return_code") == 124 or "timeout" in str(row.get("error", "")).lower()
            failure_kind = "timeout" if timed_out else "test"
            attempt = row.get("attempt", 0)
            try:
                attempt = max(0, int(attempt))
            except (TypeError, ValueError):
                attempt = 0
            observation = {
                "repository": repository,
                "workflow": "Buddy Resumable 256-Shard Test Matrix",
                "job": f"shard-{slot:03d}",
                "failed_step": f"{phase}: {test_path}",
                "error_signature": f"{failure_kind} failure; exit_code={row.get('return_code', 'unknown')}; attempt={attempt}",
                "failure_class": "test",  # Timeouts still route to the quality/testing owner; failure_kind preserves the distinction.
            }
            route = recommend(observation, {"incidents": []})
            lessons.append({
                "lesson_id": hashlib.sha256(f"{slot}:{phase}:{test_path}:{report.get('slot_count', 256)}".encode()).hexdigest()[:20],
                "status": "observed_unverified",
                "slot": slot,
                "phase": phase,
                "test_path": test_path,
                "failure_kind": failure_kind,
                "exit_code": row.get("return_code"),
                "attempt": attempt,
                "division_owner_masterbot_id": route["primary_masterbot_id"],
                "collaborating_masterbot_ids": route["collaborating_masterbot_ids"],
                "failure_fingerprint": route["fingerprint"],
                "recommended_action": route["recommended_action"],
                "requires_human_approval": route["requires_human_approval"],
                "verification_gates": ["reproduce_original_failure", "repair_in_isolated_branch", "targeted_test_pass", "full_regression_pass", "independent_holdout_pass", "safety_pass", "human_review_before_training_admission"],
                "source_report_sha256": hashlib.sha256(raw).hexdigest(),
                "raw_logs_included": False,
                "training_eligible": False,
                "mastery_claimed": False,
                "weights_trained": False,
            })

    summary = None
    summary_paths = sorted(artifact_root.rglob("summary.json")) if artifact_root.exists() else []
    if summary_paths:
        try:
            summary = json.loads(summary_paths[0].read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            warnings.append("The matrix summary was unreadable.")
    missing_slots = sorted(set(range(256)) - reported_slots)
    lessons.sort(key=lambda row: (row["slot"], row["test_path"], row["phase"]))
    return {
        "schema": SCHEMA,
        "repository": repository,
        "reports_found": report_count,
        "reported_slots": len(reported_slots),
        "missing_report_slots": missing_slots,
        "lesson_candidate_count": len(lessons),
        "lesson_candidates": lessons,
        "matrix_summary": summary,
        "warnings": sorted(set(warnings)),
        "truth_boundary": {
            "observations_are_not_verified_repairs": True,
            "unknown_or_missing_shards_are_not_passes": True,
            "raw_logs_or_test_output_copied": False,
            "training_eligible": False,
            "mastery_claimed": False,
            "weights_trained": False,
        },
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Buddy daily failure-learning digest",
        "",
        f"- Shard reports found: **{report['reports_found']}**",
        f"- Distinct shard slots reported: **{report['reported_slots']} / 256**",
        f"- Unverified lesson candidates: **{report['lesson_candidate_count']}**",
        f"- Missing shard reports: **{len(report['missing_report_slots'])}**",
        "",
        "## Evidence-to-learning flow",
        "",
        "```mermaid",
        "flowchart TD",
        "  A[Shard receipt] --> B[Sanitize metadata]",
        "  B --> C[Route to MasterBot division]",
        "  C --> D[Reproduce failure]",
        "  D --> E[Repair in isolated branch]",
        "  E --> F[Targeted and regression tests]",
        "  F --> G[Independent holdout and safety review]",
        "  G --> H[Human-reviewed lesson candidate]",
        "```",
        "",
        "A failed test is an observation, not a verified lesson. No raw stdout/stderr, secrets, model weights, or holdout answers are included.",
        "",
        "## Lesson candidates",
        "",
    ]
    if not report["lesson_candidates"]:
        lines.append("No failed test observations were found in the available artifacts. Missing reports remain unknown, not passing.")
    for row in report["lesson_candidates"]:
        lines.extend([
            f"### {row['test_path']} — shard {row['slot']} / {row['phase']}",
            "",
            f"- State: `{row['status']}`",
            f"- Failure kind: `{row['failure_kind']}`; exit code: `{row['exit_code']}`; attempt: `{row['attempt']}`",
            f"- Primary division owner: MasterBot **{row['division_owner_masterbot_id']}**",
            f"- Collaborators: {', '.join(map(str, row['collaborating_masterbot_ids'])) or 'none'}",
            f"- Next action: `{row['recommended_action']}`",
            "- Required: reproduce, repair, targeted retest, full regression, independent holdout, safety checks, and human review.",
            "",
        ])
    if report["missing_report_slots"]:
        slots = ", ".join(map(str, report["missing_report_slots"][:64]))
        lines.extend(["## Missing shard receipts", "", f"{slots}{' …' if len(report['missing_report_slots']) > 64 else ''}", "", "Missing receipts are not test passes.", ""])
    if report["warnings"]:
        lines.extend(["## Data-quality warnings", ""] + [f"- {item}" for item in report["warnings"]] + [""])
    lines.extend(["## Training and mastery status", "", "- Training admission: **not approved**", "- Mastery: **not claimed**", "- Model weights trained: **no evidence / not claimed**", ""])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-root", type=Path, required=True)
    parser.add_argument("--json-output", type=Path, required=True)
    parser.add_argument("--markdown-output", type=Path, required=True)
    parser.add_argument("--repository", default="DreamCo-Technologies/Dreamcobots")
    args = parser.parse_args()
    report = build_distillation(args.artifact_root, args.repository)
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.markdown_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown_output.write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps({"reports_found": report["reports_found"], "reported_slots": report["reported_slots"],
                      "lesson_candidates": report["lesson_candidate_count"],
                      "missing_slots": len(report["missing_report_slots"]),
                      "training_eligible": False, "mastery_claimed": False}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
