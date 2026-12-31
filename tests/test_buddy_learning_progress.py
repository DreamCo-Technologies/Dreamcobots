import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_buddy_learning_progress as progress


class BuddyLearningProgressTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.temp_dir.name)
        self.artifacts = self.root / "artifacts"
        self.artifacts.mkdir()
        self.registry = self.root / "registry.json"
        self.registry.write_text(
            json.dumps(
                {
                    "canonical_count": 65,
                    "divisions": [
                        {"id": i, "name": f"Division{i}"} for i in range(1, 66)
                    ],
                }
            ),
            encoding="utf-8",
        )
        self.manifest = self.root / "manifest.json"
        self.manifest.write_text(
            json.dumps(
                {"schema": "dreamco.authorized_training_datasets.v1", "datasets": []}
            ),
            encoding="utf-8",
        )
        self.history = self.root / "history.jsonl"
        self.addCleanup(self.temp_dir.cleanup)

    def temp_dir_factory(self):
        import tempfile

        return tempfile.TemporaryDirectory()

    @property
    def temp_dir(self):
        if not hasattr(self, "_temp_dir"):
            import tempfile

            self._temp_dir = tempfile.TemporaryDirectory()
        return self._temp_dir

    def report(self):
        return progress.build_report(
            self.root, self.artifacts, self.registry, self.manifest, self.history
        )

    def test_empty_evidence_reports_zero_and_does_not_claim_training(self):
        report = self.report()
        self.assertEqual(report["division_count"], 65)
        self.assertEqual(report["divisions_with_verified_checkpoints"], 0)
        self.assertEqual(report["total_verified_optimizer_steps"], 0)
        self.assertEqual(
            report["weight_training_readiness"],
            "BLOCKED_NO_AUTHORIZED_WEIGHT_TRAINING_DATASETS",
        )
        self.assertEqual(
            report["divisions"][0]["status"], "NOT_STARTED_NO_AUTHORIZED_DATASET"
        )
        self.assertEqual(
            report["mastery_claims"], "NOT_ESTABLISHED_BY_TRAINING_METRICS_ALONE"
        )

    def test_tokenizer_reports_real_token_count_and_separates_weights(self):
        corpus = self.root / "bootcamp.jsonl"
        raw = b"buddy bootcamp lesson one\nsecond lesson\n"
        corpus.write_bytes(raw)
        tokenizer = {
            "schema": "dreamco.byte_bpe_tokenizer.v1",
            "training_executed": True,
            "rights_gate_passed": True,
            "holdout_used_for_training": False,
            "model_weight_training_executed": False,
            "vocab_size": 256,
            "merges": [],
            "training_provenance": [
                {"path": "bootcamp.jsonl", "sha256": hashlib.sha256(raw).hexdigest()}
            ],
        }
        path = self.artifacts / "tokenizer.json"
        path.write_text(json.dumps(tokenizer), encoding="utf-8")
        report = self.report()
        item = report["tokenizer"]["artifacts"][0]
        self.assertTrue(item["valid"])
        self.assertEqual(item["training_tokens"], len(raw))
        self.assertEqual(item["examples"], 2)
        self.assertFalse(
            report["tokenizer"]["tokenizer_training_is_model_weight_training"]
        )

    def add_checkpoint(self, division_id, filename, payload=b"real-test-checkpoint"):
        checkpoint = self.artifacts / filename
        checkpoint.write_bytes(payload)
        digest = hashlib.sha256(payload).hexdigest()
        metadata = {
            "schema": "dreamco.model_checkpoint.v1",
            "division_id": division_id,
            "weights_sha256": digest,
            "parameter_count": 54342144,
            "parameter_target": 54342144,
            "total_steps": 25,
            "steps": 25,
            "train_bytes": 4096,
            "validation_loss": 2.1,
            "holdout_loss": 2.3,
            "holdout_used_for_training": False,
            "training_status": "trained_experimental_checkpoint_not_certified",
        }
        checkpoint.with_suffix(checkpoint.suffix + ".json").write_text(
            json.dumps(metadata), encoding="utf-8"
        )
        return checkpoint

    def test_checkpoint_requires_matching_file_hash_and_optimizer_steps(self):
        self.add_checkpoint(1, "division1.pt")
        report = self.report()
        self.assertEqual(report["divisions_with_verified_checkpoints"], 1)
        self.assertEqual(report["total_verified_optimizer_steps"], 25)
        self.assertEqual(report["divisions_with_independent_weight_hashes"], 1)
        self.assertFalse(report["divisions"][0]["mastery_verified"])

    def test_duplicate_hashes_do_not_count_as_independent_models(self):
        self.add_checkpoint(1, "division1.pt")
        self.add_checkpoint(2, "division2.pt")
        report = self.report()
        self.assertEqual(report["divisions_with_verified_checkpoints"], 2)
        self.assertEqual(report["duplicate_weight_hash_count"], 1)
        self.assertEqual(report["divisions_with_independent_weight_hashes"], 0)

    def test_bad_checkpoint_hash_is_not_counted(self):
        checkpoint = self.artifacts / "division1.pt"
        checkpoint.write_bytes(b"checkpoint")
        checkpoint.with_suffix(".pt.json").write_text(
            json.dumps(
                {
                    "schema": "dreamco.model_checkpoint.v1",
                    "division_id": 1,
                    "weights_sha256": "0" * 64,
                    "parameter_count": 54342144,
                    "total_steps": 1,
                }
            ),
            encoding="utf-8",
        )
        report = self.report()
        self.assertEqual(report["verified_checkpoint_count"], 0)
        self.assertTrue(report["warnings"])


if __name__ == "__main__":
    unittest.main()
