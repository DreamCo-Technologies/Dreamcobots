import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from buddy.certification.train_original_25m import (
    _authorized_training_input,
    train,
)


class Original25MTrainerAuthorizationTests(unittest.TestCase):
    def _fixture(self, root: Path, **overrides):
        train_raw = b"First-party DreamCo synthetic router training fixture. " * 16
        holdout_raw = (
            b"Reserved independent holdout fixture with distinct wording. " * 16
        )
        train_file, holdout_file = root / "train.jsonl", root / "holdout.jsonl"
        train_file.write_bytes(train_raw)
        holdout_file.write_bytes(holdout_raw)
        manifest = {
            "dataset_id": "dreamco-25m-authorization-test",
            "dataset_sha256": "a" * 64,
            "license": "owner-authored-fixture",
            "model_id": "buddy-original-25m",
            "model_revision": "test-revision",
            "train_split_sha256": hashlib.sha256(train_raw).hexdigest(),
            "holdout_split_sha256": hashlib.sha256(holdout_raw).hexdigest(),
            "compute_profile": "local_cpu",
            "max_cost_usd": 0,
            "owner_approved": True,
            "dataset_authorized": True,
            "training_execution_approved": False,
        }
        manifest.update(overrides)
        manifest_file = root / "authorization.json"
        manifest_file.write_text(json.dumps(manifest), encoding="utf-8")
        return train_file, holdout_file, manifest_file

    def test_missing_execution_approval_is_rejected_with_actionable_message(self):
        with tempfile.TemporaryDirectory() as directory:
            train_file, holdout_file, manifest_file = self._fixture(Path(directory))
            with self.assertRaisesRegex(PermissionError, "training_execution_approved"):
                _authorized_training_input(
                    str(train_file), str(holdout_file), str(manifest_file)
                )

    def test_nonzero_budget_is_rejected_with_zero_cost_message(self):
        with tempfile.TemporaryDirectory() as directory:
            train_file, holdout_file, manifest_file = self._fixture(
                Path(directory), training_execution_approved=True, max_cost_usd=0.01
            )
            with self.assertRaisesRegex(PermissionError, "zero-cost"):
                _authorized_training_input(
                    str(train_file), str(holdout_file), str(manifest_file)
                )


class Original25MTrainerTests(unittest.TestCase):
    def test_trainer_requires_all_inputs_before_creating_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = root / "train.txt"
            data.write_bytes(b"local fixture data")
            output = root / "weights"
            with self.assertRaisesRegex(PermissionError, "independent holdout"):
                train(
                    str(data),
                    str(output),
                    steps=1,
                    holdout_data_path=str(root / "missing-holdout.txt"),
                    authorization_path=str(root / "missing-authorization.json"),
                    context=16,
                )
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
