"""Fail-closed PyTorch image classifier worker bound to Buddy's canonical gate.

This worker evaluates the signed five-prerequisite gate itself. Callers cannot
supply a boolean or hand-built authorization object to start training.
"""
from __future__ import annotations

import hashlib
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Mapping

from buddy.training.training_gate import (
    GateResult,
    TrainingReadinessGate,
    trusted_key_fingerprints_from_env,
)

_REQUIRED_GATES = (
    "authorized_datasets",
    "private_holdouts",
    "signed_training_ticket",
    "compute_authorization",
    "verified_training_worker",
)


class VisionTrainingError(RuntimeError):
    """Raised when a vision training run fails its authorization or execution contract."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validate_manifest(manifest: Mapping[str, Any]) -> None:
    if manifest.get("dataset_status") != "APPROVED":
        raise VisionTrainingError("dataset must be approved by the trusted provenance service")
    if manifest.get("signature_status") != "VERIFIED":
        raise VisionTrainingError("dataset provenance signature must be verified")
    if manifest.get("training_permission") is not True:
        raise VisionTrainingError("dataset training permission is not approved")
    if manifest.get("commercial_use_permission") is not True:
        raise VisionTrainingError("commercial-use permission is not approved")
    if not isinstance(manifest.get("division_id"), str) or not manifest["division_id"].strip():
        raise VisionTrainingError("dataset manifest must bind a canonical division_id")
    splits = manifest.get("split_sha256s")
    required = ("train", "validation", "private_holdout")
    if not isinstance(splits, Mapping) or any(name not in splits for name in required):
        raise VisionTrainingError("train, validation, and private_holdout hashes are required")
    hashes = [splits[name] for name in required]
    if any(not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value) for value in hashes):
        raise VisionTrainingError("all dataset splits require valid lowercase SHA-256 hashes")
    if len(set(hashes)) != 3:
        raise VisionTrainingError("all dataset splits require distinct SHA-256 hashes")
    if manifest.get("private_holdout_locked") is not True:
        raise VisionTrainingError("private holdout must be locked from training and tuning")


def _validate_gate(gate_result: GateResult, dataset_manifest: Mapping[str, Any]) -> None:
    """Validate the canonical gate result and bind it to this exact dataset target/splits."""
    if not isinstance(gate_result, GateResult) or gate_result.unlocked is not True:
        raise VisionTrainingError("canonical TrainingReadinessGate did not authorize execution")
    checks = gate_result.checks
    missing = [
        name for name in _REQUIRED_GATES
        if not isinstance(checks.get(name), Mapping) or checks[name].get("passed") is not True
    ]
    if missing:
        raise VisionTrainingError("five-prerequisite gate failed: " + ", ".join(missing))
    split_hashes = dataset_manifest["split_sha256s"]
    if checks["authorized_datasets"].get("sha256") != split_hashes.get("train"):
        raise VisionTrainingError("canonical gate training-data hash does not match the dataset manifest")
    if checks["private_holdouts"].get("sha256") != split_hashes.get("private_holdout"):
        raise VisionTrainingError("canonical gate private-holdout hash does not match the dataset manifest")
    if dataset_manifest.get("division_id") != gate_result.target_id:
        raise VisionTrainingError("canonical gate target does not match the dataset division_id")
    if checks["authorized_datasets"].get("manifest_sha256") != dataset_manifest.get("manifest_sha256"):
        raise VisionTrainingError("caller dataset manifest is not the independently verified signed manifest")
    for field in ("dataset_id", "dataset_version", "model_id"):
        verified_value = checks["authorized_datasets"].get(field)
        if verified_value is not None and dataset_manifest.get(field) != verified_value:
            raise VisionTrainingError(f"caller dataset manifest {field} does not match the signed manifest")




def _validate_loader_binding(
    loader: Any, *, split_name: str, expected_sha256: str,
    expected_path: str, expected_manifest_sha256: str,
    target_id: str, workspace_root: str | Path,
) -> None:
    """Require each loader's dataset to bind to the exact gate-verified split bytes."""
    dataset = getattr(loader, "dataset", None)
    binding = getattr(dataset, "dreamco_split_binding", None)
    if not isinstance(binding, Mapping):
        raise VisionTrainingError(f"{split_name} loader dataset is missing its verified split binding")
    expected = {
        "split_name": split_name,
        "target_id": target_id,
        "sha256": expected_sha256,
        "source_path": expected_path,
        "manifest_sha256": expected_manifest_sha256,
    }
    if any(binding.get(key) != value for key, value in expected.items()):
        raise VisionTrainingError(f"{split_name} loader is not bound to the gate-verified dataset split")
    root = Path(workspace_root).resolve(strict=True)
    source = root / expected_path
    if source.is_symlink():
        raise VisionTrainingError(f"{split_name} loader source cannot be a symlink")
    resolved = source.resolve(strict=True)
    if root not in resolved.parents or not resolved.is_file():
        raise VisionTrainingError(f"{split_name} loader source must be a regular file inside the workspace")
    if _sha256(resolved) != expected_sha256:
        raise VisionTrainingError(f"{split_name} loader source bytes do not match the verified split hash")


def _validate_device(device: str) -> None:
    if not isinstance(device, str) or not device.strip():
        raise VisionTrainingError("an authorized device string is required")
    if device != "cpu":
        raise VisionTrainingError(
            "vision worker currently accepts CPU only; accelerator execution requires a signed device allowlist in the canonical worker policy"
        )


def train_image_classifier(
    *,
    model: Any,
    train_loader: Any,
    private_holdout_loader: Any,
    optimizer: Any,
    criterion: Any,
    dataset_manifest: Mapping[str, Any],
    readiness_config_path: str | Path,
    source_commit_sha: str,
    estimated_cost_usd: float,
    estimated_gpu_hours: float,
    checkpoint_path: str | Path,
    workspace_root: str | Path = ".",
    epochs: int = 1,
    device: str = "cpu",
) -> dict[str, Any]:
    """Train full model parameters only after this worker verifies all five prerequisites."""
    _validate_manifest(dataset_manifest)
    gate_result = TrainingReadinessGate(
        workspace_root,
        trusted_key_sha256=trusted_key_fingerprints_from_env(),
    ).evaluate(
        dataset_manifest["division_id"],
        readiness_config_path,
        source_commit_sha=source_commit_sha,
        estimated_cost_usd=estimated_cost_usd,
        estimated_gpu_hours=estimated_gpu_hours,
    )
    _validate_gate(gate_result, dataset_manifest)
    _validate_device(device)
    if train_loader is private_holdout_loader or getattr(train_loader, "dataset", None) is getattr(private_holdout_loader, "dataset", None):
        raise VisionTrainingError("training and private holdout loaders must use distinct dataset instances")
    checks = gate_result.checks
    manifest_sha = checks["authorized_datasets"]["manifest_sha256"]
    _validate_loader_binding(
        train_loader, split_name="train",
        expected_sha256=checks["authorized_datasets"]["sha256"],
        expected_path=checks["authorized_datasets"]["path"],
        expected_manifest_sha256=manifest_sha,
        target_id=gate_result.target_id, workspace_root=workspace_root,
    )
    _validate_loader_binding(
        private_holdout_loader, split_name="private_holdout",
        expected_sha256=checks["private_holdouts"]["sha256"],
        expected_path=checks["private_holdouts"]["path"],
        expected_manifest_sha256=manifest_sha,
        target_id=gate_result.target_id, workspace_root=workspace_root,
    )
    if isinstance(epochs, bool) or not isinstance(epochs, int) or not 1 <= epochs <= 100:
        raise VisionTrainingError("epochs must be an integer from 1 to 100")
    if model is None or optimizer is None or criterion is None or train_loader is None or private_holdout_loader is None:
        raise VisionTrainingError("model, optimizer, criterion, and both data loaders are required")
    parameters = list(model.parameters())
    if not parameters or not all(parameter.requires_grad for parameter in parameters):
        raise VisionTrainingError("all model parameters must be trainable; adapter-only training is not accepted")
    try:
        import torch
    except ImportError as exc:
        raise VisionTrainingError("PyTorch is required by the authorized vision worker") from exc

    model.to(device)
    train_losses: list[float] = []
    for _ in range(epochs):
        model.train()
        total_loss = 0.0
        batches = 0
        for batch in train_loader:
            if not isinstance(batch, (tuple, list)) or len(batch) < 2:
                raise VisionTrainingError("each training batch must contain images and labels")
            images, labels = batch[0].to(device), batch[1].to(device)
            optimizer.zero_grad(set_to_none=True)
            logits = model(images)
            loss = criterion(logits, labels)
            if not torch.isfinite(loss):
                raise VisionTrainingError("non-finite training loss")
            loss.backward()
            optimizer.step()
            total_loss += float(loss.detach().cpu().item())
            batches += 1
        if batches == 0:
            raise VisionTrainingError("training loader produced no batches")
        train_losses.append(total_loss / batches)

    # The evaluator receives the holdout only after optimization is complete.
    from buddy.evaluation.vision_evaluator import evaluate_classifier
    evaluation = evaluate_classifier(model, private_holdout_loader, device=device, criterion=criterion)

    destination = Path(checkpoint_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=destination.name + ".", suffix=".tmp", dir=destination.parent
    )
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        torch.save(model.state_dict(), temporary)
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)

    return {
        "schema": "dreamco.vision_training_receipt.v1",
        "status": "TRAINED_UNRELEASED",
        "dataset_id": dataset_manifest.get("dataset_id"),
        "dataset_version": dataset_manifest.get("dataset_version"),
        "dataset_manifest_sha256": dataset_manifest.get("manifest_sha256"),
        "division_id": gate_result.target_id,
        "model_id": dataset_manifest.get("model_id"),
        "worker_identity": gate_result.checks["verified_training_worker"].get("worker_id"),
        "compute_authorization_id": gate_result.checks["compute_authorization"].get("approval_id"),
        "training_ticket_expires_at": gate_result.checks["signed_training_ticket"].get("expires_at"),
        "epochs": epochs,
        "train_loss_by_epoch": train_losses,
        "private_holdout_evaluation": evaluation,
        "checkpoint_path": str(destination),
        "checkpoint_sha256": _sha256(destination),
        "full_weight_training": True,
        "release_approved": False,
        "production_ready": False,
        "note": "A separate signed evaluation, security review, and release approval are required.",
    }


