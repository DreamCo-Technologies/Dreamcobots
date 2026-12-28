"""Unified view of DreamCo's 65 MasterBots and 55 domain models.

The two canonical registries remain independently owned. This module validates
that they resolve to 120 distinct full-weight model identities; it does not
generate weights, authorize training, or replace either source registry.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
MASTERBOT_MODULE = ROOT / "buddy" / "models" / "division_model_registry.py"
DOMAIN_REGISTRY = ROOT / "config" / "domain-55-training-registry.json"
CROSSWALK = ROOT / "config" / "generated" / "masterbot-55-domain-crosswalk.json"
TARGET_PARAMETERS_BY_FAMILY = {"masterbot": 54_342_144, "domain": 45_038_208}


def _load_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise TypeError(f"{path.name} must contain a JSON object")
    return payload


def build_unified_model_fleet() -> dict[str, Any]:
    # Import lazily to avoid making the 65-model registry depend on this bridge.
    from buddy.models.division_model_registry import load_division_model_registry

    masterbots = load_division_model_registry()
    domains = _load_json(DOMAIN_REGISTRY)
    crosswalk = _load_json(CROSSWALK)
    if (
        masterbots.get("canonical_division_count") != 65
        or len(masterbots.get("divisions", [])) != 65
    ):
        raise ValueError(
            "MasterBot registry must contain exactly 65 independent identities"
        )
    if domains.get("canonical_count") != 55 or len(domains.get("domains", [])) != 55:
        raise ValueError(
            "domain registry must contain exactly 55 independent identities"
        )
    if domains.get("independent_models") is not True:
        raise ValueError("domain registry must explicitly require independent models")
    counts = crosswalk.get("counts", {})
    if counts.get("approved_primary_domain_mappings") != 45:
        raise ValueError("crosswalk must retain 45 approved primary mappings")
    if counts.get("approved_collaborator_mappings") != 10:
        raise ValueError("crosswalk must retain 10 approved collaborator mappings")
    if counts.get("approved_shared_platform_services") != 20:
        raise ValueError("crosswalk must retain 20 shared-platform MasterBots")
    if (
        counts.get("unresolved_domain_divisions") != 0
        or counts.get("unresolved_masterbots") != 0
    ):
        raise ValueError("crosswalk contains unresolved model mappings")

    rows: list[dict[str, Any]] = []
    for model in masterbots["divisions"]:
        model_id = f"dreamco/masterbot/{int(model['masterbot_id']):03d}"
        rows.append(
            {
                "model_id": model_id,
                "model_type": "masterbot",
                "source_id": str(model["masterbot_id"]),
                "display_name": model["division_name"],
                "model_name": model["model_name"],
                "version": model["model_version"],
                "parameter_count_target": model["parameter_count_target"],
                "training_scope": model["training_scope"],
                "adapter_only_qualifies": model["adapter_only_qualifies"],
                "artifact_root": model["artifacts"]["root"],
                "lifecycle_status": model["model_status"],
                "source_registry": "buddy.models.division_model_registry",
            }
        )
    for model in domains["domains"]:
        rows.append(
            {
                "model_id": model["model_id"],
                "model_type": "domain",
                "source_id": model["domain_id"],
                "display_name": model["domain_name"],
                "model_name": model["model_id"],
                "version": model["model_version"],
                "parameter_count_target": model["parameter_count_target"],
                "training_scope": model["training_scope"],
                "adapter_only_qualifies": model["adapter_only_qualifies"],
                "artifact_root": model["artifacts"]["root"],
                "lifecycle_status": model["model_status"],
                "source_registry": "config/domain-55-training-registry.json",
            }
        )

    validate_unified_model_fleet(rows)
    return {
        "schema": "dreamco.unified_independent_model_fleet.v1",
        "fleet_status": "SPECIFIED_NOT_TRAINED",
        "target_model_count": 120,
        "counts": {"masterbot_models": 65, "domain_models": 55},
        "parameter_count_target_by_family": TARGET_PARAMETERS_BY_FAMILY.copy(),
        "parameter_count_targets_by_family": TARGET_PARAMETERS_BY_FAMILY.copy(),
        "crosswalk": {
            "primary_mappings": 45,
            "collaborator_mappings": 10,
            "shared_platform_masterbots": 20,
            "unresolved_mappings": 0,
            "relationship_semantics": "routing_and_collaboration_only_never_model_identity_or_weight_sharing",
        },
        "independence_policy": (
            "Every model has a unique identity, full-weight tensor set, tokenizer, rights-cleared "
            "dataset and split lineage, optimizer/run history, checkpoint, private holdout, "
            "evaluation record, model card and serving identity. Shared infrastructure is allowed; "
            "shared trainable weights, shared checkpoints, and adapter-only substitutes do not qualify."
        ),
        "models": sorted(rows, key=lambda row: (row["model_type"], row["source_id"])),
        "truth_boundary": (
            "This registry bridge validates 120 target identities only. It does not imply that "
            "weights exist, training ran, evaluations passed, or any model is deployable."
        ),
    }


def validate_unified_model_fleet(models: list[dict[str, Any]]) -> None:
    if not isinstance(models, list) or len(models) != 120:
        raise ValueError(
            "unified fleet must contain exactly 120 independent model identities"
        )
    ids = [row.get("model_id") for row in models]
    names = [row.get("model_name") for row in models]
    roots = [row.get("artifact_root") for row in models]
    if len(set(ids)) != 120 or any(
        not isinstance(value, str) or not value for value in ids
    ):
        raise ValueError("all 120 model IDs must be unique and non-empty")
    if len(set(names)) != 120 or any(
        not isinstance(value, str) or not value for value in names
    ):
        raise ValueError("all 120 model names must be unique and non-empty")
    if len(set(roots)) != 120 or any(
        not isinstance(value, str) or not value for value in roots
    ):
        raise ValueError("all 120 artifact roots must be unique and non-empty")
    if (
        sum(row.get("model_type") == "masterbot" for row in models) != 65
        or sum(row.get("model_type") == "domain" for row in models) != 55
    ):
        raise ValueError("fleet must contain 65 MasterBots and 55 domain models")
    for row in models:
        family = row.get("model_type")
        target = TARGET_PARAMETERS_BY_FAMILY.get(family)
        if target is None or row.get("parameter_count_target") != target:
            raise ValueError(
                f"{family} model must target exactly {target:,} parameters"
            )
        if not row["model_id"].startswith(f"dreamco/{family}/"):
            raise ValueError("model ID family does not match model type")
        if row.get("training_scope") != "all_model_parameters_full_weight":
            raise ValueError("all models must require full-weight training")
        if row.get("adapter_only_qualifies") is not False:
            raise ValueError(
                "adapter-only artifacts cannot qualify as independent models"
            )
        if row.get("lifecycle_status") != "SPECIFIED_NOT_TRAINED":
            raise ValueError("registry bridge cannot fabricate model training state")
        if row.get("model_type") not in {"masterbot", "domain"}:
            raise ValueError("unknown model type")
        if not re.fullmatch(r"[a-z0-9][a-z0-9._/-]{2,160}", row["model_id"]):
            raise ValueError("model ID format invalid")
