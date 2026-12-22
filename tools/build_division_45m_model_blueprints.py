#!/usr/bin/env python3
"""Generate design-only blueprints for the 65 owner-approved MasterBots.

The APR-021 topology is 54,342,144 parameters. This command writes metadata
only; it does not create model weights, authorize compute, or start training.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config/masterbot-65-registry.json"
TARGET_PARAMETERS = 54_342_144

ARCHITECTURE = {
    "family": "decoder_only_transformer",
    "hidden_size": 512,
    "layers": 12,
    "attention_heads": 8,
    "key_value_heads": 8,
    "head_dimension": 64,
    "intermediate_size": 1376,
    "vocabulary_size": 32000,
    "max_sequence_length": 1024,
    "attention": "fused_qkv_multi_head_self_attention_with_rope",
    "feed_forward": "swiglu",
    "normalization": "rmsnorm_pre_norm",
    "linear_biases": False,
    "tied_token_embedding_and_lm_head": True,
    "trainable_absolute_position_embeddings": False,
    "parameter_count_formula": (
        "vocab*hidden + layers*(4*hidden^2 + 3*hidden*intermediate + "
        "2*hidden) + hidden"
    ),
}


def count_parameters(config: dict) -> int:
    hidden = int(config["hidden_size"])
    layers = int(config["layers"])
    intermediate = int(config["intermediate_size"])
    vocab = int(config["vocabulary_size"])
    heads = int(config["attention_heads"])
    if min(hidden, layers, intermediate, vocab, heads) <= 0:
        raise ValueError("architecture dimensions must be positive")
    if hidden % heads != 0:
        raise ValueError("hidden_size must be divisible by attention_heads")
    head_dimension = hidden // heads
    if int(config["head_dimension"]) != head_dimension or head_dimension % 2:
        raise ValueError("head_dimension must match hidden_size / attention_heads and be even for RoPE")
    block = 4 * hidden * hidden + 3 * hidden * intermediate + 2 * hidden
    return vocab * hidden + layers * block + hidden


def build(registry: dict, registry_bytes: bytes) -> dict:
    divisions = registry.get("divisions", [])
    if len(divisions) != 65:
        raise ValueError("canonical MasterBot registry must contain exactly 65 divisions")
    ids = [row.get("id") for row in divisions]
    if sorted(ids) != list(range(1, 66)):
        raise ValueError("division IDs must be unique and cover 1 through 65")
    parameters = count_parameters(ARCHITECTURE)
    if parameters != TARGET_PARAMETERS:
        raise ValueError(f"APR-021 topology formula must equal {TARGET_PARAMETERS:,}")
    digest = hashlib.sha256(
        json.dumps(ARCHITECTURE, sort_keys=True).encode()
    ).hexdigest()
    rows = []
    for division in sorted(divisions, key=lambda item: item["id"]):
        rows.append({
            "division_id": division["id"],
            "division_name": division["name"],
            "model_id": (
                f"buddy-{division['id']:02d}-{division['name'].lower()}-"
                "54342144-research"
            ),
            "architecture": ARCHITECTURE,
            "parameter_count": parameters,
            "parameter_count_millions": round(parameters / 1_000_000, 6),
            "architecture_sha256": digest,
            "training_status": "SPECIFIED_NOT_TRAINED",
            "weights_sha256": None,
            "tokenizer_sha256": None,
            "authorized_dataset_manifest": None,
            "training_approved": False,
            "required_before_training": [
                "item_level_dataset_rights_evidence",
                "division_owner_data_scope_review",
                "train_validation_private_holdout_split_hashes",
                "approved_compute_budget",
                "reproducible_training_config",
                "signed_per_model_run_ticket",
            ],
        })
    return {
        "schema": "dreamco.masterbot_54342144_model_blueprints.v1",
        "status": "OWNER_APPROVED_ARCHITECTURE_BLUEPRINTS_ONLY_NOT_TRAINED",
        "source_registry_sha256": hashlib.sha256(registry_bytes).hexdigest(),
        "target_parameter_count": TARGET_PARAMETERS,
        "actual_parameter_count": parameters,
        "actual_parameter_count_millions": round(parameters / 1_000_000, 6),
        "division_count": len(rows),
        "trained_model_count": 0,
        "blueprints": rows,
        "truth_boundary": (
            "These are design-only blueprints. No model weights, tokenizer, "
            "authorized training corpus, optimizer run, or mastery result is implied. "
            "54,342,144 is a formula-derived target, not a measured runtime tensor count."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "config/generated/masterbot-54342144-model-blueprints.json",
    )
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    raw = REGISTRY.read_bytes()
    output = build(json.loads(raw.decode("utf-8")), raw)
    rendered = json.dumps(output, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if not args.out.exists() or args.out.read_text(encoding="utf-8") != rendered:
            raise SystemExit("54,342,144 MasterBot blueprint output is stale; regenerate it")
        print(
            f"Validated {output['division_count']} blueprints at "
            f"{output['actual_parameter_count']:,} parameters each."
        )
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(rendered, encoding="utf-8")
    print(f"Wrote {output['division_count']} design-only blueprints; no weights trained.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
