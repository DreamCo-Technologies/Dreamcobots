#!/usr/bin/env python3
"""Generate one fail-closed native full-weight recipe for each of the 120 independent targets."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FOUNDRY_DIR = ROOT / "stages" / "05_model_foundry"
sys.path.insert(0, str(FOUNDRY_DIR))
from local_byte_tokenizer import SPECIAL_TOKENS  # noqa: E402

FLEET_PATH = Path("config/model-fleet-120-registry.json")
DOMAIN_PATH = Path("config/domain-55-training-registry.json")
OUTPUT_DIR = Path("config/generated/training-recipes-120")
PARAMETERS = 45_038_208


def read_json(root: Path, relative: Path) -> tuple[dict[str, Any], bytes]:
    raw = (root / relative).read_bytes()
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError(f"{relative} must contain a JSON object")
    return value, raw


def architecture() -> dict[str, Any]:
    return {
        "family": "decoder_only_transformer",
        "parameters_target": PARAMETERS,
        "parameter_tolerance_fraction": 0.0,
        "estimated_parameters": PARAMETERS,
        "formula_parameter_count": PARAMETERS,
        "parameter_count_method": "formula_plus_runtime_tensor_count",
        "parameter_count_formula": "vocab_size*hidden_size + layers*(4*hidden_size^2 + 3*hidden_size*intermediate_size + norms_per_layer*hidden_size) + (final_norm ? hidden_size : 0)",
        "vocab_size": 512,
        "hidden_size": 384,
        "layers": 19,
        "attention_heads": 8,
        "intermediate_size": 1536,
        "norms_per_layer": 2,
        "tie_word_embeddings": True,
        "attention_bias": False,
        "mlp_bias": False,
        "normalization": "rmsnorm",
        "final_norm": True,
        "positional_embedding": "rotary_parameter_free",
    }


def make_recipe(
    row: dict[str, Any],
    kind: str,
    target_id: str,
    name: str,
    fleet_sha: str,
    domain_sha: str,
) -> dict[str, Any]:
    artifacts = row.get("artifacts") or {}
    if artifacts.get("status") != "PLANNED_PATHS_NOT_CREATED":
        raise ValueError(f"{kind}:{target_id}: artifacts must remain explicitly uncreated")
    required_artifacts = {
        "root", "weights", "tokenizer", "lineage", "optimizer_state",
        "checkpoint", "dataset_manifest", "training_receipt",
        "private_holdout", "evaluation_report",
    }
    if not required_artifacts.issubset(artifacts):
        raise ValueError(f"{kind}:{target_id}: missing planned artifact paths")
    division_id = f"{kind}:{target_id}"
    return {
        "schema": "dreamco.foundry.recipe.v3",
        "status": "RECIPE_ONLY_NATIVE_RUNTIME_IMPLEMENTED",
        "run_name": row["model_id"],
        "model_id": row["model_id"],
        "model_version": row["model_version"],
        "training_target_kind": kind,
        "training_target_id": target_id,
        "training_target_name": name,
        "training_target_registry_sha256": fleet_sha,
        "domain_training_registry_sha256": domain_sha,
        "model_status": "SPECIFIED_NOT_TRAINED",
        "division_name": name,
        "division_id": division_id,
        "seed": row["training_seed"],
        "mode": "scratch",
        "artifact_dir": artifacts["root"],
        "artifacts": artifacts,
        "architecture": architecture(),
        "tokenizer": {
            "algorithm": "DreamCo native byte-fallback tokenizer",
            "vocab_size": 512,
            "division_owned": True,
            "fit_split": "train",
            "special_tokens": list(SPECIAL_TOKENS),
        },
        "packing": {
            "sequence_length": 1024,
            "shard_size_tokens": 5_000_000,
            "dtype": "uint32",
            "train_split": "train",
            "validation_split": "validation",
            "holdout_split": "holdout",
            "cross_division_mixing": False,
        },
        "dataset": {
            "manifest_path": f"data/clean_room/120_targets/{kind}/{target_id}/authorization_manifest.json",
            "division_scope": division_id,
            "required_splits": ["train", "validation", "holdout"],
            "holdout_used_for_training": False,
            "rights_review_required": True,
        },
        "offline_runtime": {
            "backend": "native_pytorch",
            "huggingface_dependencies_allowed": False,
            "network_access_during_optimizer_steps": False,
            "native_runtime_implementation_required": False,
            "training_status": "BLOCKED_UNTIL_LANE_DATA_AND_SIGNED_RUN_TICKET",
        },
        "independent_model_contract": {
            "full_parameter_target": PARAMETERS,
            "parameter_tolerance_fraction": 0.0,
            "independent_initialization": True,
            "independent_full_weights": True,
            "shared_trainable_weights": False,
            "adapter_only_is_not_compliant": True,
        },
    }


def build_recipes(root: Path = ROOT) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    fleet, fleet_raw = read_json(root, FLEET_PATH)
    domains, domain_raw = read_json(root, DOMAIN_PATH)
    fleet_sha = hashlib.sha256(fleet_raw).hexdigest()
    domain_sha = hashlib.sha256(domain_raw).hexdigest()

    masterbots = fleet.get("masterbot_models", [])
    fleet_domains = fleet.get("domain_models", [])
    domain_rows = domains.get("domains", [])
    if len(masterbots) != 65 or len(fleet_domains) != 55 or len(domain_rows) != 55:
        raise ValueError("the canonical training recipe generator requires 65 MasterBots and 55 separate domain models")

    domain_by_id = {row.get("domain_id"): row for row in domain_rows}
    if len(domain_by_id) != 55:
        raise ValueError("domain training registry must contain 55 unique domain IDs")

    recipes: dict[str, dict[str, Any]] = {}
    roots: set[str] = set()
    seeds: set[int] = set()

    for row in masterbots:
        masterbot_id = row.get("masterbot_id")
        if isinstance(masterbot_id, bool) or not isinstance(masterbot_id, int) or not 1 <= masterbot_id <= 65:
            raise ValueError("MasterBot target IDs must be integers from 1 through 65")
        target_id = f"{masterbot_id:03d}"
        name = row["masterbot_name"]
        kind = "masterbot"
        recipe = make_recipe(row, kind, target_id, name, fleet_sha, domain_sha)
        expected_id = f"dreamco/masterbot/{masterbot_id:03d}-{name.lower().replace(' ', '')}-45038208"
        if recipe["model_id"] != expected_id:
            raise ValueError(f"{kind}:{target_id}: model ID does not match the canonical MasterBot identity")
        recipes[f"{kind}-{target_id}.json"] = recipe

    for row in fleet_domains:
        target_id = row.get("domain_id")
        if not isinstance(target_id, str) or not target_id:
            raise ValueError("domain model targets require a stable domain_id")
        canonical = domain_by_id.get(target_id)
        if not canonical:
            raise ValueError(f"domain model {target_id} is absent from the separate 55-domain registry")
        for key in ("model_id", "model_version", "training_seed"):
            if row.get(key) != canonical.get(key):
                raise ValueError(f"domain model {target_id} disagrees with the domain registry for {key}")
        if row.get("artifacts", {}).get("root") != canonical.get("artifacts", {}).get("root"):
            raise ValueError(f"domain model {target_id} has inconsistent independent artifact roots")
        recipe = make_recipe(row, "domain_model", target_id, row["domain_name"], fleet_sha, domain_sha)
        recipes[f"domain-{target_id}.json"] = recipe

    for filename, recipe in recipes.items():
        root_path = recipe["artifact_dir"]
        seed = recipe["seed"]
        if root_path in roots:
            raise ValueError(f"duplicate artifact root in generated recipe {filename}")
        if seed in seeds:
            raise ValueError(f"duplicate training seed in generated recipe {filename}")
        roots.add(root_path)
        seeds.add(seed)

    if len(recipes) != 120:
        raise ValueError(f"expected 120 independent training recipes, got {len(recipes)}")
    index = {
        "schema": "dreamco.training_recipe_index.v1",
        "status": "RECIPE_ONLY_NOT_TRAINED",
        "masterbot_count": 65,
        "domain_model_count": 55,
        "total_training_targets": 120,
        "training_target_registry_sha256": fleet_sha,
        "domain_training_registry_sha256": domain_sha,
        "unique_artifact_roots": len(roots),
        "unique_training_seeds": len(seeds),
        "execution_policy": "NO_TRAINING_WITHOUT_RIGHTS_CLEARED_TARGET_DATA_AND_SIGNED_RUN_TICKET",
        "recipes": [
            {
                "file": filename,
                "training_target_kind": recipe["training_target_kind"],
                "training_target_id": recipe["training_target_id"],
                "model_id": recipe["model_id"],
                "artifact_dir": recipe["artifact_dir"],
                "seed": recipe["seed"],
                "status": "SPECIFIED_NOT_TRAINED",
            }
            for filename, recipe in sorted(recipes.items())
        ],
    }
    return recipes, index


def rendered_files(root: Path = ROOT) -> dict[Path, str]:
    recipes, index = build_recipes(root)
    output: dict[Path, str] = {}
    for filename, recipe in recipes.items():
        output[OUTPUT_DIR / filename] = json.dumps(recipe, indent=2, sort_keys=True) + "\n"
    output[OUTPUT_DIR / "index.json"] = json.dumps(index, indent=2, sort_keys=True) + "\n"
    return output


def check_files(root: Path = ROOT) -> list[str]:
    expected = rendered_files(root)
    errors: list[str] = []
    directory = root / OUTPUT_DIR
    actual = {path.relative_to(root) for path in directory.glob("*.json")} if directory.exists() else set()
    expected_paths = set(expected)
    for path in sorted(expected_paths):
        full = root / path
        if not full.is_file():
            errors.append(f"missing generated recipe: {path}")
        elif full.read_text(encoding="utf-8") != expected[path]:
            errors.append(f"stale generated recipe: {path}")
    for extra in sorted(actual - expected_paths):
        errors.append(f"unexpected generated recipe: {extra}")
    return errors


def write_files(root: Path = ROOT) -> None:
    for relative, content in rendered_files(root).items():
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="write the 120 generated recipes")
    mode.add_argument("--check", action="store_true", help="fail if generated recipes are missing or stale")
    args = parser.parse_args()
    if args.write:
        write_files()
        print("Wrote 120 independent native training recipes; no training was started.")
        return 0
    errors = check_files()
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print("Validated 120 independent native training recipes; no training was started.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
