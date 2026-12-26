"""Fail-closed architecture and parameter-count contract for the 120-model fleet."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DECISION = ROOT / "config/model-architecture-decision.json"


def count_parameters(architecture: dict[str, Any]) -> int:
    fields = (
        "vocab_size",
        "hidden_size",
        "layers",
        "attention_heads",
        "intermediate_size",
        "norms_per_layer",
    )
    values = {}
    for key in fields:
        value = architecture.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{key} must be a positive integer")
        values[key] = value

    hidden = values["hidden_size"]
    heads = values["attention_heads"]
    if hidden % heads or (hidden // heads) % 2:
        raise ValueError(
            "hidden_size / attention_heads must be an even RoPE head dimension"
        )
    if architecture.get("key_value_heads") != heads:
        raise ValueError(
            "parameter formula requires full multi-head attention with "
            "key_value_heads == attention_heads"
        )
    if architecture.get("tie_word_embeddings") is not True:
        raise ValueError("parameter formula requires tied input/output embeddings")
    if (
        architecture.get("attention_bias") is not False
        or architecture.get("mlp_bias") is not False
    ):
        raise ValueError(
            "parameter formula requires bias-free attention and MLP projections"
        )
    if (
        architecture.get("normalization") != "rmsnorm"
        or architecture.get("final_norm") is not True
    ):
        raise ValueError(
            "parameter formula requires RMSNorm and a final normalization layer"
        )
    if architecture.get("hidden_activation") != "silu":
        raise ValueError(
            "parameter formula requires the three-projection SiLU/SwiGLU feed-forward block"
        )
    if architecture.get("positional_embedding") != "rotary_parameter_free":
        raise ValueError(
            "parameter formula requires parameter-free rotary positional encoding"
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


def inspect_decision(path: Path = DEFAULT_DECISION) -> dict[str, Any]:
    decision = json.loads(path.read_text(encoding="utf-8"))
    if decision.get("schema") != "dreamco.model_architecture_decision.v1":
        raise ValueError("unsupported model architecture decision schema")

    alternatives = decision.get("alternatives")
    if not isinstance(alternatives, list) or len(alternatives) < 2:
        raise ValueError(
            "architecture decision must retain both conflicting alternatives"
        )

    evaluated = []
    for item in alternatives:
        measured = count_parameters(item.get("architecture") or {})
        if item.get("derived_parameter_count") != measured:
            raise ValueError(
                f"declared derived parameter count is wrong for {item.get('id')}"
            )
        evaluated.append({"id": item.get("id"), "derived_parameter_count": measured})
    return {"decision": decision, "evaluated_alternatives": evaluated}


def require_resolved_architecture(path: Path = DEFAULT_DECISION) -> dict[str, Any]:
    report = inspect_decision(path)
    decision = report["decision"]
    if decision.get("status") not in {
        "RESOLVED",
        "OWNER_APPROVED_CANONICAL_MASTERBOT_ARCHITECTURE",
    }:
        counts = ", ".join(
            f"{item['id']}={item['derived_parameter_count']:,}"
            for item in report["evaluated_alternatives"]
        )
        raise PermissionError(
            "model architecture decision is unresolved; optimizer execution is blocked. "
            f"Formula counts: {counts}. Owner resolution is required."
        )

    resolution = decision.get("resolution") or {}
    architecture = resolution.get("architecture") or {}
    target = resolution.get(
        "parameter_count_target", resolution.get("derived_parameter_count")
    )
    formula_count = count_parameters(architecture)
    if (
        isinstance(target, bool)
        or not isinstance(target, int)
        or target != formula_count
    ):
        raise PermissionError(
            "approved architecture parameter target must equal its "
            "independently calculated formula count"
        )
    if (
        decision.get("training_execution_allowed") is not True
        or resolution.get("training_authorized") is False
    ):
        raise PermissionError(
            "architecture is owner-approved, but optimizer execution is blocked "
            "until separate per-model training authorization is recorded"
        )
    return {"architecture": architecture, "parameter_count": formula_count}
