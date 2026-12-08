#!/usr/bin/env python3
"""Generate the 55 domain recipes consumed by the canonical native trainer."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DOMAIN_REGISTRY = ROOT / "config/domain-55-training-registry.json"
FLEET_REGISTRY = ROOT / "config/model-fleet-120-registry.json"
POLICY = ROOT / "config/division-model-45m-offline-policy.json"
OUTPUT = ROOT / "config/generated/domain-55-model-recipes.json"
TARGET = 45_038_208
MANIFEST = "data/clean_room/authorization_manifest.json"


def count_parameters(architecture: dict[str, Any]) -> int:
    h = int(architecture["hidden_size"])
    layers = int(architecture["layers"])
    intermediate = int(architecture["intermediate_size"])
    vocab = int(architecture["vocab_size"])
    norms = int(architecture["norms_per_layer"])
    final_norm = h if architecture.get("final_norm", True) else 0
    return vocab * h + layers * (4 * h * h + 3 * h * intermediate + norms * h) + final_norm


def build(domain_registry: dict[str, Any], fleet: dict[str, Any], policy: dict[str, Any]) -> dict[str, Any]:
    domains = sorted(domain_registry.get("domains", []), key=lambda row: row["domain_id"])
    architecture = policy.get("architecture", {})
    tokenizer_policy = policy.get("tokenizer", {})
    if domain_registry.get("canonical_count") != 55 or len(domains) != 55:
        raise ValueError("domain model registry must contain exactly 55 domain profiles")
    if fleet.get("canonical_model_count") != 120 or len(fleet.get("masterbot_models", [])) != 65:
        raise ValueError("canonical model fleet must contain 65 MasterBots and 55 domains")
    if count_parameters(architecture) != TARGET or architecture.get("parameter_target") != TARGET:
        raise ValueError("architecture formula must resolve to exactly 45,038,208 parameters")
    if tokenizer_policy.get("vocab_size") != 512 or tokenizer_policy.get("schema") != "dreamco.local_byte_tokenizer.v2":
        raise ValueError("domain recipes require the complete local tokenizer v2 with vocabulary 512")
    recipes = []
    for offset, domain in enumerate(domains):
        sequence = 66 + offset
        root = domain["artifacts"]["root"]
        model_id = domain["model_id"]
        recipes.append({
            "schema": "dreamco.foundry.recipe.v2",
            "status": "RECIPE_ONLY_NATIVE_RUNTIME_IMPLEMENTED",
            "model_scope": "domain",
            "domain_id": domain["domain_id"],
            "run_name": model_id,
            "model_id": model_id,
            "model_version": domain["model_version"],
            "division_number": sequence,
            "division_name": domain["domain_name"],
            "division_id": domain["domain_id"],
            "artifact_dir": root,
            "mode": "scratch",
            "independent_model_contract": {
                "full_parameter_target": TARGET,
                "parameter_tolerance_fraction": 0.0,
                "independent_initialization": True,
                "independent_full_weights": True,
                "shared_trainable_weights": False,
                "adapter_only_is_not_compliant": True,
            },
            "tokenizer": {
                "algorithm": tokenizer_policy["implementation"],
                "vocab_size": 512,
                "division_owned": True,
                "fit_split": "train",
                "special_tokens": tokenizer_policy["special_tokens"],
                "schema": "dreamco.local_byte_tokenizer.v2",
            },
            "packing": {
                "sequence_length": architecture["sequence_length"],
                "dtype": "uint32",
                "train_split": "train",
                "validation_split": "validation",
                "holdout_split": "holdout",
                "cross_division_mixing": False,
            },
            "architecture": {
                "family": architecture["family"],
                "parameters_target": TARGET,
                "parameter_tolerance_fraction": architecture["parameter_tolerance_fraction"],
                "estimated_parameters": TARGET,
                "formula_parameter_count": TARGET,
                "parameter_count_method": architecture["parameter_count_method"],
                "parameter_count_formula": architecture["parameter_count_formula"],
                "vocab_size": architecture["vocab_size"],
                "hidden_size": architecture["hidden_size"],
                "layers": architecture["layers"],
                "attention_heads": architecture["attention_heads"],
                "intermediate_size": architecture["intermediate_size"],
                "tie_word_embeddings": architecture["tie_word_embeddings"],
                "attention_bias": architecture["attention_bias"],
                "mlp_bias": architecture["mlp_bias"],
                "normalization": architecture["normalization"],
                "norms_per_layer": architecture["norms_per_layer"],
                "final_norm": architecture["final_norm"],
                "positional_embedding": architecture["positional_embedding"],
            },
            "pretrain": {"enabled": True, "epochs": 2, "learning_rate": 0.0006},
            "sft": {"enabled": True, "epochs": 2, "learning_rate": 0.0001},
            "dpo": {"enabled": False, "requires_separate_preference_data_authorization": True},
            "dataset": {
                "manifest_path": MANIFEST,
                "division_scope": domain["domain_id"],
                "domain_id": domain["domain_id"],
                "required_splits": ["train", "validation", "holdout"],
                "holdout_used_for_training": False,
                "rights_review_required": True,
            },
            "native_runtime": policy["native_runtime"],
            "offline_runtime": {
                "backend": "native_pytorch",
                "huggingface_dependencies_allowed": False,
                "network_access_during_optimizer_steps": False,
                "native_runtime_implementation_required": False,
                "training_status": "BLOCKED_UNTIL_LANE_DATA_AND_SIGNED_RUN_TICKET",
            },
            "seed": 42000 + sequence,
            "release": {
                "checkpoint_format": "safetensors",
                "checkpoint_sha256_required": True,
                "tokenizer_sha256_required": True,
                "independent_holdout_required": True,
                "independent_attestation_required": True,
                "automatic_promotion": False,
            },
            "crosswalk": domain["masterbot_mapping"],
        })
    return {
        "schema": "dreamco.domain_model_recipe_catalog.v2",
        "status": "DESIGN_ONLY_NOT_TRAINED",
        "domain_model_count": len(recipes),
        "total_model_fleet_count": 120,
        "parameter_count_per_model": TARGET,
        "architecture_status": fleet.get("architecture_runtime_status"),
        "recipes": recipes,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    domain_registry = json.loads(DOMAIN_REGISTRY.read_text(encoding="utf-8"))
    fleet = json.loads(FLEET_REGISTRY.read_text(encoding="utf-8"))
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    rendered = json.dumps(build(domain_registry, fleet, policy), indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if not args.output.is_file() or args.output.read_text(encoding="utf-8") != rendered:
            raise SystemExit("domain model recipe catalog is stale; regenerate it")
        print("Validated 55 domain model recipes; no training performed.")
        return 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print("Wrote 55 domain model recipes; training remains blocked pending signed tickets.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
