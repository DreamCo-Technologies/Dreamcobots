#!/usr/bin/env python3
"""Generate one fail-closed native full-weight recipe for each independent fleet target.

The 65 MasterBots use owner-approved APR-021 architecture. The 55 Domain Models
retain a separate 45,038,208 parameter target, but their topology remains subject
to owner approval. Recipes are specifications only; this command never trains.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FOUNDRY_DIR = ROOT / "stages" / "05_model_foundry"
sys.path.insert(0, str(FOUNDRY_DIR))
from local_byte_tokenizer import SPECIAL_TOKENS

FLEET_PATH = Path("config/model-fleet-120-registry.json")
DOMAIN_PATH = Path("config/domain-55-training-registry.json")
DECISION_PATH = Path("config/model-architecture-decision.json")
MASTERBOT_POLICY_PATH = Path("config/masterbot-65-offline-policy.json")
DOMAIN_POLICY_PATH = Path("config/division-model-training-policy.json")
OUTPUT_DIR = Path("config/generated/training-recipes-120")
MASTERBOT_PARAMETERS = 54_342_144
DOMAIN_PARAMETERS = 45_038_208
PARAMETER_TARGETS_BY_FAMILY = {
    "masterbot": MASTERBOT_PARAMETERS,
    "domain_model": DOMAIN_PARAMETERS,
}


def read_json(root: Path, relative: Path) -> dict[str, Any]:
    value = json.loads((root / relative).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise TypeError(f"{relative} must contain a JSON object")
    return value


def count_parameters(architecture: dict[str, Any]) -> int:
    required = (
        "vocab_size",
        "hidden_size",
        "layers",
        "attention_heads",
        "intermediate_size",
        "norms_per_layer",
    )
    values: dict[str, int] = {}
    for field in required:
        value = architecture.get(field)
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"architecture {field} must be a positive integer")
        values[field] = value
    hidden = values["hidden_size"]
    if hidden % values["attention_heads"] or (hidden // values["attention_heads"]) % 2:
        raise ValueError(
            "architecture must use divisible attention heads and an even RoPE head dimension"
        )
    return (
        values["vocab_size"] * hidden
        + values["layers"]
        * (
            4 * hidden * hidden
            + 3 * hidden * values["intermediate_size"]
            + values["norms_per_layer"] * hidden
        )
        + (hidden if architecture.get("final_norm") is True else 0)
    )


def architecture_for(
    kind: str,
    fleet: dict[str, Any],
    decision: dict[str, Any],
) -> dict[str, Any]:
    if kind == "masterbot":
        resolution = decision.get("resolution") or {}
        architecture = dict(resolution.get("architecture") or {})
        formula = decision.get("parameter_count_formula")
        measured = count_parameters(architecture)
        if (
            decision.get("status") != "OWNER_APPROVED_CANONICAL_MASTERBOT_ARCHITECTURE"
            or resolution.get("decision_id") != "APR-021"
            or resolution.get("status") != "OWNER_APPROVED"
            or resolution.get("training_authorized") is not False
            or decision.get("training_execution_allowed") is not False
            or measured != MASTERBOT_PARAMETERS
            or resolution.get("derived_parameter_count") != MASTERBOT_PARAMETERS
        ):
            raise ValueError(
                "APR-021 must remain owner-approved at exactly 54,342,144 parameters with training disabled"
            )
        architecture.update(
            {
                "family": "decoder_only_transformer",
                "canonical": True,
                "architecture_resolution_status": "OWNER_APPROVED",
                "architecture_decision_id": "APR-021",
                "training_execution_allowed": False,
                "parameters_target": MASTERBOT_PARAMETERS,
                "parameter_tolerance_fraction": 0,
                "estimated_parameters": measured,
                "formula_parameter_count": measured,
                "parameter_count_method": "formula_plus_runtime_tensor_count",
                "parameter_count_formula": formula,
                "parameter_count_conflict": {
                    "registered_target": MASTERBOT_PARAMETERS,
                    "canonical_topology_formula_count": MASTERBOT_PARAMETERS,
                    "absolute_difference": 0,
                    "status": "RESOLVED_BY_EXPLICIT_OWNER_APPROVAL",
                },
                "sequence_length": 1024,
            }
        )
        return architecture

    if kind == "domain_model":
        legacy = dict(fleet.get("legacy_45m_architecture_fixture") or {})
        recorded = next(
            (
                row.get("architecture", {})
                for row in decision.get("alternatives", [])
                if row.get("id") == "APR-020"
                and row.get("status") == "LEGACY_NONCANONICAL_TEST_FIXTURE_ONLY"
            ),
            {},
        )
        for field, expected in (
            ("key_value_heads", legacy.get("attention_heads")),
            ("hidden_activation", "silu"),
        ):
            if (
                recorded.get(field) != expected
                or legacy.get(field, expected) != expected
            ):
                raise ValueError(f"legacy domain candidate has inconsistent {field}")
            legacy[field] = recorded[field]
        measured = count_parameters(legacy)
        if (
            legacy.get("status") != "LEGACY_NONCANONICAL_45M_TEST_FIXTURE_ONLY"
            or measured != DOMAIN_PARAMETERS
            or legacy.get("formula_parameter_count") != DOMAIN_PARAMETERS
        ):
            raise ValueError(
                "the separate domain-model candidate must remain a noncanonical 45,038,208-parameter fixture"
            )
        legacy.update(
            {
                "canonical": False,
                "architecture_resolution_status": "DOMAIN_ARCHITECTURE_OWNER_APPROVAL_REQUIRED",
                "domain_architecture_status": "SEPARATE_SPECIFICATION_OWNER_APPROVAL_REQUIRED",
                "training_execution_allowed": False,
                "parameters_target": DOMAIN_PARAMETERS,
                "parameter_tolerance_fraction": 0,
                "estimated_parameters": measured,
                "formula_parameter_count": measured,
                "parameter_count_method": "formula_plus_runtime_tensor_count",
                "parameter_count_formula": decision.get("parameter_count_formula"),
                "sequence_length": 1024,
            }
        )
        return legacy

    raise ValueError(f"unsupported training target family: {kind}")


def tokenizer_for(
    kind: str, masterbot_policy: dict[str, Any], domain_policy: dict[str, Any]
) -> dict[str, Any]:
    policy = masterbot_policy if kind == "masterbot" else domain_policy
    tokenizer = policy.get("tokenizer") or {}
    expected_vocab, expected_merges = (
        (32000, 31732) if kind == "masterbot" else (512, 244)
    )
    if (
        tokenizer.get("vocab_size") != expected_vocab
        or tokenizer.get("learned_merges") != expected_merges
    ):
        raise ValueError(
            f"{kind} tokenizer policy must use {expected_vocab} vocabulary entries and {expected_merges} learned merges"
        )
    return {
        "algorithm": "DreamCo native byte-level BPE tokenizer with full UTF-8 byte fallback",
        "vocab_size": expected_vocab,
        "learned_merges": expected_merges,
        "requires_corpus_learned_tokenizer": True,
        "tokenizer_fit_method": "deterministic_byte_level_bpe_train_split_only",
        "division_owned": True,
        "fit_split": "train",
        "special_tokens": list(SPECIAL_TOKENS),
    }


def make_recipe(
    row: dict[str, Any],
    kind: str,
    target_id: str,
    name: str,
    fleet_version: str,
    domain_version: str,
    architecture: dict[str, Any],
    tokenizer: dict[str, Any],
) -> dict[str, Any]:
    artifacts = row.get("artifacts") or {}
    if artifacts.get("status") != "PLANNED_PATHS_NOT_CREATED":
        raise ValueError(
            f"{kind}:{target_id}: artifacts must remain explicitly uncreated"
        )
    required_artifacts = {
        "root",
        "weights",
        "tokenizer",
        "lineage",
        "optimizer_state",
        "checkpoint",
        "dataset_manifest",
        "training_receipt",
        "private_holdout",
        "evaluation_report",
    }
    if not required_artifacts.issubset(artifacts):
        raise ValueError(f"{kind}:{target_id}: missing planned artifact paths")
    target_parameters = PARAMETER_TARGETS_BY_FAMILY[kind]
    architecture_status = architecture["architecture_resolution_status"]
    if kind == "masterbot":
        recipe_status = "OWNER_APPROVED_SPECIFICATION_NOT_TRAINED"
        training_status = "BLOCKED_UNTIL_LANE_DATA_AND_SIGNED_RUN_TICKET"
    else:
        recipe_status = "DOMAIN_ARCHITECTURE_OWNER_APPROVAL_REQUIRED_NOT_TRAINED"
        training_status = "BLOCKED_UNTIL_DOMAIN_ARCHITECTURE_APPROVAL_AND_LANE_DATA_AND_SIGNED_RUN_TICKET"
    division_id = f"{kind}:{target_id}"
    return {
        "schema": "dreamco.foundry.recipe.v3",
        "status": recipe_status,
        "run_name": row["model_id"],
        "model_id": row["model_id"],
        "model_version": row["model_version"],
        "training_target_kind": kind,
        "training_target_id": target_id,
        "training_target_name": name,
        "training_target_registry_version": fleet_version,
        "domain_training_registry_version": domain_version,
        "model_status": "SPECIFIED_NOT_TRAINED",
        "division_name": name,
        "division_id": division_id,
        "seed": row["training_seed"],
        "mode": "scratch",
        "artifact_dir": artifacts["root"],
        "artifacts": artifacts,
        "architecture": architecture,
        "tokenizer": tokenizer,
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
            "training_status": training_status,
        },
        "independent_model_contract": {
            "full_parameter_target": target_parameters,
            "canonical_formula_parameter_count": architecture[
                "formula_parameter_count"
            ],
            "architecture_resolution_status": architecture_status,
            "parameter_count_conflict": 0 if kind == "masterbot" else None,
            "training_execution_allowed": False,
            "parameter_tolerance_fraction": 0,
            "independent_initialization": True,
            "independent_full_weights": True,
            "shared_trainable_weights": False,
            "adapter_only_is_not_compliant": True,
        },
    }


def build_recipes(
    root: Path = ROOT,
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    fleet = read_json(root, FLEET_PATH)
    domains = read_json(root, DOMAIN_PATH)
    decision = read_json(root, DECISION_PATH)
    masterbot_policy = read_json(root, MASTERBOT_POLICY_PATH)
    domain_policy = read_json(root, DOMAIN_POLICY_PATH)
    fleet_version = str(fleet.get("version", ""))
    domain_version = str(domains.get("version", ""))
    if not fleet_version or not domain_version:
        raise ValueError("both 120-target registries must declare explicit versions")
    if (
        fleet.get("parameter_count_targets_by_family") != PARAMETER_TARGETS_BY_FAMILY
        or masterbot_policy.get("architecture_decision_id") != "APR-021"
        or masterbot_policy.get("architecture", {}).get("parameter_target")
        != MASTERBOT_PARAMETERS
        or domain_policy.get("student_size", {}).get("initial_parameter_target")
        != DOMAIN_PARAMETERS
    ):
        raise ValueError(
            "family-specific model targets and policies must agree with the canonical registry"
        )

    masterbots = fleet.get("masterbot_models", [])
    fleet_domains = fleet.get("domain_models", [])
    domain_rows = domains.get("domains", [])
    if len(masterbots) != 65 or len(fleet_domains) != 55 or len(domain_rows) != 55:
        raise ValueError(
            "the canonical training recipe generator requires 65 MasterBots and 55 separate domain models"
        )

    domain_by_id = {row.get("domain_id"): row for row in domain_rows}
    if len(domain_by_id) != 55:
        raise ValueError("domain training registry must contain 55 unique domain IDs")

    recipes: dict[str, dict[str, Any]] = {}
    roots: set[str] = set()
    seeds: set[int] = set()
    masterbot_arch = architecture_for("masterbot", fleet, decision)
    domain_arch = architecture_for("domain_model", fleet, decision)
    masterbot_tokenizer = tokenizer_for("masterbot", masterbot_policy, domain_policy)
    domain_tokenizer = tokenizer_for("domain_model", masterbot_policy, domain_policy)

    for row in masterbots:
        masterbot_id = row.get("masterbot_id")
        if (
            isinstance(masterbot_id, bool)
            or not isinstance(masterbot_id, int)
            or not 1 <= masterbot_id <= 65
        ):
            raise ValueError("MasterBot target IDs must be integers from 1 through 65")
        target_id = f"{masterbot_id:03d}"
        name = row["masterbot_name"]
        if (
            row.get("parameter_count_target") != MASTERBOT_PARAMETERS
            or row.get("training_seed") != 42000 + masterbot_id
            or row.get("model_status") != "SPECIFIED_NOT_TRAINED"
        ):
            raise ValueError(
                f"masterbot:{target_id}: registry target must match APR-021 and remain not trained"
            )
        expected_id = f"dreamco/masterbot/{masterbot_id:03d}-{name.lower().replace(' ', '')}-54342144"
        if row.get("model_id") != expected_id:
            raise ValueError(
                f"masterbot:{target_id}: model ID does not match the APR-021 canonical identity"
            )
        recipe = make_recipe(
            row,
            "masterbot",
            target_id,
            name,
            fleet_version,
            domain_version,
            masterbot_arch,
            masterbot_tokenizer,
        )
        recipes[f"masterbot-{target_id}.json"] = recipe

    for index, row in enumerate(fleet_domains, start=1):
        target_id = row.get("domain_id")
        if not isinstance(target_id, str) or not target_id:
            raise ValueError("domain model targets require a stable domain_id")
        canonical = domain_by_id.get(target_id)
        if not canonical:
            raise ValueError(
                f"domain model {target_id} is absent from the separate 55-domain registry"
            )
        for key in (
            "model_id",
            "model_version",
            "training_seed",
            "parameter_count_target",
        ):
            if row.get(key) != canonical.get(key):
                raise ValueError(
                    f"domain model {target_id} disagrees with the domain registry for {key}"
                )
        if (
            row.get("parameter_count_target") != DOMAIN_PARAMETERS
            or row.get("training_seed") != 52000 + index
            or row.get("model_status") != "SPECIFIED_NOT_TRAINED"
        ):
            raise ValueError(
                f"domain_model:{target_id}: domain target must remain separate and not trained"
            )
        if row.get("artifacts", {}).get("root") != canonical.get("artifacts", {}).get(
            "root"
        ):
            raise ValueError(
                f"domain model {target_id} has inconsistent independent artifact roots"
            )
        mapping = canonical.get("masterbot_mapping", {})
        if row.get("masterbot_mapping") != mapping:
            raise ValueError(
                f"domain model {target_id} disagrees with the domain registry crosswalk"
            )
        if mapping.get("mapping_status") not in {
            "approved_exact_name_match",
            "approved_collaborator_mapping",
        }:
            raise ValueError(
                f"domain model {target_id} requires an approved crosswalk relationship"
            )
        if mapping["mapping_status"] == "approved_collaborator_mapping" and (
            mapping.get("relationship") != "collaborator"
            or not mapping.get("collaborator_masterbot_ids")
        ):
            raise ValueError(
                f"domain model {target_id} requires an approved collaborator identity"
            )
        recipe = make_recipe(
            row,
            "domain_model",
            target_id,
            row["domain_name"],
            fleet_version,
            domain_version,
            domain_arch,
            domain_tokenizer,
        )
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
        raise ValueError(
            f"expected 120 independent training recipes, got {len(recipes)}"
        )
    index = {
        "schema": "dreamco.training_recipe_index.v1",
        "status": "MASTERBOT_ARCHITECTURE_APPROVED_DOMAIN_ARCHITECTURE_REVIEW_REQUIRED_NOT_TRAINED",
        "masterbot_count": 65,
        "domain_model_count": 55,
        "total_training_targets": 120,
        "parameter_count_targets_by_family": PARAMETER_TARGETS_BY_FAMILY,
        "masterbot_architecture_decision_id": "APR-021",
        "masterbot_architecture_status": "OWNER_APPROVED_TRAINING_NOT_AUTHORIZED",
        "domain_architecture_status": "SEPARATE_SPECIFICATION_OWNER_APPROVAL_REQUIRED",
        "training_execution_allowed": False,
        "training_target_registry_version": fleet_version,
        "domain_training_registry_version": domain_version,
        "unique_artifact_roots": len(roots),
        "unique_training_seeds": len(seeds),
        "execution_policy": "NO_OPTIMIZER_EXECUTION_UNTIL_RIGHTS_CLEARED_TARGET_DATA_SIGNED_RUN_TICKET_COMPUTE_APPROVAL_AND_DOMAIN_ARCHITECTURE_APPROVAL",
        "recipes": [
            {
                "file": filename,
                "training_target_kind": recipe["training_target_kind"],
                "training_target_id": recipe["training_target_id"],
                "model_id": recipe["model_id"],
                "artifact_dir": recipe["artifact_dir"],
                "seed": recipe["seed"],
                "parameter_count_target": recipe["independent_model_contract"][
                    "full_parameter_target"
                ],
                "status": recipe["status"],
            }
            for filename, recipe in sorted(recipes.items())
        ],
    }
    return recipes, index


def render_bundle(root: Path = ROOT) -> dict[str, Any]:
    recipes, index = build_recipes(root)
    return {
        "schema": "dreamco.foundry.recipe_bundle.v1",
        "status": "RECIPE_ONLY_NOT_TRAINED",
        "execution_policy": "NO_TRAINING_UNTIL_MASTERBOT_RIGHTS_CLEARED_DATA_SIGNED_RUN_TICKET_COMPUTE_APPROVAL_AND_DOMAIN_ARCHITECTURE_APPROVAL",
        "index": index,
        "recipes": [recipe for _, recipe in sorted(recipes.items())],
    }


def output_path(root: Path = ROOT) -> Path:
    return root / "config/generated/training-recipes-120.json"


def check_file(root: Path = ROOT) -> list[str]:
    expected = json.dumps(render_bundle(root), indent=2, sort_keys=True) + "\n"
    target = output_path(root)
    if not target.is_file():
        return [
            f"missing generated 120-target training recipe bundle: {target.relative_to(root)}"
        ]
    actual = target.read_text(encoding="utf-8")
    if actual != expected:
        diff = list(
            difflib.unified_diff(
                actual.splitlines(),
                expected.splitlines(),
                fromfile="committed",
                tofile="generated",
                lineterm="",
            )
        )
        summary = f"stale generated 120-target training recipe bundle: {target.relative_to(root)}"
        summary += f" (committed_sha256={hashlib.sha256(actual.encode()).hexdigest()}, generated_sha256={hashlib.sha256(expected.encode()).hexdigest()})"
        return [summary, *diff[:80]]
    return []


def write_file(root: Path = ROOT) -> None:
    target = output_path(root)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(render_bundle(root), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--write",
        action="store_true",
        help="write the generated 120-target recipe bundle",
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="fail if the generated recipe bundle is missing or stale",
    )
    args = parser.parse_args()
    if args.write:
        write_file()
        print("Wrote the 120-target native recipe bundle; no training was started.")
        return 0
    errors = check_file()
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print("Validated the 120-target native recipe bundle; no training was started.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
