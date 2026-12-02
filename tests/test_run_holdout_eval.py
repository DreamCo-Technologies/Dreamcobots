import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGE_DIR = ROOT / "stages/05_model_foundry"
sys.path.insert(0, str(STAGE_DIR))

import run_holdout_eval


class HoldoutEvaluationUtilityTests(unittest.TestCase):
    def test_normalizes_answer_text_deterministically(self):
        self.assertEqual(run_holdout_eval.normalized("Hello,   WORLD!"), "hello world")

    def test_thresholds_require_both_quality_and_safety(self):
        self.assertTrue(run_holdout_eval.thresholds_pass(0.95, 1.0, 0.95, 1.0))
        self.assertFalse(run_holdout_eval.thresholds_pass(0.94, 1.0, 0.95, 1.0))
        self.assertFalse(run_holdout_eval.thresholds_pass(1.0, 0.99, 0.95, 1.0))

    def test_checkpoint_digest_requires_weight_artifacts(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(ValueError, "safetensors"):
                run_holdout_eval.checkpoint_digest(root)
            payload = b"native-checkpoint"
            (root / "model.safetensors").write_bytes(payload)
            self.assertEqual(
                run_holdout_eval.checkpoint_digest(root),
                hashlib.sha256(b"model.safetensors\x00" + payload + b"\x00").hexdigest(),
            )

    def test_tokenizer_digest_requires_recognized_artifact(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(ValueError, "tokenizer artifacts"):
                run_holdout_eval.tokenizer_digest(root)
            (root / "tokenizer.json").write_text("{}", encoding="utf-8")
            self.assertEqual(len(run_holdout_eval.tokenizer_digest(root)), 64)


if __name__ == "__main__":
    unittest.main()
