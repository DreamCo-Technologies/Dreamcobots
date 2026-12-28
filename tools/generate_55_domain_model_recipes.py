"""Generate deterministic, blocked-until-authorized recipes for 55 domain models."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DOMAIN_REGISTRY = ROOT / "config/domain-55-training-registry.json"
FLEET_REGISTRY = ROOT / "config/model-fleet-120-registry.json"
OUTPUT = ROOT / "config/generated/domain-55-model-recipes.json"
TARGET = 45_038_208


def count_parameters(architecture: dict[str, Any]) -> int:
    h = int(architecture["hidden_size"])
    layers = int(architecture["layers"])
    intermediate = int(architecture["intermediate_size"])
    vocab = int(architecture["vocab_size"])
    norms = int(architecture["norms_per_layer"])
    return vocab * h + layers * (4 * h * h + 3 * h * intermediate + norms * h) + h


def build(domain_registry: dict[str, Any], fleet: dict[str, Any]) -> dict[str, Any]:
    domains = domain_registry.get("domains", [])
    architecture = dict(fleet.get("legacy_45m_architecture_fixture", {}))
    if domain_registry.get("canonical_count") != 55 or len(domains) != 55:
        raise ValueError(
            "domain model registry must contain exactly 55 domain profiles"
        )
    if (
        fleet.get("canonical_model_count") != 120
        or len(fleet.get("masterbot_models", [])) != 65
    ):
        raise ValueError(
            "canonical model fleet must contain 65 MasterBots and 55 domains"
        )
    if (
        architecture.get("status") != "LEGACY_NONCANONICAL_45M_TEST_FIXTURE_ONLY"
        or fleet.get("domain_architecture_status")
        != "SEPARATE_SPECIFICATION_OWNER_APPROVAL_REQUIRED"
        or count_parameters(architecture) != TARGET
        or architecture.get("formula_parameter_count") != TARGET
    ):
        raise ValueError(
            "architecture formula must resolve to exactly 45,038,208 parameters"
        )
    architecture.update(
        {
            "canonical": False,
            "architecture_resolution_status": "DOMAIN_ARCHITECTURE_OWNER_APPROVAL_REQUIRED",
            "training_execution_allowed": False,
        }
    )
    seen_ids: set[str] = set()
    seen_roots: set[str] = set()
    recipes = []
    for domain in sorted(domains, key=lambda row: row["domain_id"]):
        model_id = domain.get("model_id")
        root = (domain.get("artifacts") or {}).get("root")
        if not isinstance(model_id, str) or model_id in seen_ids:
            raise ValueError("domain model IDs must be present and unique")
        if not isinstance(root, str) or root in seen_roots:
            raise ValueError("domain model artifact roots must be present and unique")
        if (
            domain.get("parameter_count_target") != TARGET
            or domain.get("shared_trainable_weights") is not False
        ):
            raise ValueError(
                f"{domain.get('domain_id')} does not satisfy the independent full-weight target"
            )
        seen_ids.add(model_id)
        seen_roots.add(root)
        recipes.append(
            {
                "schema": "dreamco.domain_model_recipe.v1",
                "domain_id": domain["domain_id"],
                "domain_name": domain["domain_name"],
                "model_id": model_id,
                "model_version": domain["model_version"],
                "model_scope": "domain",
                "status": "RECIPE_ONLY_BLOCKED_UNTIL_ARCHITECTURE_APPROVAL_DATA_RIGHTS_AND_RUN_TICKET",
                "architecture": architecture,
                "parameter_count_target": TARGET,
                "parameter_count_tolerance": 0,
                "training_scope": "all_model_parameters_full_weight",
                "shared_trainable_weights": False,
                "adapter_only_qualifies": False,
                "tokenizer": {
                    "schema": "dreamco.local_byte_tokenizer.v3",
                    "vocab_size": 512,
                    "algorithm": "deterministic_byte_level_bpe_with_byte_fallback",
                    "learned_merges": 244,
                    "requires_corpus_learned_tokenizer": True,
                    "fit_method": "train_split_only",
                    "artifact_path": str(Path(root) / domain["artifacts"]["tokenizer"]),
                    "domain_owned": True,
                    "training_split_only": True,
                },
                "dataset": {
                    "manifest_path": None,
                    "rights_status": "NOT_REVIEWED",
                    "training_approved": False,
                    "train_validation_private_holdout_required": True,
                    "holdout_used_for_training": False,
                },
                "training": {
                    "run_ticket": None,
                    "compute_approval": None,
                    "training_status": "NOT_STARTED",
                    "checkpoint_path": str(Path(root) / domain["artifacts"]["weights"]),
                    "training_receipt_path": str(
                        Path(root) / domain["artifacts"]["training_receipt"]
                    ),
                },
                "crosswalk": domain["masterbot_mapping"],
            }
        )
    return {
        "schema": "dreamco.domain_model_recipe_catalog.v1",
        "status": "DESIGN_ONLY_NOT_TRAINED",
        "domain_model_count": len(recipes),
        "parameter_count_per_model": TARGET,
        "architecture_status": fleet.get("domain_architecture_status"),
        "recipes": recipes,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    domain_registry = json.loads(DOMAIN_REGISTRY.read_text(encoding="utf-8"))
    fleet = json.loads(FLEET_REGISTRY.read_text(encoding="utf-8"))
    rendered = (
        json.dumps(build(domain_registry, fleet), indent=2, ensure_ascii=False) + "\n"
    )
    if args.check:
        if (
            not args.output.is_file()
            or args.output.read_text(encoding="utf-8") != rendered
        ):
            raise SystemExit("domain model recipe catalog is stale; regenerate it")
        print("Validated 55 domain model recipes; no training performed.")
        return 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print("Wrote 55 design-only domain model recipes; no weights trained.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
