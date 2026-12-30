"""The committed SST-2 evidence must match its raw predictions and pinned revisions."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

BASE = (
    Path(__file__).resolve().parents[1] / "study_packs" / "nlp-tasks" / "classification"
)
RUNS = ("nlp-cls-sst2-20261013-r1", "nlp-cls-sst2-20261013-r2")
SPEC = importlib.util.spec_from_file_location(
    "run_sst2_pin", BASE / "tools" / "run_sst2_pin.py"
)
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class RunSst2PinTests(unittest.TestCase):
    def test_scoring_reproduces_the_committed_metrics(self):
        for run in RUNS:
            with self.subTest(run=run):
                folder = BASE / "evidence" / "sst2" / run
                self.assertEqual(
                    runner.compute_metrics(folder), load(folder / "metrics.json")
                )

    def test_evidence_uses_the_pinned_revisions(self):
        for run in RUNS:
            with self.subTest(run=run):
                evidence = load(BASE / "evidence" / f"run_{run}.json")
                self.assertEqual(evidence["model_id"], runner.MODEL)
                self.assertEqual(evidence["model_revision"], runner.MREV)
                self.assertEqual(evidence["dataset_id"], runner.DS)
                self.assertEqual(evidence["dataset_revision"], runner.DREV)
                self.assertIs(evidence["claimable"], False)

    def test_scoring_rejects_missing_predictions(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            runner.write_jsonl(
                folder / "gold_labels.jsonl", [{"idx": 1, "gold_label": 1}]
            )
            runner.write_jsonl(folder / "predictions.jsonl", [])
            with self.assertRaisesRegex(ValueError, "same examples"):
                runner.compute_metrics(folder)


if __name__ == "__main__":
    unittest.main()
