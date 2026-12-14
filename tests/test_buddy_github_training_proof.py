import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.run_buddy_github_training_proof import run_training_proof


class BuddyGitHubCPUTrainingProofTests(unittest.TestCase):
    def test_real_optimizer_updates_checkpoint_reload_and_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            receipt = run_training_proof(output, epochs=60, seed=20261214)
            self.assertEqual(receipt["status"], "MICRO_MODEL_TRAINED_AND_RELOADED_CI_PROOF")
            self.assertTrue(receipt["run_id"].startswith("buddy-micro-"))
            self.assertEqual(receipt["optimizer_steps"], 60)
            self.assertNotEqual(receipt["initial_weights_sha256"], receipt["final_weights_sha256"])
            self.assertLess(receipt["train"]["loss_after"], receipt["train"]["loss_before"])
            self.assertLess(receipt["validation"]["loss_after"], receipt["validation"]["loss_before"])
            self.assertEqual(receipt["final_weights_sha256"], receipt["reload_weights_sha256"])
                        self.assertFalse(receipt["canonical_120_target"])
            self.assertFalse(receipt["sellable"])
            checkpoint = output / receipt["checkpoint_path"]
            self.assertEqual(hashlib.sha256(checkpoint.read_bytes()).hexdigest(), receipt["checkpoint_sha256"])
            with sqlite3.connect(output / "buddy_evidence.db") as db:
                row = db.execute("SELECT run_id, optimizer_steps, checkpoint_sha256 FROM bootcamp_training_proofs").fetchone()
            self.assertEqual(row[0], receipt["run_id"])
            self.assertEqual(row[1], 60)
            self.assertEqual(row[2], receipt["checkpoint_sha256"])

    def test_invalid_epoch_budget_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                run_training_proof(Path(temp), epochs=0)


if __name__ == "__main__":
    unittest.main()
