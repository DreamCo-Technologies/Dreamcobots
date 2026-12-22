#!/usr/bin/env python3
"""Project the 65 canonical MasterBot recipes from the authoritative 120-target bundle.

This compatibility command does not define a second architecture or recipe
contract. The 120-target generator remains the single source of truth.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "config" / "masterbot-65-registry.json"
DEFAULT_POLICY = ROOT / "config" / "division-model-45m-offline-policy.json"
DEFAULT_OUTPUT = ROOT / "stages" / "05_model_foundry" / "recipes" / "65_divisions"
FLEET_PATH = ROOT / "config" / "model-fleet-120-registry.json"
BUNDLE_PATH = ROOT / "config" / "generated" / "training-recipes-120.json"
TARGET_PARAMETERS = 54_342_144


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    if not slug:
        raise ValueError("division name must produce a non-empty slug")
    return slug


def estimate_parameter_count(architecture: dict[str, Any]) -> int:
    """Calculate the approved tied-embedding, bias-free decoder formula."""
    fields = (
        "vocab_size",
        "hidden_size",
        "layers",
        "attention_heads",
        "intermediate_size",
        "norms_per_layer",
    )
    values: dict[str, int] = {}
    for field in fields:
        value = architecture.get(field)
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"architecture {field} must be a positive integer")
        values[field] = value
    hidden = values["hidden_size"]
    if hidden % values["attention_heads"] or (
        hidden // values["attention_heads"]
    ) % 2:
        raise ValueError("RoPE attention head dimension must be even")
    if (
        architecture.get("tie_word_embeddings") is not True
        or architecture.get("attention_bias") is not False
        or architecture.get("mlp_bias") is not False
        or architecture.get("normalization") != "rmsnorm"
        or architecture.get("final_norm") is not True
        or architecture.get("positional_embedding") != "rotary_parameter_free"
    ):
        raise ValueError("architecture differs from the APR-021 parameter formula")
    return (
        values["vocab_size"] * hidden
        + values["layers"] * (
            4 * hidden * hidden
            + 3 * hidden * values["intermediate_size"]
            + values["norms_per_layer"] * hidden
        )
        + hidden
    )


def build_recipes(
    registry: dict[str, Any], policy: dict[str, Any]
) -> list[dict[str, Any]]:
    divisions = registry.get("divisions")
    expected = policy.get("expected_masterbot_count", policy.get("expected_division_count"))
    if not isinstance(divisions, list) or len(divisions) != 65 or expected != 65:
        raise ValueError("canonical MasterBot registry must contain exactly 65 models")
    if registry.get("canonical_count") != 65:
        raise ValueError("MasterBot registry canonical_count must equal 65")
    if policy.get("schema") != "dreamco.masterbot_54342144_offline_policy.v1":
        raise ValueError("unsupported APR-021 MasterBot offline policy schema")

    architecture = policy.get("architecture") or {}
    if architecture.get("parameter_target") != TARGET_PARAMETERS:
        raise ValueError("MasterBot policy must use the approved 54,342,144 parameter target")
    if estimate_parameter_count(architecture) != TARGET_PARAMETERS:
        raise ValueError("APR-021 architecture formula must resolve to 54,342,144")
    if policy.get("training", {}).get("training_approved") is True:
        raise ValueError("architecture approval must not be treated as training authorization")

    fleet = json.loads(FLEET_PATH.read_text(encoding="utf-8"))
    models = fleet.get("masterbot_models")
    if not isinstance(models, list) or len(models) != 65:
        raise ValueError("authoritative fleet registry must contain 65 MasterBots")
    by_id = {int(row["masterbot_id"]): row for row in models}
    if len(by_id) != 65:
        raise ValueError("MasterBot model IDs must be unique")

    bundle = json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))
    if bundle.get("schema") != "dreamco.foundry.recipe_bundle.v1":
        raise ValueError("authoritative 120-target recipe bundle is missing or unsupported")
    recipes = [
        row for row in bundle.get("recipes", [])
        if row.get("training_target_kind") == "masterbot"
    ]
    if len(recipes) != 65:
        raise ValueError("120-target recipe bundle must contain exactly 65 MasterBot recipes")

    registry_names = {int(row["id"]): row["name"] for row in divisions}
    if set(registry_names) != set(range(1, 66)):
        raise ValueError("MasterBot IDs must be exactly 1..65")

    for recipe in recipes:
        target_id = recipe.get("training_target_id")
        if not isinstance(target_id, str) or not re.fullmatch(r"\d{3}", target_id):
            raise ValueError("canonical MasterBot recipe must use a three-digit target ID")
        number = int(target_id)
        source = by_id.get(number)
        if not source or source.get("masterbot_name") != registry_names[number]:
            raise ValueError("65-MasterBot registry and 120-target recipe identities differ")
        if (
            recipe.get("model_id") != source.get("model_id")
            or recipe.get("model_status") != "SPECIFIED_NOT_TRAINED"
            or recipe.get("status") != "OWNER_APPROVED_SPECIFICATION_NOT_TRAINED"
            or recipe.get("architecture", {}).get("formula_parameter_count") != TARGET_PARAMETERS
            or recipe.get("architecture", {}).get("training_execution_allowed") is not False
            or recipe.get("tokenizer", {}).get("vocab_size") != 32000
            or recipe.get("tokenizer", {}).get("learned_merges") != 31732
        ):
            raise ValueError(f"MasterBot {target_id} does not match the canonical APR-021 recipe")
    return sorted(recipes, key=lambda row: int(row["training_target_id"]))


def render(recipe: dict[str, Any]) -> str:
    return json.dumps(recipe, indent=2, ensure_ascii=False) + "\n"


def recipe_filename(recipe: dict[str, Any], policy: dict[str, Any]) -> str:
    number = int(recipe["training_target_id"])
    slug = slugify(recipe["training_target_name"])
    pattern = policy["identity"]["division_id_pattern"]
    return pattern.format(
        division_number=number,
        division_slug_upper=slug.upper(),
    ) + ".json"


def write_or_check(
    recipes: list[dict[str, Any]],
    output_dir: Path,
    check: bool,
    policy: dict[str, Any],
) -> int:
    expected_files: set[str] = set()
    for recipe in recipes:
        filename = recipe_filename(recipe, policy)
        expected_files.add(filename)
        path = output_dir / filename
        content = render(recipe)
        if check:
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                raise SystemExit(f"missing or stale canonical MasterBot recipe: {path}")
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
            raise SystemExit(f"unexpected generated MasterBot recipes: {', '.join(extras)}")
    return len(recipes)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    policy = json.loads(args.policy.read_text(encoding="utf-8"))
    recipes = build_recipes(registry, policy)
    count = write_or_check(recipes, args.output, args.check, policy)
    action = "Validated" if args.check else "Projected"
    print(
        f"{action} {count} canonical MasterBot recipes from the 120-target bundle; "
        "no training was started."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
