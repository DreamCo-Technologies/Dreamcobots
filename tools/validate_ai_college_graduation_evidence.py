#!/usr/bin/env python3
"""Validate evidence for an AI College course without self-awarding graduation."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

TIERS = (
    "tier_1_ai",
    "tier_2_robot",
    "tier_3_swarm_collaboration",
    "tier_4_human_mandatory",
)
SHA256_LENGTH = 64


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _has_evidence(value: Any) -> bool:
    return isinstance(value, list) and bool(value) and all(_nonempty(item) for item in value)


def _valid_sha256(value: Any) -> bool:
    if not isinstance(value, str) or len(value) != SHA256_LENGTH:
        return False
    try:
        int(value, 16)
        return True
    except ValueError:
        return False


def validate_evidence(
    manifest: dict[str, Any],
    evidence: dict[str, Any],
    canonical_lane_names: set[str],
) -> dict[str, Any]:
    errors: list[str] = []
    if manifest.get("schema") != "dreamco.ai_college_course_manifest.v1":
        errors.append("unsupported course manifest schema")
    if evidence.get("schema") != "dreamco.ai_college_graduation_evidence.v1":
        errors.append("unsupported graduation evidence schema")
    if evidence.get("course_id") != manifest.get("course_id"):
        errors.append("evidence course_id does not match manifest")
    if not _valid_sha256(evidence.get("manifest_sha256")):
        errors.append("manifest_sha256 must be a 64-character SHA-256 digest")
    else:
        canonical_manifest = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        actual_manifest_hash = hashlib.sha256(canonical_manifest.encode("utf-8")).hexdigest()
        if evidence.get("manifest_sha256") != actual_manifest_hash:
            errors.append("manifest_sha256 does not match the supplied course manifest")
    if manifest.get("task_validation_errors"):
        errors.append("manifest contains task validation errors")

    pipeline = manifest.get("task_pipeline", {})
    for tier in TIERS:
        tier_manifest = pipeline.get(tier, {})
        tasks = tier_manifest.get("tasks", [])
        tier_evidence = evidence.get("tier_evidence", {}).get(tier, {})
        status = tier_evidence.get("status")
        if status == "passed":
            if not tasks:
                errors.append(f"{tier}: an empty tier cannot be marked passed")
            if not _has_evidence(tier_evidence.get("evidence_refs")):
                errors.append(f"{tier}: passed status requires evidence_refs")
            if tasks and tier_manifest.get("status") != "ready":
                errors.append(f"{tier}: manifest tasks are not validated and ready")
        elif status == "not_applicable":
            if tasks:
                errors.append(f"{tier}: mapped tasks cannot be marked not_applicable")
            if not _nonempty(tier_evidence.get("rationale")) or not _nonempty(tier_evidence.get("reviewer_id")):
                errors.append(f"{tier}: not_applicable requires rationale and reviewer_id")
        else:
            errors.append(f"{tier}: evidence must be passed or reviewed not_applicable")

    if not any(
        isinstance(pipeline.get(tier, {}).get("tasks"), list)
        and pipeline.get(tier, {}).get("tasks")
        for tier in TIERS
    ):
        errors.append("course has no source-backed occupational tasks")

    for tier in TIERS:
        for task in pipeline.get(tier, {}).get("tasks", []):
            source = task.get("source", {}) if isinstance(task, dict) else {}
            if source.get("rights_review_status") != "approved":
                errors.append(f"{tier}: task {task.get('task_id', 'unknown')} lacks approved source rights")

    for key in ("sandbox", "holdout", "regression"):
        result = evidence.get(key, {})
        if result.get("status") != "passed" or not _has_evidence(result.get("evidence_refs")):
            errors.append(f"{key}: independent passing evidence is required")
    if evidence.get("safety_gate_pass") is not True:
        errors.append("safety_gate_pass must be true")

    human = evidence.get("human_review", {})
    if human.get("status") != "approved" or not _nonempty(human.get("reviewer_id")) or not _nonempty(human.get("signed_at")):
        errors.append("qualified human review approval and signature metadata are required")

    labs = evidence.get("mandatory_labs", {})
    for lab in ("reverse_engineering", "model_distillation", "vibe_coding"):
        item = labs.get(lab, {})
        if item.get("completed") is not True or not _has_evidence(item.get("evidence_refs")):
            errors.append(f"{lab}: completed lab evidence is required")
    distillation = labs.get("model_distillation", {})
    if distillation.get("training_rights_approved") is not True or not _nonempty(distillation.get("run_id")):
        errors.append("model_distillation: separate training-rights approval and real run_id are required")
    if not _valid_sha256(distillation.get("checkpoint_sha256")):
        errors.append("model_distillation: checkpoint_sha256 must identify a real checkpoint")

    capstone = evidence.get("cross_division_capstone", {})
    collaborators = capstone.get("delegated_divisions", [])
    if not isinstance(collaborators, list):
        collaborators = []
    valid_collaborators = {
        name for name in collaborators
        if isinstance(name, str) and name in canonical_lane_names and name != manifest.get("canonical_name")
    }
    if len(valid_collaborators) < 3:
        errors.append("cross_division_capstone: at least three distinct canonical collaborator lanes are required")
    if not _has_evidence(capstone.get("integration_evidence_refs")):
        errors.append("cross_division_capstone: integration evidence is required")

    failure_learning = evidence.get("failure_learning", {})
    records = failure_learning.get("verified_repairs", [])
    if not isinstance(records, list):
        errors.append("failure_learning.verified_repairs must be a list")
    else:
        for index, record in enumerate(records):
            required = ("task", "failed_attempt", "error_trace", "verified_fix", "verification_ref")
            if not isinstance(record, dict) or any(not _nonempty(record.get(key)) for key in required):
                errors.append(f"failure_learning repair {index} is missing a required verified-repair field")

    return {
        "schema": "dreamco.ai_college_graduation_validation.v1",
        "course_id": manifest.get("course_id"),
        "status": "ELIGIBLE_FOR_FINAL_GRADUATION_REVIEW" if not errors else "BLOCKED",
        "eligible": not errors,
        "graduation_awarded": False,
        "model_weight_training_authorized": False,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--registry", type=Path, default=Path("config/masterbot-65-registry.json"))
    parser.add_argument("--domain-registry", type=Path, default=Path("config/generated/division-reconciliation.json"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    names = {row["name"] for row in registry.get("divisions", []) if isinstance(row, dict) and _nonempty(row.get("name"))}
    domain_registry = json.loads(args.domain_registry.read_text(encoding="utf-8"))
    names.update(row["name"] for row in domain_registry.get("domain_divisions", []) if isinstance(row, dict) and _nonempty(row.get("name")))
    report = validate_evidence(manifest, evidence, names)
    rendered = json.dumps(report, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if report["eligible"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
