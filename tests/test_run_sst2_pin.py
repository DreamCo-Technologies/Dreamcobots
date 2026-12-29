"""The committed SST-2 evidence must match its raw predictions and pinned revisions."""

import json
import re
import unittest
from pathlib import Path

BASE = (
    Path(__file__).resolve().parents[1] / "study_packs" / "nlp-tasks" / "classification"
)
RUNS = ("nlp-cls-sst2-20261013-r1", "nlp-cls-sst2-20261013-r2")


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


class RunSst2PinTests(unittest.TestCase):
    def test_reported_metrics_match_the_raw_predictions(self):
        for run in RUNS:
            with self.subTest(run=run):
                folder = BASE / "evidence" / "sst2" / run
                gold = {
                    r["idx"]: r["gold_label"]
                    for r in rows(folder / "gold_labels.jsonl")
                }
                predicted = {
                    r["idx"]: r["pred_label"]
                    for r in rows(folder / "predictions.jsonl")
                }
                self.assertEqual(gold.keys(), predicted.keys())
                correct = sum(gold[i] == predicted[i] for i in gold)
                metrics = json.loads(
                    (folder / "metrics.json").read_text(encoding="utf-8")
                )
                self.assertEqual(metrics["n"], len(gold))
                self.assertEqual(metrics["correct"], correct)
                self.assertAlmostEqual(metrics["accuracy"], correct / len(gold))

    def test_evidence_uses_the_revisions_pinned_in_the_script(self):
        script = (BASE / "tools" / "run_sst2_pin.py").read_text(encoding="utf-8")
        pins = dict(re.findall(r'\b(MODEL|MREV|DS|DREV)="([^"]+)"', script))
        for run in RUNS:
            with self.subTest(run=run):
                evidence = json.loads(
                    (BASE / "evidence" / f"run_{run}.json").read_text(encoding="utf-8")
                )
                self.assertEqual(evidence["model_id"], pins["MODEL"])
                self.assertEqual(evidence["model_revision"], pins["MREV"])
                self.assertEqual(evidence["dataset_id"], pins["DS"])
                self.assertEqual(evidence["dataset_revision"], pins["DREV"])
                self.assertIs(evidence["claimable"], False)


if __name__ == "__main__":
    unittest.main()
