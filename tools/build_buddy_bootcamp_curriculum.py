"""Build a DreamCo-owned, evidence-gated 65-lane Bootcamp manifest.

This generator uses DreamCo's own taxonomy and division curriculum manifest.
It never imports third-party task taxonomies into the canonical curriculum.
Missing capability records and unapproved crosswalks remain explicit blockers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MASTERBOTS = ROOT / "config/masterbot-65-registry.json"
TAXONOMY = ROOT / "config/dreamco-universal-capability-taxonomy.json"
DIVISION_MANIFEST = ROOT / "config/dreamco-division-curricula-manifest.json"
CROSSWALK = ROOT / "config/generated/masterbot-55-domain-crosswalk.json"
MASTERY_CONTRACT = ROOT / "config/dreamco-universal-division-mastery-contract.json"
SERVING_POLICY = ROOT / "config/buddy-model-serving-policy.json"
SOURCE_REGISTRY = ROOT / "config/dreamco-training-source-registry.json"
COURSE_TRACK_REGISTRY = ROOT / "config/buddy-course-track-registry.json"
CAPABILITY_REGISTRY = ROOT / "registry/taxonomy_300.json"
OUTPUT = ROOT / "config/generated/buddy-bootcamp-curriculum.json"
MODEL_TARGET_PARAMETERS = 45_000_000

REQUIRED_SOURCE_FAMILIES = {
    "dreamco_original", "official_technical_docs", "public_dataset_catalogs",
    "research_metadata", "code_and_software", "government_and_standards",
    "user_contributed", "teacher_outputs", "evaluation_only",
}
FORBIDDEN_EXTERNAL_PARSERS = {
    "huggingface", "huggingface_learning_map", "freecodecamp",
    "freecodecamp_video_catalog", "freecodecamp_specialist_learning_paths",
    "freecodecamp_metadata_triage",
}


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")


def capability_catalog_status(path: Path, supplied: dict[str, Any] | None = None) -> dict[str, Any]:
    if supplied is None and not path.is_file():
        return {
            "source_path": path.relative_to(ROOT).as_posix(),
            "expected_count": 300,
            "verified_count": 0,
            "status": "BLOCKED_MISSING_SOURCE",
            "capability_ids": [],
            "training_authorized": False,
        }
    data = supplied if supplied is not None else read_json(path)
    records = data.get("capabilities", [])
    ids = [row.get("id") for row in records if isinstance(row, dict)]
    valid = (
        len(records) == 300
        and len(ids) == 300
        and all(isinstance(item, str) and item.strip() for item in ids)
        and len(set(ids)) == 300
        and data.get("owner") == "DreamCo"
    )
    return {
        "source_path": path.relative_to(ROOT).as_posix(),
        "expected_count": 300,
        "verified_count": len(ids) if valid else 0,
        "status": "PRESENT_REQUIRES_OWNER_AND_RIGHTS_REVIEW" if valid else "BLOCKED_INVALID_OR_INCOMPLETE_SOURCE",
        "capability_ids": ids if valid else [],
        "training_authorized": False,
    }


def build_curriculum(
    masterbots: dict[str, Any],
    taxonomy: dict[str, Any],
    division_manifest: dict[str, Any],
    crosswalk: dict[str, Any],
    mastery_contract: dict[str, Any],
    serving: dict[str, Any],
    source_registry: dict[str, Any],
    course_track_registry: dict[str, Any],
    source_hashes: dict[str, str] | None = None,
    capability_registry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    lanes = masterbots.get("divisions", [])
    domains = crosswalk.get("domains", [])
    artifacts = division_manifest.get("artifacts", [])
    modules = taxonomy.get("curriculum_modules", [])
    capability_domains = taxonomy.get("capability_domains", [])
    source_families = source_registry.get("source_families", [])
    tracks = course_track_registry.get("tracks", [])
    optional_refs = course_track_registry.get("optional_reference_sources", [])

    if len(lanes) != 65 or len({int(x["id"]) for x in lanes}) != 65:
        raise ValueError("DreamCo canonical MasterBot registry must contain 65 unique lanes")
    if len(domains) != 55 or len(artifacts) != 55:
        raise ValueError("DreamCo division manifest and crosswalk must each contain 55 domain divisions")
    if taxonomy.get("owner") != "DreamCo" or taxonomy.get("ownership_class") != "dreamco_owned":
        raise ValueError("canonical curriculum taxonomy must be DreamCo-owned")
    if not capability_domains or not modules:
        raise ValueError("DreamCo universal taxonomy must include capability domains and curriculum modules")
    source_ids = [item.get("id") for item in source_families if isinstance(item, dict)]
    if len(source_ids) != 9 or len(set(source_ids)) != 9 or not REQUIRED_SOURCE_FAMILIES.issubset(set(source_ids)):
        raise ValueError("training source registry must contain all nine unique governed source families")
    if any(track.get("parser") in FORBIDDEN_EXTERNAL_PARSERS for track in tracks if isinstance(track, dict)):
        raise ValueError("external provider parsers cannot be canonical DreamCo course tracks")
    if len(tracks) != 10:
        raise ValueError("canonical DreamCo course registry must contain 10 governed tracks")

    inventory = mastery_contract.get("inventory_contract", {})
    shared = inventory.get("shared_platform_masterbots", {})
    shared_first = int(shared.get("first_id", 46))
    shared_last = int(shared.get("last_id", 65))
    if shared_last - shared_first + 1 != 20:
        raise ValueError("shared platform MasterBot range must account for 20 lanes")

    domain_by_masterbot = {
        int(row["masterbot_id"]): row
        for row in domains
        if isinstance(row, dict) and row.get("masterbot_id") is not None
    }
    artifact_by_domain = {
        str(row.get("division_id")): row
        for row in artifacts
        if isinstance(row, dict) and row.get("division_id")
    }
    lane_records = []
    for lane in sorted(lanes, key=lambda row: int(row["id"])):
        lane_id = int(lane["id"])
        name = str(lane["name"])
        lane_slug = slug(name)
        is_shared = shared_first <= lane_id <= shared_last
        domain = None if is_shared else domain_by_masterbot.get(lane_id)
        artifact = artifact_by_domain.get(str(domain.get("domain_id"))) if domain else None
        mapping_status = (
            "shared_foundation_only" if is_shared
            else str(domain.get("mapping_status", "unresolved")) if domain
            else "unresolved"
        )
        owner_approval = domain.get("owner_approval") if domain else None
        owner_review_required = bool(domain.get("review_required", True)) if domain else True
        lane_records.append({
            "masterbot_id": lane_id,
            "division_name": name,
            "division_slug": lane_slug,
            "lane_type": "shared_platform" if is_shared else "domain_specialist",
            "domain_mapping": {
                "domain_id": domain.get("domain_id") if domain else None,
                "domain_name": domain.get("domain_name") if domain else None,
                "mapping_status": mapping_status,
                "owner_approval": owner_approval,
                "owner_review_required": owner_review_required,
                "evidence": domain.get("evidence", []) if domain else [],
            },
            "model": {
                "model_name": f"dreamco/{lane_slug}-45m",
                "model_version": "0.1.0",
                "target_parameter_count": MODEL_TARGET_PARAMETERS,
                "status": "SPECIFIED_NOT_TRAINED",
                "weights_path": f"artifacts/division-models/masterbot-{lane_id:03d}-{lane_slug}/v0.1.0/weights",
                "tokenizer_path": f"artifacts/division-models/masterbot-{lane_id:03d}-{lane_slug}/v0.1.0/tokenizer",
                "checkpoint_path": f"artifacts/division-models/masterbot-{lane_id:03d}-{lane_slug}/v0.1.0/checkpoints",
            },
            "curriculum": {
                "shared_foundation_module_ids": [row["id"] for row in modules],
                "domain_curriculum": {
                    "division_id": artifact.get("division_id") if artifact else None,
                    "course_id": artifact.get("course_id") if artifact else None,
                    "source_portfolio": artifact.get("source_portfolio") if artifact else None,
                    "status": artifact.get("status") if artifact else "SHARED_FOUNDATION_ONLY",
                    "training_eligibility": artifact.get("training_eligibility") if artifact else "NOT_APPLICABLE",
                    "lesson_count": artifact.get("lesson_count", 0) if artifact else 0,
                    "exercise_count": artifact.get("exercise_count", 0) if artifact else 0,
                    "project_count": artifact.get("project_count", 0) if artifact else 0,
                    "assessment_count": artifact.get("assessment_count", 0) if artifact else 0,
                },
                "exercise_types": taxonomy.get("exercise_types", []),
                "project_types": taxonomy.get("project_types", []),
                "assessment_types": taxonomy.get("assessment_types", []),
                "status": "DRAFT_NEEDS_OWNER_REVIEW" if artifact else "SHARED_FOUNDATION_ONLY",
            },
            "resources": {
                "database_schema": f"dreamco_division_{lane_id:03d}",
                "object_store_prefix": f"dreamco/masterbot-{lane_id:03d}/",
                "training_source_family_ids": sorted(REQUIRED_SOURCE_FAMILIES),
                "private_division_data_shared": False,
                "private_holdouts_shared": False,
                "target_parameter_count": MODEL_TARGET_PARAMETERS,
                "readiness": "REQUIREMENTS_DEFINED_NOT_PROVISIONED",
            },
            "lifecycle": {
                "dataset": "NOT_INGESTED",
                "training": "NOT_RUN",
                "benchmark": "NOT_RUN",
                "certification": "NOT_CERTIFIED",
                "runtime": "NOT_DEPLOYED",
            },
        })

    unresolved_domains = [
        {
            "domain_id": row.get("domain_id"),
            "domain_name": row.get("domain_name"),
            "mapping_status": row.get("mapping_status", "unresolved"),
            "owner_approval": row.get("owner_approval"),
            "review_required": True,
        }
        for row in domains
        if row.get("mapping_status") == "unresolved"
    ]
    proposed_matches = [row for row in domains if row.get("mapping_status") == "proposed_exact_name_match"]
    owner_approved = [row for row in domains if row.get("owner_approval") is True]
    capability_catalog = capability_catalog_status(CAPABILITY_REGISTRY, capability_registry)

    blockers = []
    if capability_catalog["status"] != "PRESENT_REQUIRES_OWNER_AND_RIGHTS_REVIEW":
        blockers.append("dreamco_300_capability_registry_missing_or_unverified")
    if unresolved_domains:
        blockers.append("unresolved_domain_division_crosswalk_requires_owner_review")
    if proposed_matches and len(owner_approved) < len(proposed_matches):
        blockers.append("proposed_domain_to_masterbot_matches_not_owner_approved")
    blockers.append("all_65_model_weight_sets_not_trained_or_independently_evaluated")

    return {
        "schema": "dreamco.buddy_bootcamp_curriculum.v2",
        "curriculum_version": "2.0.0",
        "status": "CURRICULUM_SPECIFIED_NOT_TRAINED",
        "ownership": "DREAMCO_CANONICAL_TAXONOMY_AND_CURRICULUM",
        "teacher_model_role": {
            "name": "Buddy Teacher Coordinator",
            "status": "ORCHESTRATOR_NOT_A_CLAIM_OF_A_TRAINED_TEACHER_MODEL",
            "provider_policy": serving.get("policy", {}),
            "teacher_outputs_are_untrusted": True,
            "paid_teacher_calls_require_per_request_approval": True,
            "teacher_output_training_rights_review_required": True,
        },
        "coverage": {
            "learning_lanes": len(lane_records),
            "domain_divisions": len(domains),
            "shared_platform_lanes": shared_last - shared_first + 1,
            "proposed_domain_matches": len(proposed_matches),
            "unresolved_domain_divisions": len(unresolved_domains),
            "owner_approved_domain_matches": len(owner_approved),
            "capability_domains": len(capability_domains),
            "universal_curriculum_modules": len(modules),
            "canonical_course_tracks": len(tracks),
            "training_source_families": len(source_families),
        },
        "taxonomy": {
            "source": "config/dreamco-universal-capability-taxonomy.json",
            "owner": "DreamCo",
            "ownership_class": "dreamco_owned",
            "capability_domains": capability_domains,
            "curriculum_modules": modules,
            "mastery_policy": taxonomy.get("mastery_policy", {}),
            "retraining_policy": taxonomy.get("retraining_policy", {}),
        },
        "capability_catalog": capability_catalog,
        "division_curricula": {
            "manifest": "config/dreamco-division-curricula-manifest.json",
            "status": division_manifest.get("status"),
            "artifacts": artifacts,
            "unresolved_domains": unresolved_domains,
        },
        "crosswalk": {
            "source": "config/generated/masterbot-55-domain-crosswalk.json",
            "status": crosswalk.get("status"),
            "proposed_matches": len(proposed_matches),
            "owner_approved_matches": len(owner_approved),
            "unresolved_domains": len(unresolved_domains),
        },
        "training_resource_catalog": {
            "source_families": source_families,
            "optional_reference_sources": optional_refs,
            "quality_gates": source_registry.get("quality_gates", []),
            "training_methods": source_registry.get("training_methods", []),
            "training_method_execution": source_registry.get("training_method_execution", []),
            "execution_truth_boundary": source_registry.get("training_boundary", ""),
        },
        "daily_visual_distillation": {
            "status": "PLANNED_NOT_EXECUTED",
            "cadence": "daily",
            "cycle": [
                "select one owner-approved lesson",
                "prepare an original teacher explanation",
                "render a visual lesson map or diagram",
                "capture a student teach-back checkpoint",
                "run a sandbox exercise",
                "evaluate with an unseen holdout",
                "record independent review and evidence receipt",
            ],
            "expected_outputs": [
                "lesson-brief.json",
                "visual-explainer.svg",
                "student-checkpoint.json",
                "evaluation-receipt.json",
            ],
            "output_directory": "data/dreamco_training/daily_distillation/",
            "requires_owner_approved_lesson": True,
            "requires_item_level_source_rights": True,
            "training_weight_updates_authorized": False,
        },
        "training_authorization": {
            "authorized": False,
            "reason": "Missing or unverified 300-capability registry, pending owner review, and no training execution evidence.",
            "paid_compute_authorized": False,
            "weight_updates_authorized": False,
            "production_promotion_authorized": False,
        },
        "blockers": sorted(set(blockers)),
        "lanes": lane_records,
        "source_hashes": source_hashes or {},
        "truth_boundary": (
            "This manifest is a DreamCo-owned curriculum specification, not proof of authored lessons, "
            "source rights, model training, trained weights, passed benchmarks, mastery, or production readiness. "
            "The 300-capability registry and owner-approved division crosswalk are not fabricated."
        ),
    }


def validate_curriculum(payload: dict[str, Any]) -> None:
    if payload.get("schema") != "dreamco.buddy_bootcamp_curriculum.v2":
        raise ValueError("invalid DreamCo Bootcamp curriculum schema")
    coverage = payload.get("coverage", {})
    if coverage.get("learning_lanes") != 65 or len(payload.get("lanes", [])) != 65:
        raise ValueError("curriculum must describe all 65 canonical learning lanes")
    if coverage.get("domain_divisions") != 55 or coverage.get("shared_platform_lanes") != 20:
        raise ValueError("curriculum must preserve 55 domain divisions and 20 shared platform lanes")
    if coverage.get("capability_domains") != 12:
        raise ValueError("DreamCo universal taxonomy must retain its 12 capability domains")
    if coverage.get("universal_curriculum_modules") != 6:
        raise ValueError("DreamCo universal taxonomy must retain its six curriculum modules")
    if coverage.get("training_source_families") != 9:
        raise ValueError("all nine governed source families are required")
    if payload.get("capability_catalog", {}).get("expected_count") != 300:
        raise ValueError("the 300-capability target must remain explicit")
    if payload.get("capability_catalog", {}).get("status") == "BLOCKED_MISSING_SOURCE":
        if payload.get("capability_catalog", {}).get("verified_count") != 0:
            raise ValueError("missing capability registry cannot claim verified capability records")
    if payload.get("training_authorization", {}).get("authorized") is not False:
        raise ValueError("curriculum generation cannot authorize model training")
    if payload.get("daily_visual_distillation", {}).get("status") != "PLANNED_NOT_EXECUTED":
        raise ValueError("daily visual distillation cannot be claimed as executed by curriculum generation")
    names = [row["model"]["model_name"] for row in payload["lanes"]]
    if len(names) != 65 or len(set(names)) != 65:
        raise ValueError("all 65 model names must be unique")
    for lane in payload["lanes"]:
        if lane["model"]["target_parameter_count"] != MODEL_TARGET_PARAMETERS:
            raise ValueError("each lane must preserve the approved 45M parameter target")
        if lane["model"]["status"] != "SPECIFIED_NOT_TRAINED":
            raise ValueError("curriculum generation cannot fabricate model training status")
        if lane["resources"]["private_division_data_shared"] is not False or lane["resources"]["private_holdouts_shared"] is not False:
            raise ValueError("private division data and holdouts must remain isolated")
        if "huggingface" in lane or "freecodecamp" in lane:
            raise ValueError("external provider taxonomies cannot be embedded in canonical lane records")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--out", type=Path, default=OUTPUT)
    args = parser.parse_args()
    input_paths = [
        MASTERBOTS, TAXONOMY, DIVISION_MANIFEST, CROSSWALK, MASTERY_CONTRACT,
        SERVING_POLICY, SOURCE_REGISTRY, COURSE_TRACK_REGISTRY,
    ]
    hashes = {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in input_paths}
    capability = read_json(CAPABILITY_REGISTRY) if CAPABILITY_REGISTRY.is_file() else None
    payload = build_curriculum(
        read_json(MASTERBOTS), read_json(TAXONOMY), read_json(DIVISION_MANIFEST),
        read_json(CROSSWALK), read_json(MASTERY_CONTRACT), read_json(SERVING_POLICY),
        read_json(SOURCE_REGISTRY), read_json(COURSE_TRACK_REGISTRY),
        source_hashes=hashes, capability_registry=capability,
    )
    validate_curriculum(payload)
    rendered = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if not args.out.exists() or args.out.read_text(encoding="utf-8") != rendered:
            raise SystemExit("DreamCo Bootcamp curriculum is stale; regenerate with tools/build_buddy_bootcamp_curriculum.py")
        print(json.dumps({"ok": True, **payload["coverage"], "blockers": payload["blockers"]}, indent=2))
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(rendered, encoding="utf-8")
    print(json.dumps({"written": args.out.relative_to(ROOT).as_posix(), **payload["coverage"], "blockers": payload["blockers"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
