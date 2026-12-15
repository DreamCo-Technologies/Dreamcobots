from __future__ import annotations
import tempfile
import unittest
from pathlib import Path
from training_college.catalog import COLLEGES, validate_catalog
from training_college.core import MetricResult, TrainerStrategy, TrainingContractError, certify_strategy
from training_college.college_0_statistical.ngram_markov import NGramMarkovStrategy


class BetterCandidate(TrainerStrategy):
    def __init__(self):
        super().__init__("test.candidate", "college_1_foundation")
    def prepare_data(self, raw_records):
        return list(raw_records)
    def train_step(self, batch):
        return {"tokens_processed": 8.0}
    def evaluate(self, holdout_records, *, suite_id, split_id):
        return MetricResult("perplexity", 1.0, "minimize", suite_id, split_id, 4)
    def export_checkpoint(self, destination: Path):
        destination.write_text("candidate-checkpoint", encoding="utf-8")
        return {"format": "test"}


class TrainingStrategyCollegeTests(unittest.TestCase):
    def test_catalog_has_seven_colleges_and_explicit_status(self):
        self.assertEqual(len(COLLEGES), 7)
        self.assertEqual(validate_catalog(), [])
        self.assertEqual(COLLEGES[0]["strategies"]["higher_order_markov_ngram"], "implemented")
        self.assertEqual(COLLEGES[2]["strategies"]["dora"], "planned")
        self.assertEqual(COLLEGES[4]["strategies"]["white_box_logit_kl_distillation"], "planned")

    def test_metric_direction_is_normalized(self):
        baseline = MetricResult("accuracy", 0.70, "maximize", "suite-a", "holdout-a", 100)
        candidate = MetricResult("accuracy", 0.80, "maximize", "suite-a", "holdout-a", 100)
        self.assertAlmostEqual(candidate.improvement_over(baseline), 0.10)
        loss_baseline = MetricResult("loss", 1.2, "minimize", "suite-b", "holdout-b", 100)
        loss_candidate = MetricResult("loss", 0.9, "minimize", "suite-b", "holdout-b", 100)
        self.assertAlmostEqual(loss_candidate.improvement_over(loss_baseline), 0.3)

    def test_incomparable_metrics_are_rejected(self):
        baseline = MetricResult("accuracy", 0.7, "maximize", "suite-a", "holdout-a", 10)
        candidate = MetricResult("perplexity", 2.0, "minimize", "suite-a", "holdout-a", 10)
        with self.assertRaises(TrainingContractError):
            candidate.improvement_over(baseline)

    def test_markov_ngram_produces_finite_perplexity(self):
        strategy = NGramMarkovStrategy(order=2, alpha=0.1)
        train = [{"record_id": "t1", "text": "red blue red"}, {"record_id": "t2", "text": "red blue green"}]
        holdout = [{"record_id": "h1", "text": "red blue green"}]
        strategy.train_step(strategy.prepare_data(train))
        result = strategy.evaluate(holdout, suite_id="language-v1", split_id="sealed-holdout-v1")
        self.assertEqual(result.metric_name, "perplexity")
        self.assertEqual(result.direction, "minimize")
        self.assertTrue(result.value >= 1.0)

    def test_certification_rejects_split_leakage(self):
        train = [{"record_id": "same", "text": "a b"}]
        holdout = [{"record_id": "same", "text": "a b"}]
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(TrainingContractError, "leakage"):
                certify_strategy(candidate=BetterCandidate(), baseline=NGramMarkovStrategy(),
                    train_records=train, holdout_records=holdout, division_target="masterbot:001",
                    suite_id="language-v1", split_id="sealed-holdout-v1",
                    checkpoint_path=Path(directory) / "candidate.json",
                    evidence_ledger=Path(directory) / "evidence.jsonl")

    def test_certification_writes_auditable_candidate_evidence(self):
        train = [{"record_id": "t1", "text": "red blue red"}, {"record_id": "t2", "text": "red blue green"}]
        holdout = [{"record_id": "h1", "text": "red blue green"}]
        with tempfile.TemporaryDirectory() as directory:
            evidence = certify_strategy(candidate=BetterCandidate(), baseline=NGramMarkovStrategy(),
                train_records=train, holdout_records=holdout, division_target="masterbot:001",
                suite_id="language-v1", split_id="sealed-holdout-v1",
                checkpoint_path=Path(directory) / "candidate.json",
                evidence_ledger=Path(directory) / "evidence.jsonl")
            self.assertTrue(evidence.passed_gate)
            self.assertEqual(evidence.promotion_status, "ELIGIBLE_FOR_SEPARATE_REVIEW")
            self.assertTrue(evidence.checkpoint_sha256)
            self.assertEqual(len((Path(directory) / "evidence.jsonl").read_text().splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
