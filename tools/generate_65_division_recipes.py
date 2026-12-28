#!/usr/bin/env python3
"""Generate one isolated 54.342M scratch-model recipe for each canonical MasterBot lane.

Generated recipes are plans, not training evidence. They use the implemented
native PyTorch v3 specification path. Every lane remains blocked until signed, rights-cleared
data, a division-owned tokenizer, and a matching signed run ticket are present.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "config" / "masterbot-65-registry.json"
DEFAULT_POLICY = ROOT / "config" / "masterbot-65-offline-policy.json"
DEFAULT_OUTPUT = ROOT / "stages" / "05_model_foundry" / "recipes" / "65_divisions"


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    if not slug:
        raise ValueError("division name must produce a non-empty slug")
    return slug


def estimate_parameter_count(architecture: dict[str, Any]) -> int:
    """Count the declared bias-free, tied-embedding decoder architecture."""
    integer_fields = (
        "vocab_size",
        "hidden_size",
        "layers",
        "attention_heads",
        "intermediate_size",
        "norms_per_layer",
    )
    values: dict[str, int] = {}
    for field in integer_fields:
        value = architecture.get(field)
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"architecture {field} must be a positive integer")
        values[field] = value
    hidden = values["hidden_size"]
    if hidden % values["attention_heads"] != 0:
        raise ValueError("hidden_size must be divisible by attention_heads")
    if (hidden // values["attention_heads"]) % 2:
        raise ValueError("RoPE attention head dimension must be even")
    if architecture.get("tie_word_embeddings") is not True:
        raise ValueError(
            "the exact APR-021 MasterBot formula requires tied input/output embeddings"
        )
    if (
        architecture.get("attention_bias") is not False
        or architecture.get("mlp_bias") is not False
    ):
        raise ValueError(
            "the exact APR-021 formula requires bias-free attention and MLP projections"
        )
    if (
        architecture.get("normalization") != "rmsnorm"
        or architecture.get("final_norm") is not True
    ):
        raise ValueError(
            "the exact APR-021 formula requires RMSNorm and a final normalization layer"
        )
    if (
        architecture.get("key_value_heads") != values["attention_heads"]
        or architecture.get("hidden_activation") != "silu"
    ):
        raise ValueError(
            "APR-021 requires full multi-head attention and SiLU activation"
        )
    if architecture.get("positional_embedding") != "rotary_parameter_free":
        raise ValueError(
            "the APR-021 54M MasterBot formula requires parameter-free rotary positional encoding"
        )
    return (
        values["vocab_size"] * hidden
        + values["layers"]
        * (
            4 * hidden * hidden
            + 3 * hidden * values["intermediate_size"]
            + values["norms_per_layer"] * hidden
        )
        + hidden
    )


def build_planning_recipes(
    registry: dict[str, Any], policy: dict[str, Any]
) -> list[dict[str, Any]]:
    divisions = registry.get("divisions")
    expected = policy.get(
        "expected_masterbot_count", policy.get("expected_division_count")
    )
    if not isinstance(divisions, list) or len(divisions) != expected:
        raise ValueError(
            f"canonical MasterBot registry must contain exactly {expected} models"
        )
    if registry.get("canonical_count") != expected:
        raise ValueError(
            "MasterBot registry canonical_count does not match the offline policy"
        )
    if policy.get("schema") != "dreamco.masterbot_65_offline_policy.v1":
        raise ValueError("unsupported MasterBot APR-021 offline policy schema")

    native_runtime = policy.get("native_runtime", {})
    if (
        native_runtime.get("backend") != "native_pytorch"
        or native_runtime.get("status")
        != "IMPLEMENTED_CODE_CONTRACT_TESTED_NOT_TRAINED"
    ):
        raise ValueError(
            "the native PyTorch runtime must be implemented and code-contract tested before generating 65-lane recipes"
        )

    seen_ids: set[int] = set()
    seen_slugs: set[str] = set()
    recipes: list[dict[str, Any]] = []
    architecture = policy["architecture"]
    identity = policy["identity"]
    formula_parameters = estimate_parameter_count(architecture)
    if (
        architecture.get("parameter_target") != 54342144
        or architecture.get("parameter_tolerance_fraction") != 0
    ):
        raise ValueError(
            "the independent division model contract requires exactly 54,342,144 parameters"
        )
    if (
        formula_parameters != 54342144
        or architecture.get("estimated_parameters") != formula_parameters
    ):
        raise ValueError(
            f"APR-021 architecture formula must resolve to exactly 54,342,144 parameters; got {formula_parameters}"
        )

    for division in divisions:
        if not isinstance(division, dict):
            raise TypeError("every registry division must be an object")
        # The registry `id` is the stable numeric MasterBot identity; legacy recipe field names remain compatible.\n        # Registry id is the stable numeric MasterBot identity; legacy recipe field names remain compatible.
        division_number = division.get("id")
        name = division.get("name")
        if (
            isinstance(division_number, bool)
            or not isinstance(division_number, int)
            or division_number < 1
        ):
            raise ValueError(
                "division IDs must be positive integers (booleans are not valid IDs)"
            )
        if not isinstance(name, str) or not name.strip():
            raise ValueError("division names must be non-empty strings")
        slug = slugify(name)
        if division_number in seen_ids or slug in seen_slugs:
            raise ValueError("division IDs and normalized names must be unique")
        seen_ids.add(division_number)
        seen_slugs.add(slug)

        division_id = identity["division_id_pattern"].format(
            division_number=division_number, division_slug_upper=slug.upper()
        )
        model_id = identity["model_id_pattern"].format(
            division_slug=slug,
            masterbot_slug=slug,
            model_scope="masterbot",
            model_slug=slug,
        )
        run_name = model_id
        artifact_dir = f"artifacts/foundry/65_divisions/{division_id}/54m-v1"
        recipes.append(
            {
                "schema": "dreamco.foundry.masterbot_planning.v1",
                "status": "PLANNING_ONLY_NOT_EXECUTABLE",
                "run_name": run_name,
                "model_id": model_id,
                "model_version": identity["model_version"],
                "division_number": division_number,
                "division_name": name,
                "division_id": division_id,
                "artifact_dir": artifact_dir,
                "mode": "scratch",
                "independent_model_contract": {
                    "full_parameter_target": architecture["parameter_target"],
                    "parameter_tolerance_fraction": architecture[
                        "parameter_tolerance_fraction"
                    ],
                    "independent_initialization": True,
                    "independent_full_weights": True,
                    "shared_trainable_weights": False,
                    "adapter_only_is_not_compliant": True,
                },
                "tokenizer": {
                    "algorithm": policy["tokenizer"]["implementation"],
                    "vocab_size": policy["tokenizer"]["vocab_size"],
                    "learned_merges": policy["tokenizer"]["learned_merges"],
                    "requires_corpus_learned_tokenizer": policy["tokenizer"][
                        "requires_corpus_learned_tokenizer"
                    ],
                    "tokenizer_fit_method": policy["tokenizer"]["fit_method"],
                    "division_owned": True,
                    "fit_split": "train",
                    "special_tokens": policy["tokenizer"]["special_tokens"],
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
                    "parameters_target": architecture["parameter_target"],
                    "parameter_tolerance_fraction": architecture[
                        "parameter_tolerance_fraction"
                    ],
                    "estimated_parameters": formula_parameters,
                    "formula_parameter_count": formula_parameters,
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
                    "key_value_heads": architecture["key_value_heads"],
                    "hidden_activation": architecture["hidden_activation"],
                },
                "pretrain": {"enabled": False, "epochs": 2, "learning_rate": 0.0006},
                "sft": {"enabled": False, "epochs": 2, "learning_rate": 0.0001},
                "dpo": {
                    "enabled": False,
                    "requires_separate_preference_data_authorization": True,
                },
                "dataset": {
                    "manifest_path": "data/clean_room/authorization_manifest.json",
                    "division_scope": division_id,
                    "required_splits": ["train", "validation", "holdout"],
                    "holdout_used_for_training": False,
                    "rights_review_required": True,
                },
                "native_runtime": native_runtime,
                "offline_runtime": {
                    "backend": "native_pytorch",
                    "huggingface_dependencies_allowed": False,
                    "network_access_during_optimizer_steps": False,
                    "native_runtime_implementation_required": False,
                    "training_status": "BLOCKED_UNTIL_LANE_DATA_AND_SIGNED_RUN_TICKET",
                },
                "seed": 42000 + division_number,
                "release": {
                    "checkpoint_format": "safetensors",
                    "checkpoint_sha256_required": True,
                    "tokenizer_sha256_required": True,
                    "independent_holdout_required": True,
                    "independent_attestation_required": True,
                    "automatic_promotion": False,
                },
            }
        )

    required_ids = set(range(1, expected + 1))
    if seen_ids != required_ids:
        missing = sorted(required_ids - seen_ids)
        unexpected = sorted(seen_ids - required_ids)
        raise ValueError(
            f"division IDs must be exactly 1..{expected}; missing={missing}, unexpected={unexpected}"
        )
    return recipes


def build_recipes(
    registry: dict[str, Any], policy: dict[str, Any], root: Path = ROOT
) -> list[dict[str, Any]]:
    """Generate the canonical v3 MasterBot subset; never authorize optimization.

    The older division planning projection is deliberately not loadable by the
    native trainer. Canonical identities and independent artifact roots come
    from the same 120-target registry/owner decision as the v3 bundle.
    """
    if __package__:
        from .generate_120_target_training_recipes import (
            architecture_for,
            make_recipe,
            tokenizer_for,
        )
    else:
        from generate_120_target_training_recipes import (
            architecture_for,
            make_recipe,
            tokenizer_for,
        )

    plans = build_planning_recipes(registry, policy)
    fleet = json.loads(
        (root / "config/model-fleet-120-registry.json").read_text(encoding="utf-8")
    )
    domains = json.loads(
        (root / "config/domain-55-training-registry.json").read_text(encoding="utf-8")
    )
    decision = json.loads(
        (root / "config/model-architecture-decision.json").read_text(encoding="utf-8")
    )
    rows = fleet.get("masterbot_models", [])
    if (
        len(rows) != 65
        or len(fleet.get("domain_models", [])) != 55
        or len(domains.get("domains", [])) != 55
    ):
        raise ValueError("expected the independent 65+55 model registry")
    if (
        not fleet.get("version")
        or not domains.get("version")
        or policy.get("architecture_decision_id") != "APR-021"
    ):
        raise ValueError(
            "canonical model families and APR-021 require versioned registries"
        )
    by_id = {row.get("masterbot_id"): row for row in rows}
    if any(not isinstance(key, int) or isinstance(key, bool) for key in by_id) or set(
        by_id
    ) != set(range(1, 66)):
        raise ValueError("canonical MasterBot fleet IDs must be exactly 1..65")
    architecture = architecture_for("masterbot", fleet, decision)
    tokenizer = tokenizer_for("masterbot", policy, {})
    recipes = []
    for plan in plans:
        number = plan["division_number"]
        row = by_id[number]
        name = plan["division_name"]
        target_id = f"{number:03d}"
        expected_model_id = (
            f"dreamco/masterbot/{target_id}-{name.lower().replace(' ', '')}-54342144"
        )
        if (
            row.get("masterbot_name") != name
            or row.get("training_seed") != 42000 + number
            or row.get("model_id") != expected_model_id
            or row.get("model_status") != "SPECIFIED_NOT_TRAINED"
            or row.get("parameter_count_target") != 54_342_144
        ):
            raise ValueError(
                f"masterbot {target_id} registry identity differs from the APR-021 lane"
            )
        recipe = make_recipe(
            row,
            "masterbot",
            target_id,
            name,
            str(fleet["version"]),
            str(domains["version"]),
            dict(architecture),
            dict(tokenizer),
        )
        recipes.append(recipe)
    if len({row["artifact_dir"] for row in recipes}) != 65:
        raise ValueError("MasterBot artifact roots must be independent")
    return recipes


def render(recipe: dict[str, Any]) -> str:
    return json.dumps(recipe, indent=2, ensure_ascii=False) + "\n"


def write_or_check(recipes: list[dict[str, Any]], output_dir: Path, check: bool) -> int:
    expected_files: set[str] = set()
    for recipe in recipes:
        filename = (
            f"masterbot-{recipe['training_target_id']}.json"
            if recipe.get("schema") == "dreamco.foundry.recipe.v3"
            else f"{recipe['division_id']}.json"
        )
        expected_files.add(filename)
        path = output_dir / filename
        content = render(recipe)
        if check:
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                raise SystemExit(f"missing or stale division recipe: {path}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
    if check:
        actual_files = (
            {path.name for path in output_dir.glob("*.json")}
            if output_dir.exists()
            else set()
        )
        extras = sorted(actual_files - expected_files)
        if extras:
            raise SystemExit(
                f"unexpected generated division recipes: {', '.join(extras)}"
            )
    return len(recipes)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    policy = json.loads(args.policy.read_text(encoding="utf-8"))
    recipes = build_recipes(registry, policy)
    count = write_or_check(recipes, args.output_dir, args.check)
    print(
        f"{'verified' if args.check else 'generated'} {count} isolated 54.342M MasterBot recipes"
    )
    print(
        "Recipes are plans, not training evidence; signed lane authorization and isolated compute are still required."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
