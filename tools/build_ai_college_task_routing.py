#!/usr/bin/env python3
"""Build fail-closed four-tier AI College manifests for canonical MasterBot lanes.

Course shells are generated for all canonical lanes. Task entries are populated
only from an explicit source-backed assignment file; O*NET task statements are
never invented. Empty tiers remain pending, not implicitly not applicable.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "config/masterbot-65-registry.json"
DEFAULT_ASSIGNMENTS = ROOT / "config/ai-college-task-assignments.json"
DEFAULT_DOMAIN_CROSSWALK = ROOT / "config/generated/masterbot-55-domain-crosswalk.json"
DEFAULT_OUTPUT = ROOT / "stages/02_curriculum/ai_college_manifests"
TIERS = (
    "tier_1_ai",
    "tier_2_robot",
    "tier_3_swarm_collaboration",
    "tier_4_human_mandatory",
)


def read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def load_registry(path: Path = DEFAULT_REGISTRY) -> list[dict[str, Any]]:
    rows = read_json(path).get("divisions")
    if not isinstance(rows, list) or len(rows) != 65:
        raise ValueError("Canonical MasterBot registry must contain exactly 65 divisions")
    by_id: dict[int, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Each canonical division must be an object")
        lane_id, name = row.get("id"), row.get("name")
        if not isinstance(lane_id, int) or isinstance(lane_id, bool) or not 1 <= lane_id <= 65:
            raise ValueError("Canonical lane IDs must be integers from 1 through 65")
        if lane_id in by_id or not isinstance(name, str) or not name.strip():
            raise ValueError(f"Invalid or duplicate canonical lane {lane_id}")
        by_id[lane_id] = row
    if set(by_id) != set(range(1, 66)):
        raise ValueError("Canonical registry must cover every lane ID from 1 through 65")
    return [by_id[i] for i in range(1, 66)]


def load_domain_crosswalk(path: Path = DEFAULT_DOMAIN_CROSSWALK) -> dict[int, dict[str, Any]]:
    """Load only owner-approved primary domain links for the 45 primary MasterBot lanes."""
    data = read_json(path)
    counts = data.get("counts", {})
    if data.get("status") != "owner_approved_github_identity_attested":
        raise ValueError("domain crosswalk must be owner-approved before course routing")
    expected_counts = {
        "masterbots": 65,
        "domain_divisions": 55,
        "approved_primary_domain_mappings": 45,
        "approved_collaborator_mappings": 10,
        "approved_shared_platform_services": 20,
        "unresolved_domain_divisions": 0,
        "unresolved_masterbots": 0,
    }
    if any(counts.get(key) != value for key, value in expected_counts.items()):
        raise ValueError("approved crosswalk must be 45 primary, 10 collaborator, 20 shared-platform, and zero unresolved")
    rows = data.get("domains")
    if not isinstance(rows, list):
        raise ValueError("Domain crosswalk must contain a domains list")
    matches: dict[int, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Each domain crosswalk row must be an object")
        lane_id = row.get("masterbot_id")
        if row.get("mapping_status") == "approved_collaborator_mapping":
            if lane_id is not None or row.get("review_required") is not False:
                raise ValueError(f"Collaborator domain mapping must remain independent and approved: {row.get('domain_id')}")
            continue
        if lane_id is None:
            raise ValueError(f"Approved domain mapping has no primary or collaborator role: {row.get('domain_id')}")
        if row.get("mapping_status") != "approved_exact_name_match" or row.get("review_required") is not False:
            raise ValueError(f"Primary domain mapping is not approved: {row.get('domain_id')}")
        if not isinstance(lane_id, int) or not 1 <= lane_id <= 45:
            raise ValueError(f"Domain crosswalk contains invalid canonical domain lane: {lane_id}")
        if lane_id in matches:
            raise ValueError(f"Multiple domain mappings target MasterBot lane {lane_id}")
        matches[lane_id] = row
    if len(matches) != 45:
        raise ValueError("approved crosswalk must provide exactly 45 unique primary domain links")
    return matches


def load_assignments(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"schema": "dreamco.ai_college_task_assignments.v1", "lanes": {}}
    data = read_json(path)
    if data.get("schema") != "dreamco.ai_college_task_assignments.v1":
        raise ValueError("Unsupported task-assignment schema")
    lanes = data.get("lanes", {})
    if not isinstance(lanes, dict):
        raise ValueError("Assignment lanes must be an object keyed by canonical lane ID")
    return data


def validate_task(task: dict[str, Any], tier: str) -> list[str]:
    errors: list[str] = []
    for key in ("task_id", "title", "source", "execution_controls"):
        if key not in task:
            errors.append(f"missing {key}")
    if not isinstance(task.get("task_id"), str) or not task.get("task_id", "").strip():
        errors.append("task_id must be a non-empty string")
    if not isinstance(task.get("title"), str) or not task.get("title", "").strip():
        errors.append("title must be a non-empty string")

    source = task.get("source", {})
    if not isinstance(source, dict):
        errors.append("source must be an object")
        source = {}
    for key in ("system", "version", "record_id", "occupation_code", "source_url", "rights_review_status"):
        if not isinstance(source.get(key), str) or not source.get(key, "").strip():
            errors.append(f"source missing or invalid {key}")
    if source.get("rights_review_status") != "approved":
        errors.append("source rights review is not approved")

    controls = task.get("execution_controls", {})
    if not isinstance(controls, dict):
        errors.append("execution_controls must be an object")
        controls = {}
    if tier == "tier_1_ai":
        if controls.get("execution_mode") != "digital":
            errors.append("AI-first tasks must declare execution_mode=digital")
        if controls.get("external_side_effects") not in (False, "requires_separate_authorization"):
            errors.append("AI-first tasks must bound external side effects")
    elif tier == "tier_2_robot":
        for key in ("hardware_scope", "hazard_assessment", "safety_interlocks", "emergency_stop_plan"):
            if not controls.get(key):
                errors.append(f"robot task missing {key}")
    elif tier == "tier_3_swarm_collaboration":
        for key in ("ai_role", "robot_role", "qualified_human_supervisor", "handoff_and_stop_conditions"):
            if not controls.get(key):
                errors.append(f"swarm task missing {key}")
    elif tier == "tier_4_human_mandatory":
        if controls.get("automation_prohibited") is not True:
            errors.append("human-mandatory task must set automation_prohibited=true")
        if not controls.get("qualified_human_role"):
            errors.append("human-mandatory task missing qualified_human_role")
    return errors


def build_manifest(lane: dict[str, Any], assignments: dict[str, Any], domain_crosswalk: dict[int, dict[str, Any]] | None = None) -> dict[str, Any]:
    lane_id = lane["id"]
    mapping = (domain_crosswalk or {}).get(lane_id)
    lane_type = "domain_division" if lane_id <= 45 else "shared_platform_masterbot"
    if mapping and mapping.get("masterbot_name") != lane.get("name"):
        raise ValueError(f"Domain crosswalk name mismatch for canonical lane {lane_id}")
    lane_tasks = assignments.get("lanes", {}).get(str(lane_id), {})
    if not isinstance(lane_tasks, dict):
        raise ValueError(f"Assignments for lane {lane_id} must be an object")
    pipeline: dict[str, Any] = {}
    errors: list[str] = []
    for tier in TIERS:
        raw = lane_tasks.get(tier, [])
        if not isinstance(raw, list):
            raise ValueError(f"Lane {lane_id} {tier} must be a list")
        tasks = []
        tier_has_errors = False
        for index, task in enumerate(raw):
            if not isinstance(task, dict):
                errors.append(f"{tier}[{index}] must be an object")
                tier_has_errors = True
                continue
            task_errors = validate_task(task, tier)
            if task_errors:
                errors.extend(f"{tier}[{index}]: {message}" for message in task_errors)
                tier_has_errors = True
            tasks.append(task)
        pipeline[tier] = {
            "status": "ready" if tasks and not tier_has_errors else "pending",
            "tasks": tasks,
            "not_applicable_rationale": None
        }

    all_empty = not any(pipeline[tier]["tasks"] for tier in TIERS)
    has_errors = bool(errors)
    graduation_status = (
        "blocked_pending_task_mapping" if all_empty
        else "blocked_pending_evidence"
    )
    return {
        "schema": "dreamco.ai_college_course_manifest.v1",
        "course_id": f"COL-{lane_id:02d}-{slug(lane['name'])}",
        "lane_id": lane_id,
        "canonical_name": lane["name"],
        "lane_role": lane_type,
        "domain_mapping": {
            "domain_id": mapping.get("domain_id") if mapping else None,
            "domain_name": mapping.get("domain_name") if mapping else None,
            "mapping_status": mapping.get("mapping_status") if mapping else (
                "shared_platform_lane_no_primary_domain" if lane_id > 45 else "unresolved"
            ),
            "owner_review_required": bool(mapping.get("review_required", True)) if mapping else lane_id <= 45,
            "owner_approval": mapping.get("owner_approval") if mapping else None
        },
        "license_status": "PROVENANCE_REVIEW_REQUIRED",
        "task_pipeline": pipeline,
        "task_validation_errors": errors,
        "mandatory_labs": {
            "reverse_engineering": {
                "required": True,
                "authorization_required": True,
                "deliverable": "independent_behavior_specification_and_tested_reimplementation"
            },
            "model_distillation": {
                "required": True,
                "training_rights_required": True,
                "separate_run_authorization_required": True,
                "target_profile": "45M-parameter-specialist-aspirational"
            },
            "vibe_coding": {
                "required": True,
                "deliverable": "working_professional_tool",
                "sandbox_tests_required": True
            }
        },
        "failure_learning": {
            "capture_fields": ["task", "failed_attempt", "error_trace", "verified_fix"],
            "only_verified_repairs_eligible_for_training": True,
            "training_rights_and_privacy_review_required": True
        },
        "graduation_gate": {
            "status": graduation_status,
            "sandbox_test_required": True,
            "holdout_test_required": True,
            "human_review_required": True,
            "all_applicable_tiers_must_pass": True
        },
        "cross_division_capstone": {
            "minimum_external_divisions": 3,
            "requires_real_delegation": True,
            "requires_integration_evidence": True
        },
        "course_status": (
            "TASK_MAPPING_PENDING" if all_empty
            else "EVIDENCE_PENDING" if has_errors or graduation_status != "eligible_for_review"
            else "READY_FOR_HUMAN_REVIEW"
        )
    }


def generate(
    registry_path: Path = DEFAULT_REGISTRY,
    assignments_path: Path = DEFAULT_ASSIGNMENTS,
    output_dir: Path = DEFAULT_OUTPUT,
    crosswalk_path: Path = DEFAULT_DOMAIN_CROSSWALK,
) -> dict[str, Any]:
    lanes = load_registry(registry_path)
    assignments = load_assignments(assignments_path)
    domain_crosswalk = load_domain_crosswalk(crosswalk_path) if crosswalk_path.exists() else {}
    crosswalk_rows = read_json(crosswalk_path).get("domains", []) if crosswalk_path.exists() else []
    approved_collaborator_domains = sum(1 for row in crosswalk_rows if isinstance(row, dict) and row.get("mapping_status") == "approved_collaborator_mapping")
    unresolved_supplemental_domains = sum(1 for row in crosswalk_rows if isinstance(row, dict) and row.get("mapping_status") == "unresolved")
    output_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    invalid = 0
    for lane in lanes:
        manifest = build_manifest(lane, assignments, domain_crosswalk)
        if manifest["task_validation_errors"]:
            invalid += 1
        target = output_dir / f"{lane['id']:02d}_{slug(lane['name'])}.json"
        target.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        entries.append({
            "lane_id": lane["id"],
            "canonical_name": lane["name"],
            "course_id": manifest["course_id"],
            "course_status": manifest["course_status"],
            "task_validation_error_count": len(manifest["task_validation_errors"])
        })
    report = {
        "schema": "dreamco.ai_college_generation_report.v1",
        "canonical_lane_count": len(lanes),
        "generated_manifest_count": len(entries),
        "domain_division_lane_count": sum(1 for lane in lanes if lane["id"] <= 45),
        "shared_platform_lane_count": sum(1 for lane in lanes if lane["id"] > 45),
        "approved_primary_domain_mapping_count": len(domain_crosswalk),
        "approved_collaborator_domain_mapping_count": approved_collaborator_domains,
        "domain_model_count": len(crosswalk_rows),
        "independent_training_target_count": 120,
        "unresolved_domain_mapping_count": unresolved_supplemental_domains,
        "unresolved_supplemental_domain_count": unresolved_supplemental_domains,
        "domain_mappings_owner_approved": sum(1 for row in domain_crosswalk.values() if row.get("owner_approval") is True),
        "lanes_with_validation_errors": invalid,
        "task_assignment_file_present": assignments_path.exists(),
        "graduation_claimed": False,
        "entries": entries
    }
    (output_dir / "generation_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--assignments", type=Path, default=DEFAULT_ASSIGNMENTS)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--crosswalk", type=Path, default=DEFAULT_DOMAIN_CROSSWALK)
    args = parser.parse_args()
    report = generate(args.registry, args.assignments, args.output_dir, args.crosswalk)
    print(json.dumps({key: value for key, value in report.items() if key != "entries"}, indent=2))
    return 1 if report["lanes_with_validation_errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
