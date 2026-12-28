"""Offline readiness planner for the self-contained 65-division Bootcamp.

This module uses only the Python standard library. It inventories local
training prerequisites and emits a truthful readiness plan; it never trains
weights, performs network calls, verifies signatures, or grants release approval.
Cryptographic authorization and optimizer execution remain owned by Model Foundry.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

REGISTRY_PATH = "config/masterbot-65-registry.json"
PRODUCTIZATION_PATH = "config/division-model-productization.json"
FACTORY_PATH = "config/dreamco-first-party-training-factory.json"
TAXONOMY_PATH = "config/dreamco-universal-capability-taxonomy.json"
AUTH_SCHEMA = "dreamco.local_bootcamp_authorizations.v1"
PLAN_SCHEMA = "dreamco.local_bootcamp_readiness.v1"

_REQUIRED_LOCAL_INPUTS = (
    "dataset_manifest",
    "dataset_signature",
    "policy_public_key",
    "recipe",
    "tokenizer_dir",
    "run_ticket",
    "run_ticket_signature",
    "run_ticket_public_key",
    "teacher_policy",
)


class BootcampPlanError(ValueError):
    """Raised when canonical local Bootcamp inputs are inconsistent."""


def _read_json(path: Path, label: str) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"{label} not found: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BootcampPlanError(f"{label} is unreadable or invalid JSON: {path}") from exc
    if not isinstance(value, dict):
        raise BootcampPlanError(f"{label} must be a JSON object: {path}")
    return value


def _local_path(root: Path, value: Any, field: str, *, directory: bool = False) -> tuple[Path | None, str | None]:
    if not isinstance(value, str) or not value.strip():
        return None, f"missing_{field}"
    candidate = Path(value)
    if candidate.is_absolute():
        return None, f"{field}_must_be_repo_relative"
    resolved = (root / candidate).resolve()
    if resolved != root and root not in resolved.parents:
        return None, f"{field}_escapes_repository"
    if directory:
        if not resolved.is_dir():
            return None, f"{field}_directory_missing"
    elif not resolved.is_file():
        return None, f"{field}_file_missing"
    return resolved, None


def _load_authorizations(root: Path, relative_path: str) -> dict[int, dict[str, Any]]:
    path = root / relative_path
    if not path.exists():
        return {}
    payload = _read_json(path, "local authorization configuration")
    if payload.get("schema") != AUTH_SCHEMA:
        raise BootcampPlanError(f"authorization config schema must be {AUTH_SCHEMA}")
    rows = payload.get("lanes", [])
    if not isinstance(rows, list):
        raise BootcampPlanError("authorization config lanes must be a list")
    result: dict[int, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise BootcampPlanError("each lane authorization must be an object")
        division_id = row.get("division_id")
        if not isinstance(division_id, int) or isinstance(division_id, bool):
            raise BootcampPlanError("each lane authorization requires an integer division_id")
        if division_id in result:
            raise BootcampPlanError(f"duplicate lane authorization for division {division_id}")
        result[division_id] = row
    return result


def build_readiness_plan(
    repo_root: str | Path = ".",
    *,
    authorization_config: str = "config/local-bootcamp-authorizations.json",
) -> dict[str, Any]:
    """Build an offline readiness plan for exactly the canonical 65 divisions."""
    root = Path(repo_root).resolve()
    registry = _read_json(root / REGISTRY_PATH, "canonical MasterBot registry")
    productization = _read_json(root / PRODUCTIZATION_PATH, "division model productization policy")
    factory = _read_json(root / FACTORY_PATH, "first-party training factory")
    taxonomy = _read_json(root / TAXONOMY_PATH, "DreamCo-owned capability taxonomy")

    divisions = registry.get("divisions")
    if registry.get("canonical_count") != 65 or not isinstance(divisions, list) or len(divisions) != 65:
        raise BootcampPlanError("canonical MasterBot registry must contain exactly 65 divisions")
    if productization.get("canonical_registry") != REGISTRY_PATH:
        raise BootcampPlanError("productization policy does not point to the canonical 65-lane registry")
    if factory.get("division_count") != 65:
        raise BootcampPlanError("first-party training factory must declare 65 divisions")

    taxonomy_collections = {
        "capability_domains": taxonomy.get("capability_domains"),
        "curriculum_modules": taxonomy.get("curriculum_modules"),
        "exercise_types": taxonomy.get("exercise_types"),
        "project_types": taxonomy.get("project_types"),
        "assessment_types": taxonomy.get("assessment_types"),
        "actor_modes": taxonomy.get("actor_modes"),
    }
    if taxonomy.get("schema") != "dreamco.universal_capability_taxonomy.v1":
        raise BootcampPlanError("unsupported DreamCo-owned capability taxonomy")
    for name, rows in taxonomy_collections.items():
        if not isinstance(rows, list) or not rows:
            raise BootcampPlanError(f"local curriculum taxonomy requires a non-empty {name} list")
        if any(not isinstance(row, dict) or not isinstance(row.get("id"), str) for row in rows):
            raise BootcampPlanError(f"local curriculum taxonomy {name} rows require string IDs")

    seen_ids: set[int] = set()
    seen_names: set[str] = set()
    for row in divisions:
        if not isinstance(row, dict):
            raise BootcampPlanError("canonical division rows must be objects")
        division_id, name = row.get("id"), row.get("name")
        if not isinstance(division_id, int) or isinstance(division_id, bool) or not isinstance(name, str) or not name.strip():
            raise BootcampPlanError("every division requires an integer id and non-empty name")
        if division_id in seen_ids or name in seen_names:
            raise BootcampPlanError("canonical division IDs and names must be unique")
        seen_ids.add(division_id)
        seen_names.add(name)
    if seen_ids != set(range(1, 66)):
        raise BootcampPlanError("canonical division IDs must be exactly 1 through 65")

    authorizations = _load_authorizations(root, authorization_config)
    unknown = set(authorizations) - seen_ids
    if unknown:
        raise BootcampPlanError(f"authorization config contains unknown division IDs: {sorted(unknown)}")

    lanes: list[dict[str, Any]] = []
    for division in divisions:
        division_id = division["id"]
        authorization = authorizations.get(division_id, {})
        blockers: list[str] = []
        if not authorization:
            blockers.append("no_lane_specific_authorization_record")
        else:
            for field in _REQUIRED_LOCAL_INPUTS:
                _, problem = _local_path(
                    root,
                    authorization.get(field),
                    field,
                    directory=(field == "tokenizer_dir"),
                )
                if problem:
                    blockers.append(problem)

            rights = authorization.get("rights_review")
            if not isinstance(rights, dict) or rights.get("approved") is not True:
                blockers.append("rights_review_not_approved")
            elif not all(
                isinstance(rights.get(key), str) and rights[key].strip()
                for key in ("reviewer", "approval_reference", "evidence_reference")
            ):
                blockers.append("rights_review_evidence_incomplete")

            budget = authorization.get("compute_budget")
            if not isinstance(budget, dict) or budget.get("approved") is not True:
                blockers.append("compute_budget_not_approved")
            else:
                cost = budget.get("max_cost_usd")
                hours = budget.get("max_wall_hours")
                if not isinstance(cost, (int, float)) or isinstance(cost, bool) or cost < 0:
                    blockers.append("compute_budget_cost_invalid")
                if not isinstance(hours, (int, float)) or isinstance(hours, bool) or hours <= 0:
                    blockers.append("compute_budget_wall_time_invalid")

        lanes.append({
            "division_id": division_id,
            "division_name": division["name"],
            "curriculum_status": "SHARED_FOUNDATION_TEMPLATE_NOT_DOMAIN_AUTHORED",
            "curriculum": {
                "capability_domain_ids": [row["id"] for row in taxonomy_collections["capability_domains"]],
                "module_ids": [row["id"] for row in taxonomy_collections["curriculum_modules"]],
                "exercise_ids": [row["id"] for row in taxonomy_collections["exercise_types"]],
                "project_ids": [row["id"] for row in taxonomy_collections["project_types"]],
                "assessment_ids": [row["id"] for row in taxonomy_collections["assessment_types"]],
                "actor_mode_ids": [row["id"] for row in taxonomy_collections["actor_modes"]],
                "mastery_policy": taxonomy.get("mastery_policy", {}),
                "mastery_awarded": False,
            },
            "model_strategy": "shared_foundation_plus_isolated_specialist_adapter",
            "readiness_status": "READY_FOR_FOUNDRY_PREFLIGHT" if not blockers else "BLOCKED",
            "blockers": sorted(set(blockers)),
            "training_started": False,
            "weights_updated": False,
            "holdout_evaluation": "NOT_RUN",
            "release_status": "NOT_AUTHORIZED",
        })

    ready = sum(row["readiness_status"] == "READY_FOR_FOUNDRY_PREFLIGHT" for row in lanes)
    seed = factory.get("seed_corpus", {})
    return {
        "schema": PLAN_SCHEMA,
        "created_at_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "execution_mode": "self_contained_local",
        "canonical_registry": REGISTRY_PATH,
        "division_count": len(lanes),
        "curriculum_foundation": {
            "taxonomy_source": TAXONOMY_PATH,
            "ownership_class": taxonomy.get("ownership_class"),
            "capability_domain_count": len(taxonomy_collections["capability_domains"]),
            "module_count": len(taxonomy_collections["curriculum_modules"]),
            "exercise_count": len(taxonomy_collections["exercise_types"]),
            "project_count": len(taxonomy_collections["project_types"]),
            "assessment_count": len(taxonomy_collections["assessment_types"]),
            "actor_mode_count": len(taxonomy_collections["actor_modes"]),
            "status": "SHARED_FOUNDATION_TEMPLATE_NOT_DOMAIN_AUTHORED",
        },
        "ready_for_foundry_preflight": ready,
        "blocked_divisions": len(lanes) - ready,
        "external_network_required": False,
        "huggingface_hub_required": False,
        "third_party_dependencies_for_planner": [],
        "seed_corpus_status": {
            "rights_status": seed.get("rights_status", "UNKNOWN"),
            "training_permission": seed.get("training_permission", "UNKNOWN"),
            "training_started": seed.get("training_started", False),
        },
        "truth_boundary": {
            "plan_is_not_training": True,
            "ready_status_is_not_signature_verification": True,
            "foundry_must_verify_all_signatures_and_hashes": True,
            "holdout_never_enters_training": True,
            "no_automatic_weight_updates": True,
            "no_automatic_release_or_commercial_approval": True,
        },
        "lanes": lanes,
    }


def write_readiness_plan(
    repo_root: str | Path = ".",
    *,
    output_path: str = "local_bootcamp_artifacts/local_bootcamp_readiness.json",
    authorization_config: str = "config/local-bootcamp-authorizations.json",
) -> dict[str, Any]:
    root = Path(repo_root).resolve()
    plan = build_readiness_plan(root, authorization_config=authorization_config)
    destination = (root / output_path).resolve()
    if destination != root and root not in destination.parents:
        raise BootcampPlanError("output path must remain inside the repository")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(destination)
    plan["output_path"] = str(destination.relative_to(root))
    return plan
