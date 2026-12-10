from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import torch
from torch import nn

from media_studio.core.checkpoint_loader import (
    CheckpointVerificationError,
    load_verified_checkpoint,
    sha256_file,
)


class CheckpointLoaderContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_loads_only_hash_verified_exact_tensor_state(self):
        source = nn.Linear(2, 1)
        checkpoint = self.root / "weights.pt"
        torch.save(source.state_dict(), checkpoint)
        target = nn.Linear(2, 1)
        report = load_verified_checkpoint(target, checkpoint, sha256_file(checkpoint))
        self.assertEqual(report["status"], "loaded_verified")
        self.assertTrue(torch.equal(source.weight, target.weight))
        self.assertTrue(torch.equal(source.bias, target.bias))

    def test_rejects_wrong_digest_before_loading(self):
        checkpoint = self.root / "weights.pt"
        torch.save(nn.Linear(2, 1).state_dict(), checkpoint)
        with self.assertRaisesRegex(CheckpointVerificationError, "sha256_mismatch"):
            load_verified_checkpoint(nn.Linear(2, 1), checkpoint, "0" * 64)

    def test_rejects_unexpected_or_missing_state_keys(self):
        checkpoint = self.root / "weights.pt"
        torch.save({"weight": torch.ones(1, 2)}, checkpoint)
        with self.assertRaisesRegex(CheckpointVerificationError, "checkpoint_keys_mismatch"):
            load_verified_checkpoint(nn.Linear(2, 1), checkpoint, sha256_file(checkpoint))

    def test_rejects_non_finite_tensor_values(self):
        checkpoint = self.root / "weights.pt"
        torch.save({"weight": torch.tensor([[float("nan"), 0.0]]), "bias": torch.zeros(1)}, checkpoint)
        with self.assertRaisesRegex(CheckpointVerificationError, "checkpoint_non_finite_tensor"):
            load_verified_checkpoint(nn.Linear(2, 1), checkpoint, sha256_file(checkpoint))


if __name__ == "__main__":
    unittest.main()
