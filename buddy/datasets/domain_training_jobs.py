"""Create evidence-bound training job requests for the 55 independent domain models.

This module creates manifests only. It never starts training or marks a model trained.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from buddy.datasets.hub import DatasetHub, DatasetPolicyError

ROOT = Path(__file__).resolve().parents[2]
DOMAIN_REGISTRY = ROOT / "config" / "domain-55-training-registry.json"
TARGET_PARAMETERS = 54_342_144


def get_domain_model_identity(domain_id: str) -> dict[str, Any]:
    payload = json.loads(DOMAIN_REGISTRY.read_text(encoding="utf-8"))
    domains = payload.get("domains", [])
    if payload.get("canonical_count") != 55 or len(domains) != 55:
        raise DatasetPolicyError(
            "The canonical domain model registry must contain exactly 55 entries"
        )
    matches = [row for row in domains if row.get("domain_id") == domain_id]
    if len(matches) != 1:
        raise DatasetPolicyError(
            f"Unknown or duplicate domain model identity: {domain_id}"
        )
    identity = matches[0]
    if (
        identity.get("parameter_count_target") != TARGET_PARAMETERS
        or identity.get("parameter_count_tolerance") != 0
        or identity.get("training_scope") != "all_model_parameters_full_weight"
        or identity.get("shared_trainable_weights") is not False
        or identity.get("adapter_only_qualifies") is not False
    ):
        raise DatasetPolicyError(
            "Domain model does not satisfy the independent 54,342,144 full-weight contract"
        )
    return identity


def create_domain_training_job(
    dataset_hub: DatasetHub,
    dataset_id: str,
    domain_id: str,
    compute_approval_id: str,
    max_steps: int = 100,
    output_dir: str | Path = "artifacts/domain-training-jobs",
    tested_commit_sha: str = "",
) -> dict[str, Any]:
    card = dataset_hub.get(dataset_id)
    if not card:
        raise DatasetPolicyError("Dataset not found")
    if (
        card.get("training_approved") is not True
        or card.get("rights_status") != "VERIFIED"
    ):
        raise DatasetPolicyError("Domain dataset is not approved for training")
    if card.get("holdout") or card.get("data_plane") == "evaluation_only_holdout":
        raise DatasetPolicyError("Evaluation holdouts can never enter training")
    if card.get("domain_id") != domain_id:
        raise DatasetPolicyError("Dataset is not assigned to this domain model")
    if not card.get("content_sha256") or not card.get("object_path"):
        raise DatasetPolicyError(
            "A content-addressed domain dataset object is required"
        )
    splits = card.get("split_manifest") or {}
    if not all(
        re.fullmatch(r"[0-9a-f]{64}", str(splits.get(key, "")))
        for key in ("train_sha256", "validation_sha256", "test_sha256")
    ):
        raise DatasetPolicyError(
            "Pinned train, validation and isolated test split hashes are required"
        )
    if not compute_approval_id.strip():
        raise DatasetPolicyError("An explicit compute budget approval ID is required")
    if not 1 <= int(max_steps) <= 100000:
        raise DatasetPolicyError("max_steps must be between 1 and 100000")
    if tested_commit_sha and not re.fullmatch(r"[0-9a-f]{40}", tested_commit_sha):
        raise DatasetPolicyError(
            "tested_commit_sha must be a full immutable Git commit SHA"
        )
    identity = get_domain_model_identity(domain_id)
    holdout_id = str(card.get("private_holdout_dataset_id", "")).strip()
    if not holdout_id:
        raise DatasetPolicyError(
            "A separate private holdout is required for this domain"
        )
    holdout = dataset_hub.get(holdout_id)
    if not holdout:
        raise DatasetPolicyError("Referenced private domain holdout was not found")
    holdout_splits = holdout.get("split_manifest") or {}
    if (
        holdout.get("domain_id") != domain_id
        or holdout.get("data_plane") != "evaluation_only_holdout"
        or holdout.get("holdout") is not True
        or holdout.get("training_approved") is not False
        or holdout.get("evaluation_approved") is not True
        or holdout.get("rights_status") != "VERIFIED"
        or holdout.get("privacy_review") != "PASSED"
        or not str(holdout.get("rights_evidence", "")).strip()
        or not holdout.get("object_path")
        or holdout.get("object_path") == card.get("object_path")
        or holdout_splits.get("test_sha256") == splits.get("test_sha256")
    ):
        raise DatasetPolicyError(
            "Private holdout must be separate, evaluation-only, rights-approved and domain-owned"
        )
    payload = {
        "schema": "dreamco.domain_model_training_job.v1",
        "job_id": "domain-train-" + uuid.uuid4().hex[:16],
        "created_at": datetime.now(UTC).isoformat(),
        "model_scope": "domain",
        "domain_id": domain_id,
        "domain_name": identity["domain_name"],
        "model_id": identity["model_id"],
        "model_version": identity["model_version"],
        "target_parameter_count": TARGET_PARAMETERS,
        "training_scope": "all_model_parameters_full_weight",
        "adapter_only": False,
        "dataset_id": dataset_id,
        "dataset_version": card["version"],
        "dataset_sha256": card["content_sha256"],
        "dataset_object_path": card["object_path"],
        "split_manifest": splits,
        "dataset_card_sha256": hashlib.sha256(
            json.dumps(card, sort_keys=True).encode()
        ).hexdigest(),
        "tokenizer_artifact": str(
            Path(identity["artifacts"]["root"]) / identity["artifacts"]["tokenizer"]
        ),
        "checkpoint_root": identity["artifacts"]["root"],
        "private_holdout": {
            "dataset_id": holdout_id,
            "content_sha256": holdout["content_sha256"],
            "test_sha256": holdout_splits["test_sha256"],
            "data_plane": "evaluation_only_holdout",
            "training_worker_receives_holdout_path": False,
        },
        "compute_approval_id": compute_approval_id,
        "tested_commit_sha": tested_commit_sha,
        "training_config": {
            "max_steps": int(max_steps),
            "target_parameter_count": TARGET_PARAMETERS,
            "train_all_parameters": True,
            "adapter_only": False,
            "seed_required": True,
            "checkpoint_hashes_required": True,
            "measured_parameter_count_required": True,
        },
        "status": "APPROVED_REQUEST_READY_FOR_EXPLICIT_RUN",
        "execution_status": "NOT_EXECUTED",
        "weights_updated": False,
    }
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    path = root / f"{payload['job_id']}.json"
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    payload["manifest_path"] = str(path)
    return payload
