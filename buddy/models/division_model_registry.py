"""Runtime projection of the canonical 120-target model fleet.

The 120-target fleet registry is the only model-identity source of truth. This
module exposes the 65 MasterBot rows through the legacy runtime API without
maintaining a second model registry.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = ROOT / "config" / "model-fleet-120-registry.json"
RESOURCE_MAP_PATH = ROOT / "config" / "generated" / "division-resource-readiness-map.json"
MASTERBOT_PARAMETERS = 54_342_144
MODEL_VERSION = "0.1.0"


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")


def load_division_model_registry() -> dict[str, Any]:
    fleet = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    masterbots = fleet.get("masterbot_models")
    domains = fleet.get("domain_models")
    architecture = fleet.get("masterbot_architecture") or {}
    if (
        fleet.get("canonical_model_count") != 120
        or not isinstance(masterbots, list)
        or len(masterbots) != 65
        or not isinstance(domains, list)
        or len(domains) != 55
    ):
        raise ValueError(
            "canonical model fleet must contain 65 MasterBots and 55 domain models"
        )
    if (
        fleet.get("masterbot_parameter_count_target") != MASTERBOT_PARAMETERS
        or architecture.get("formula_parameter_count") != MASTERBOT_PARAMETERS
        or architecture.get("training_execution_allowed") is not False
    ):
        raise ValueError(
            "canonical fleet must preserve the approved 54,342,144 MasterBot target "
            "and keep training authorization separate"
        )

    resources = json.loads(RESOURCE_MAP_PATH.read_text(encoding="utf-8"))
    routes = {
        int(row["masterbot_id"]): row
        for row in resources.get("routes", [])
        if isinstance(row, dict) and "masterbot_id" in row
    }
    if len(routes) != 65:
        raise ValueError(
            "resource readiness map must contain 65 unique MasterBot routes"
        )

    models = []
    for source in sorted(masterbots, key=lambda row: int(row["masterbot_id"])):
        masterbot_id = int(source["masterbot_id"])
        name = str(source["masterbot_name"])
        slug = _slug(name)
        model_id = source.get("model_id")
        version = source.get("model_version")
        target = source.get("parameter_count_target")
        artifacts = source.get("artifacts") or {}
        root = artifacts.get("root")
        route = routes.get(masterbot_id)
        if (
            not isinstance(model_id, str)
            or not model_id.startswith("dreamco/masterbot/")
            or not isinstance(version, str)
            or not version.strip()
            or target != MASTERBOT_PARAMETERS
            or not isinstance(root, str)
            or not root.strip()
            or route is None
        ):
            raise ValueError(
                f"canonical MasterBot registry row {masterbot_id} is incomplete"
            )

        tokenizer_path = f"{root}/{artifacts.get('tokenizer', 'tokenizer/tokenizer.json')}"
        weights_path = f"{root}/{artifacts.get('weights', 'weights/model.safetensors')}"
        checkpoint_path = f"{root}/{artifacts.get('checkpoint', 'checkpoints/checkpoint_manifest.json')}"
        training_receipt_path = f"{root}/{artifacts.get('training_receipt', 'training/training_receipt.json')}"
        evaluation_path = f"{root}/{artifacts.get('evaluation_report', 'evaluation/evaluation_report.json')}"
        vocab_size = int(architecture["vocab_size"])
        models.append(
            {
                "masterbot_id": masterbot_id,
                "division_name": name,
                "division_slug": slug,
                "model_id": model_id,
                "model_name": model_id,
                "model_version": version,
                "model_family": "division_specialist_causal_lm",
                "model_status": source.get("model_status", "UNKNOWN"),
                "trainable": True,
                "training_methods": [
                    "from_scratch",
                    "sft",
                    "continued_pretraining",
                ],
                "parameter_count_target": target,
                "parameter_count_tolerance": source.get(
                    "parameter_count_tolerance", 0
                ),
                "training_scope": source.get(
                    "training_scope", "all_model_parameters_full_weight"
                ),
                "adapter_only_qualifies": source.get(
                    "adapter_only_qualifies", False
                ),
                "shared_trainable_weights": source.get(
                    "shared_trainable_weights", True
                ),
                "base_model": {
                    "model_id": None,
                    "immutable_revision": None,
                    "license_status": "UNVERIFIED",
                    "selection_requires_owner_approval": True,
                },
                "tokenizer": {
                    "strategy": "division_owned_native_byte_fallback",
                    "implementation": (
                        "DreamCo native byte-level BPE tokenizer with full UTF-8 byte fallback"
                    ),
                    "algorithm": "deterministic_byte_level_bpe_with_byte_fallback",
                    "vocab_size": vocab_size,
                    "learned_merges": vocab_size - 268,
                    "requires_corpus_learned_tokenizer": True,
                    "fit_method": "train_split_only",
                    "division_owned": True,
                    "fit_split": "train",
                    "base_tokenizer_id": None,
                    "immutable_revision": None,
                    "artifact_path": tokenizer_path,
                    "shared_tokenizer_runtime": False,
                },
                "artifacts": {
                    "root": root,
                    "weights_path": weights_path,
                    "checkpoints_path": f"{root}/checkpoints",
                    "checkpoint_manifest_path": checkpoint_path,
                    "training_evidence_path": training_receipt_path,
                    "benchmark_evidence_path": evaluation_path,
                    "model_card_path": f"{root}/MODEL_CARD.json",
                    "planned_paths_status": artifacts.get(
                        "status", "UNKNOWN"
                    ),
                },
                "data": {
                    "database_schema": f"dreamco_masterbot_{masterbot_id:03d}",
                    "resource_bundle_id": route["resource_bundle_id"],
                    "dataset_owner_masterbot_id": masterbot_id,
                    "holdout_isolation_required": True,
                },
                "teacher_policy": {
                    "teacher_selection": (
                        "buddy_coordinator_routes_only_to_explicitly_approved_provider_or_pinned_local_teacher"
                    ),
                    "provider_call_requires_per_request_approval": True,
                    "teacher_output_rights_review_required": True,
                    "teacher_outputs_are_not_ground_truth": True,
                },
                "benchmark_policy": {
                    "baseline_required": True,
                    "division_domain_suite_required": True,
                    "general_capability_suite_required": True,
                    "safety_regression_required": True,
                    "private_holdout_never_trains": True,
                    "promotion_requires_independent_review": True,
                },
                "runtime_policy": {
                    "endpoint_identity": f"masterbot-{masterbot_id:03d}",
                    "production_serving_enabled": False,
                    "rollback_pointer_required": True,
                    "health_evidence_required": True,
                },
                "readiness": {
                    "infrastructure": "REQUIREMENTS_DEFINED_NOT_PROVISIONED",
                    "dataset": "NOT_INGESTED",
                    "training": "NOT_RUN",
                    "benchmark": "NOT_RUN",
                    "runtime": "NOT_DEPLOYED",
                },
            }
        )

    payload = {
        "schema": "dreamco.masterbot_runtime_registry_projection.v1",
        "registry_version": fleet.get("registry_version", "unknown"),
        "source_registry": "config/model-fleet-120-registry.json",
        "source_registry_version": fleet.get("registry_version", "unknown"),
        "canonical_division_count": 65,
        "total_independent_model_count": 120,
        "model_version_default": MODEL_VERSION,
        "model_identity_policy": (
            "This is a runtime projection, not a second registry. Every model ID, "
            "version, parameter target and artifact root is read from the canonical "
            "120-target fleet registry. The 65 MasterBots retain separate full weights, "
            "tokenizers, dataset lanes, checkpoints and evaluation records."
        ),
        "promotion_rule": (
            "No model may be marked trained, benchmarked, certified or production-ready "
            "without immutable artifact hashes and independently verifiable evidence "
            "for the corresponding lifecycle stage."
        ),
        "divisions": models,
    }
    validate_division_model_registry(payload)
    return payload


def validate_division_model_registry(payload: dict[str, Any]) -> None:
    models = payload.get("divisions", [])
    if payload.get("canonical_division_count") != 65 or len(models) != 65:
        raise ValueError("expected exactly 65 independent MasterBot runtime projections")
    if payload.get("source_registry") != "config/model-fleet-120-registry.json":
        raise ValueError("runtime model identities must come from the canonical 120-target registry")

    model_ids = [row.get("model_id") for row in models]
    if len(set(model_ids)) != 65:
        raise ValueError("canonical MasterBot model IDs must be unique")
    for key in ("weights_path", "checkpoints_path", "tokenizer"):
        if key == "tokenizer":
            values = [row["tokenizer"]["artifact_path"] for row in models]
        else:
            values = [row["artifacts"][key] for row in models]
        if len(set(values)) != 65:
            raise ValueError(f"{key} paths must be unique across MasterBots")

    for model in models:
        if not str(model.get("model_version", "")).strip():
            raise ValueError("every MasterBot model must have an explicit version")
        methods = model.get("training_methods")
        if (
            not isinstance(methods, list)
            or not methods
            or any(
                method not in {"from_scratch", "sft", "continued_pretraining"}
                for method in methods
            )
            or model.get("training_scope") != "all_model_parameters_full_weight"
            or model.get("adapter_only_qualifies") is not False
            or model.get("shared_trainable_weights") is not False
        ):
            raise ValueError(
                "each MasterBot requires independent full-weight training; "
                "shared weights and adapter-only models do not qualify"
            )
        tokenizer = model.get("tokenizer") or {}
        if (
            tokenizer.get("strategy") != "division_owned_native_byte_fallback"
            or tokenizer.get("implementation")
            != "DreamCo native byte-level BPE tokenizer with full UTF-8 byte fallback"
            or tokenizer.get("vocab_size") != 32000
            or tokenizer.get("learned_merges") != 31732
            or tokenizer.get("requires_corpus_learned_tokenizer") is not True
            or tokenizer.get("fit_method") != "train_split_only"
            or tokenizer.get("division_owned") is not True
            or tokenizer.get("fit_split") != "train"
            or tokenizer.get("shared_tokenizer_runtime") is not False
        ):
            raise ValueError(
                "each MasterBot requires its own 32k native byte-level BPE tokenizer "
                "fitted only on its train split"
            )
        if model.get("parameter_count_target") != MASTERBOT_PARAMETERS:
            raise ValueError(
                "every independent MasterBot must target exactly 54,342,144 parameters"
            )
        tolerance = model.get("parameter_count_tolerance")
        if not isinstance(tolerance, int) or isinstance(tolerance, bool) or tolerance != 0:
            raise ValueError(
                "54.3M parameter tolerance must be zero; runtime tensor count must equal 54,342,144"
            )
        if (
            model.get("model_status") != "SPECIFIED_NOT_TRAINED"
            or model.get("readiness", {}).get("training") != "NOT_RUN"
        ):
            raise ValueError("runtime projection must not fabricate training evidence")
        if model.get("base_model", {}).get("immutable_revision") is not None:
            if not re.fullmatch(
                r"[0-9a-f]{40}",
                str(model["base_model"]["immutable_revision"]),
            ):
                raise ValueError("base model revisions must be immutable commit SHAs")


def get_division_model_identity(masterbot_id: int) -> dict[str, Any]:
    payload = load_division_model_registry()
    for model in payload["divisions"]:
        if model["masterbot_id"] == int(masterbot_id):
            return model
    raise KeyError(f"unknown MasterBot ID: {masterbot_id}")
