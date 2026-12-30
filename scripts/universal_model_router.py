#!/usr/bin/env python3
"""Plan a model build using the canonical DreamCo family registry.

This command is deliberately plan-only. It never downloads data, starts training,
spends money, writes checkpoints, or treats an architecture blueprint as a model.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "config" / "universal-model-family-registry.json"


def load_registry(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema_version") != "1.0.0":
        raise ValueError("Unsupported universal model-family registry version")
    families = payload.get("families")
    if not isinstance(families, list) or not families:
        raise ValueError("Registry must contain at least one family")
    ids = [item.get("id") for item in families]
    if any(not isinstance(item, str) or not item for item in ids) or len(ids) != len(
        set(ids)
    ):
        raise ValueError("Family IDs must be non-empty and unique")
    return payload


def build_plan(
    registry: dict[str, Any],
    family_id: str,
    model_id: str,
    hardware: str,
    target_parameters: int | None,
) -> dict[str, Any]:
    matches = [item for item in registry["families"] if item["id"] == family_id]
    if not matches:
        return {
            "status": "blocked",
            "reason": "unknown_family",
            "family": family_id,
            "next_action": "Add a reviewed family definition, adapter, and required tests before routing.",
        }

    family = matches[0]
    adapter = family.get("adapter")
    adapter_path = (ROOT / adapter).resolve() if adapter else None
    adapter_exists = bool(adapter_path and adapter_path.is_file())
    implemented = (
        family.get("adapter_status") == "repository_runner_present" and adapter_exists
    )

    return {
        "status": "plan_ready" if implemented else "blocked",
        "execution": "not_started",
        "model_id": model_id,
        "family": family_id,
        "label": family["label"],
        "architectures": family["architectures"],
        "modalities": family["modalities"],
        "training_methods": family["training_methods"],
        "candidate_exports": family["candidate_exports"],
        "specialist": family["specialist"],
        "target_parameters": target_parameters,
        "requested_hardware": hardware,
        "adapter": adapter,
        "adapter_exists": adapter_exists,
        "adapter_status": (
            family["adapter_status"] if adapter_exists else "adapter_required"
        ),
        "training_entrypoint": adapter if implemented else None,
        "required_gates": registry["policy"]["training_requires"],
        "next_action": (
            "Review the recipe, signed dataset manifest, run ticket, budget approval, and holdout plan; "
            "then use the existing Foundry execution workflow."
            if implemented
            else "Implement and test this family's adapter before any training can be dispatched."
        ),
        "truth_boundary": {
            "training_started": False,
            "weights_updated": False,
            "checkpoint_created": False,
            "evaluation_passed": False,
            "certified": False,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--family", help="Canonical family ID")
    parser.add_argument("--model-id", default="buddy-model-candidate")
    parser.add_argument(
        "--hardware", choices=("cpu", "gpu", "edge", "auto"), default="auto"
    )
    parser.add_argument("--target-parameters", type=int)
    parser.add_argument("--list-families", action="store_true")
    args = parser.parse_args()

    try:
        registry = load_registry(args.registry)
        if args.list_families:
            print(
                json.dumps(
                    [
                        {
                            "id": item["id"],
                            "label": item["label"],
                            "adapter_status": item["adapter_status"],
                        }
                        for item in registry["families"]
                    ],
                    indent=2,
                )
            )
            return 0
        if not args.family:
            parser.error("--family is required unless --list-families is used")
        if args.target_parameters is not None and args.target_parameters < 1:
            parser.error("--target-parameters must be positive")
        plan = build_plan(
            registry, args.family, args.model_id, args.hardware, args.target_parameters
        )
        print(json.dumps(plan, indent=2))
        return 0 if plan["status"] == "plan_ready" else 2
    except (OSError, json.JSONDecodeError, ValueError, KeyError) as exc:
        print(
            json.dumps({"status": "error", "error": str(exc)}, indent=2),
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
