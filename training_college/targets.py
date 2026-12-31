"""Fail-closed binding to the canonical 65 + 55 independent training targets."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from training_college.core import TrainingContractError

CANONICAL_PARAMETER_TARGET = 54_342_144


def validate_canonical_catalog(
    document: Mapping[str, Any],
) -> tuple[dict[str, Any], ...]:
    if document.get("schema") != "dreamco.canonical_120_division_catalog.v1":
        raise TrainingContractError("unsupported canonical division catalog schema")
    if document.get("canonical_division_count") != 120:
        raise TrainingContractError(
            "canonical catalog must declare exactly 120 divisions"
        )
    rows = document.get("divisions")
    if not isinstance(rows, list) or len(rows) != 120:
        raise TrainingContractError(
            "canonical catalog must contain exactly 120 division rows"
        )
    ids: set[str] = set()
    model_ids: set[str] = set()
    roots: set[str] = set()
    counts = {"masterbot": 0, "domain": 0}
    validated: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            raise TrainingContractError("each canonical division row must be an object")
        division_id, model_id, kind = (
            row.get("division_id"),
            row.get("model_id"),
            row.get("division_type"),
        )
        if not isinstance(division_id, str) or not division_id or division_id in ids:
            raise TrainingContractError("division IDs must be non-empty and unique")
        if not isinstance(model_id, str) or not model_id or model_id in model_ids:
            raise TrainingContractError("model IDs must be non-empty and unique")
        if kind not in counts:
            raise TrainingContractError("division_type must be masterbot or domain")
        if kind == "masterbot" and not division_id.startswith("masterbot-"):
            raise TrainingContractError(
                "MasterBot division IDs must use the canonical masterbot- prefix"
            )
        if kind == "domain" and not division_id.startswith("domain-"):
            raise TrainingContractError(
                "domain division IDs must use the canonical domain- prefix"
            )
        if row.get("model_status") != "SPECIFIED_NOT_TRAINED":
            raise TrainingContractError(
                f"{division_id}: catalog must not claim trained weights"
            )
        if row.get("parameter_count_target") != CANONICAL_PARAMETER_TARGET:
            raise TrainingContractError(
                f"{division_id}: incorrect 54,342,144 parameter target"
            )
        if row.get("training_scope") != "all_model_parameters_full_weight":
            raise TrainingContractError(
                f"{division_id}: full-weight training is required"
            )
        if row.get("independent_initialization") is not True:
            raise TrainingContractError(
                f"{division_id}: independent initialization is required"
            )
        if (
            row.get("shared_trainable_weights") is not False
            or row.get("adapter_only_qualifies") is not False
        ):
            raise TrainingContractError(
                f"{division_id}: shared or adapter-only weights are prohibited"
            )
        artifacts = row.get("artifacts")
        if (
            not isinstance(artifacts, dict)
            or artifacts.get("status") != "PLANNED_PATHS_NOT_CREATED"
        ):
            raise TrainingContractError(
                f"{division_id}: artifact paths must remain explicitly planned"
            )
        root = artifacts.get("root")
        if (
            not isinstance(root, str)
            or not root
            or root in roots
            or Path(root).is_absolute()
            or ".." in Path(root).parts
        ):
            raise TrainingContractError(
                f"{division_id}: artifact root must be unique and repository-relative"
            )
        ids.add(division_id)
        model_ids.add(model_id)
        roots.add(root)
        counts[kind] += 1
        validated.append(dict(row))
    if counts != {"masterbot": 65, "domain": 55}:
        raise TrainingContractError(
            f"canonical target split must be 65 MasterBots + 55 domains; got {counts}"
        )
    return tuple(validated)


def load_canonical_targets(path: str | Path) -> tuple[dict[str, Any], ...]:
    source = Path(path)
    try:
        document = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TrainingContractError(
            f"cannot load canonical division catalog: {exc}"
        ) from exc
    if not isinstance(document, dict):
        raise TrainingContractError("canonical division catalog must be a JSON object")
    return validate_canonical_catalog(document)
