#!/usr/bin/env python3
"""Run a tiny, real CPU next-token training proof for Buddy Bootcamp.

This is an educational CI smoke model only. It is NOT one of the canonical
120 models, is not the 54,342,144-parameter architecture, and is not sellable.
Production division training must use the signed Foundry manifest/ticket path.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sqlite3
import time
from pathlib import Path
from typing import Any

import torch
from torch import nn


class MicroNextTokenModel(nn.Module):
    """Small GRU language model for verifying actual optimizer-driven learning."""

    def __init__(
        self, vocab_size: int = 16, embedding_size: int = 16, hidden_size: int = 32
    ):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, embedding_size)
        self.recurrent = nn.GRU(embedding_size, hidden_size, batch_first=True)
        self.output = nn.Linear(hidden_size, vocab_size)

    def forward(self, input_ids: torch.Tensor) -> torch.Tensor:
        embedded = self.embedding(input_ids)
        hidden, _ = self.recurrent(embedded)
        return self.output(hidden)


def _state_sha256(model: nn.Module) -> str:
    digest = hashlib.sha256()
    for name, tensor in sorted(model.state_dict().items()):
        digest.update(name.encode("utf-8"))
        digest.update(b"\\0")
        digest.update(tensor.detach().cpu().contiguous().numpy().tobytes())
        digest.update(b"\\0")
    return digest.hexdigest()


def _dataset(
    seed: int, count: int, length: int = 12, vocab_size: int = 16
) -> tuple[torch.Tensor, torch.Tensor]:
    """Generate original synthetic modular-successor sequences, never external data."""
    generator = torch.Generator(device="cpu").manual_seed(seed)
    starts = torch.randint(0, vocab_size, (count, 1), generator=generator)
    offsets = torch.arange(length + 1).view(1, -1)
    sequences = (starts + offsets) % vocab_size
    return sequences[:, :-1].long(), sequences[:, 1:].long()


def _evaluate(
    model: nn.Module, inputs: torch.Tensor, targets: torch.Tensor
) -> dict[str, float]:
    model.eval()
    with torch.inference_mode():
        logits = model(inputs)
        loss = nn.functional.cross_entropy(
            logits.reshape(-1, logits.shape[-1]), targets.reshape(-1)
        )
        accuracy = (logits.argmax(dim=-1) == targets).float().mean()
    return {
        "cross_entropy": float(loss.item()),
        "next_token_accuracy": float(accuracy.item()),
    }


def _record_sqlite(path: Path, receipt: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS bootcamp_training_proofs (
                run_id TEXT PRIMARY KEY,
                model_id TEXT NOT NULL,
                initial_weights_sha256 TEXT NOT NULL,
                final_weights_sha256 TEXT NOT NULL,
                checkpoint_sha256 TEXT NOT NULL,
                train_loss_before REAL NOT NULL,
                train_loss_after REAL NOT NULL,
                holdout_loss REAL NOT NULL,
                holdout_accuracy REAL NOT NULL,
                optimizer_steps INTEGER NOT NULL,
                receipt_sha256 TEXT NOT NULL,
                created_at_utc TEXT NOT NULL
            )
        """
        )
        connection.execute(
            """
            INSERT INTO bootcamp_training_proofs
            (run_id, model_id, initial_weights_sha256, final_weights_sha256,
             checkpoint_sha256, train_loss_before, train_loss_after,
             holdout_loss, holdout_accuracy, optimizer_steps, receipt_sha256,
             created_at_utc)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                receipt["run_id"],
                receipt["model_id"],
                receipt["initial_weights_sha256"],
                receipt["final_weights_sha256"],
                receipt["checkpoint_sha256"],
                receipt["train"]["loss_before"],
                receipt["train"]["loss_after"],
                receipt["holdout"]["cross_entropy"],
                receipt["holdout"]["next_token_accuracy"],
                receipt["optimizer_steps"],
                receipt["receipt_sha256"],
                receipt["created_at_utc"],
            ),
        )


def run_training_proof(
    output_dir: Path, *, epochs: int = 60, seed: int = 20261214
) -> dict[str, Any]:
    if epochs < 1 or epochs > 200:
        raise ValueError("epochs must be between 1 and 200")
    torch.set_num_threads(1)
    torch.manual_seed(seed)

    train_x, train_y = _dataset(seed + 1, 192)
    validation_x, validation_y = _dataset(seed + 2, 32)
    holdout_x, holdout_y = _dataset(seed + 3, 32)

    model = MicroNextTokenModel()
    initial_hash = _state_sha256(model)
    train_before = _evaluate(model, train_x, train_y)
    validation_before = _evaluate(model, validation_x, validation_y)

    optimizer = torch.optim.AdamW(model.parameters(), lr=0.025, weight_decay=0.0)
    optimizer_steps = 0
    model.train()
    for _ in range(epochs):
        optimizer.zero_grad(set_to_none=True)
        logits = model(train_x)
        loss = nn.functional.cross_entropy(
            logits.reshape(-1, logits.shape[-1]), train_y.reshape(-1)
        )
        if not torch.isfinite(loss):
            raise RuntimeError("non-finite training loss; refusing evidence")
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
        optimizer.step()
        optimizer_steps += 1

    train_after = _evaluate(model, train_x, train_y)
    validation_after = _evaluate(model, validation_x, validation_y)
    holdout = _evaluate(model, holdout_x, holdout_y)
    final_hash = _state_sha256(model)
    if final_hash == initial_hash:
        raise RuntimeError("model parameters did not change; training proof failed")
    if not train_after["cross_entropy"] < train_before["cross_entropy"]:
        raise RuntimeError("training loss did not improve; training proof failed")
    if not validation_after["cross_entropy"] < validation_before["cross_entropy"]:
        raise RuntimeError("validation loss did not improve; training proof failed")

    output_dir.mkdir(parents=True, exist_ok=True)
    checkpoint_path = output_dir / "buddy-micro-next-token.pt"
    torch.save(
        {
            "state_dict": model.state_dict(),
            "model_config": {
                "vocab_size": 16,
                "embedding_size": 16,
                "hidden_size": 32,
                "architecture": "GRU next-token educational micro-model",
            },
        },
        checkpoint_path,
    )
    checkpoint_hash = hashlib.sha256(checkpoint_path.read_bytes()).hexdigest()

    restored = MicroNextTokenModel()
    payload = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    restored.load_state_dict(payload["state_dict"], strict=True)
    restored_hash = _state_sha256(restored)
    if restored_hash != final_hash:
        raise RuntimeError("checkpoint reload does not reproduce the trained weights")
    restored_holdout = _evaluate(restored, holdout_x, holdout_y)
    if restored_holdout != holdout:
        raise RuntimeError(
            "reloaded checkpoint holdout metrics differ from in-memory model"
        )

    run_id = f"buddy-micro-{seed}-{checkpoint_hash[:12]}"
    receipt: dict[str, Any] = {
        "schema": "dreamco.buddy.github_cpu_training_proof.v1",
        "status": "MICRO_MODEL_TRAINED_AND_RELOADED_CI_PROOF",
        "run_id": run_id,
        "model_id": "dreamco/bootcamp/micro-next-token-ci-proof",
        "model_scope": "educational_micro_model_not_canonical_division_model",
        "canonical_120_target": False,
        "sellable": False,
        "architecture": {
            "type": "GRU",
            "vocab_size": 16,
            "embedding_size": 16,
            "hidden_size": 32,
        },
        "parameter_count": sum(parameter.numel() for parameter in model.parameters()),
        "dataset": {
            "source": "programmatically_generated_synthetic_modular_successor_sequences",
            "external_data_used": False,
            "private_or_user_data_used": False,
            "training_examples": len(train_x),
            "validation_examples": len(validation_x),
            "holdout_examples": len(holdout_x),
            "sequence_length": int(train_x.shape[1]),
            "split_seeds": {
                "train": seed + 1,
                "validation": seed + 2,
                "holdout": seed + 3,
            },
        },
        "train": {
            "loss_before": train_before["cross_entropy"],
            "loss_after": train_after["cross_entropy"],
        },
        "validation": {
            "loss_before": validation_before["cross_entropy"],
            "loss_after": validation_after["cross_entropy"],
        },
        "holdout": holdout,
        "optimizer_steps": optimizer_steps,
        "optimizer": {
            "name": "AdamW",
            "steps": optimizer_steps,
            "epochs": epochs,
            "seed": seed,
        },
        "initial_weights_sha256": initial_hash,
        "final_weights_sha256": final_hash,
        "checkpoint_path": checkpoint_path.name,
        "checkpoint_sha256": checkpoint_hash,
        "reload_weights_sha256": restored_hash,
        "reload_verified": restored_hash == final_hash,
        "compute": {
            "device": "cpu",
            "github_actions_run_id": os.environ.get("GITHUB_RUN_ID"),
            "commit_sha": os.environ.get("GITHUB_SHA", "local-uncommitted"),
            "python": platform.python_version(),
            "torch": torch.__version__,
        },
        "created_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "limitations": [
            "This proves GitHub-hosted CPU execution can perform a real optimizer update on a tiny educational model.",
            "It does not prove the canonical 54,342,144-parameter model has trained.",
            "It does not train, certify, or change any of the 120 independent division targets.",
            "It is not a commercially releasable model; the synthetic task is only a pipeline smoke test.",
            "This SHA-256 receipt is integrity evidence, not an Ed25519 signature or independent certification.",
        ],
    }
    receipt_bytes = json.dumps(
        receipt, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    receipt["receipt_sha256"] = hashlib.sha256(receipt_bytes).hexdigest()
    receipt_path = output_dir / "training-proof-receipt.json"
    receipt_path.write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    _record_sqlite(output_dir / "buddy_evidence.db", receipt)
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir", type=Path, default=Path("artifacts/buddy-github-training-proof")
    )
    parser.add_argument("--epochs", type=int, default=60)
    parser.add_argument("--seed", type=int, default=20261214)
    args = parser.parse_args()
    receipt = run_training_proof(args.output_dir, epochs=args.epochs, seed=args.seed)
    print(
        json.dumps(
            {
                "status": receipt["status"],
                "model_id": receipt["model_id"],
                "parameter_count": receipt["parameter_count"],
                "optimizer_steps": receipt["optimizer"]["steps"],
                "train_loss_before": receipt["train"]["loss_before"],
                "train_loss_after": receipt["train"]["loss_after"],
                "holdout_accuracy": receipt["holdout"]["next_token_accuracy"],
                "checkpoint_sha256": receipt["checkpoint_sha256"],
                "reload_verified": receipt["reload_verified"],
                "canonical_120_target": receipt["canonical_120_target"],
                "sellable": receipt["sellable"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
