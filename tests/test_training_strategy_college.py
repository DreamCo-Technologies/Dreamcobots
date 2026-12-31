from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from training_college.bakeoff import TrainingDataBatch, run_bakeoffs
from training_college.catalog import (
    CLASSICAL_METHODS,
    COLLEGES,
    RUNTIME_IMPLEMENTATION_STATUS,
    validate_catalog,
)
from training_college.college_0_statistical.ngram_markov import NGramMarkovStrategy
from training_college.core import (
    MetricResult,
    TrainerStrategy,
    TrainingContractError,
    VerifiedDatasetSplit,
    VerifiedDataSplitBinding,
    certify_strategy,
)
from training_college.targets import validate_canonical_catalog


def verified_binding():
    training = VerifiedDatasetSplit(
        dataset_id="training-dataset-v1",
        manifest_sha256="1" * 64,
        split_id="train-split-v1",
        loader_split_id="train-split-v1",
        data_plane="licensed_training",
        license_id="PUBLIC-DOMAIN",
        rights_verified=True,
        provenance_verified=True,
        split_hash_verified=True,
        rights_receipt_sha256="2" * 64,
        provenance_receipt_sha256="3" * 64,
        split_receipt_sha256="4" * 64,
        holdout=False,
        training_approved=True,
    )
    holdout = VerifiedDatasetSplit(
        dataset_id="private-holdout-v1",
        manifest_sha256="5" * 64,
        split_id="sealed-holdout-v1",
        loader_split_id="sealed-holdout-v1",
        data_plane="evaluation_only_holdout",
        license_id="PUBLIC-DOMAIN",
        rights_verified=True,
        provenance_verified=True,
        split_hash_verified=True,
        rights_receipt_sha256="6" * 64,
        provenance_receipt_sha256="7" * 64,
        split_receipt_sha256="8" * 64,
        holdout=True,
        training_approved=False,
    )
    return VerifiedDataSplitBinding(training=training, private_holdout=holdout)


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


def binding_for(target_id):
    training = VerifiedDatasetSplit(
        dataset_id=f"training-{target_id}",
        manifest_sha256="1" * 64,
        split_id=f"train-{target_id}",
        loader_split_id=f"train-{target_id}",
        data_plane="licensed_training",
        license_id="PUBLIC-DOMAIN",
        rights_verified=True,
        provenance_verified=True,
        split_hash_verified=True,
        rights_receipt_sha256="2" * 64,
        provenance_receipt_sha256="3" * 64,
        split_receipt_sha256="4" * 64,
        holdout=False,
        training_approved=True,
    )
    holdout = VerifiedDatasetSplit(
        dataset_id=f"holdout-{target_id}",
        manifest_sha256="5" * 64,
        split_id=f"sealed-{target_id}",
        loader_split_id=f"sealed-{target_id}",
        data_plane="evaluation_only_holdout",
        license_id="PUBLIC-DOMAIN",
        rights_verified=True,
        provenance_verified=True,
        split_hash_verified=True,
        rights_receipt_sha256="6" * 64,
        provenance_receipt_sha256="7" * 64,
        split_receipt_sha256="8" * 64,
        holdout=True,
        training_approved=False,
    )
    return VerifiedDataSplitBinding(training=training, private_holdout=holdout)


class FixtureLoader:
    def load(self, target):
        target_id = target["division_id"]
        binding = binding_for(target_id)
        train = [
            {
                "record_id": f"{target_id}-train-1",
                "dataset_id": binding.training.dataset_id,
                "split_id": binding.training.split_id,
                "text": "red blue red",
            },
            {
                "record_id": f"{target_id}-train-2",
                "dataset_id": binding.training.dataset_id,
                "split_id": binding.training.split_id,
                "text": "red blue green",
            },
        ]
        holdout = [
            {
                "record_id": f"{target_id}-holdout-1",
                "dataset_id": binding.private_holdout.dataset_id,
                "split_id": binding.private_holdout.split_id,
                "text": "red blue green",
            }
        ]
        return TrainingDataBatch(
            train, holdout, binding, "language-v1", binding.private_holdout.split_id
        )


def canonical_catalog():
    divisions = []
    for kind, prefix, count in (
        ("masterbot", "masterbot", 65),
        ("domain", "domain", 55),
    ):
        for index in range(1, count + 1):
            divisions.append(
                {
                    "division_id": f"{prefix}-{index:03d}",
                    "division_type": kind,
                    "division_name": f"{kind.title()} {index}",
                    "model_id": f"{prefix}-model-{index:03d}",
                    "model_status": "SPECIFIED_NOT_TRAINED",
                    "parameter_count_target": 54342144,
                    "training_scope": "all_model_parameters_full_weight",
                    "independent_initialization": True,
                    "shared_trainable_weights": False,
                    "adapter_only_qualifies": False,
                    "artifacts": {
                        "status": "PLANNED_PATHS_NOT_CREATED",
                        "root": f"artifacts/models/{prefix}-{index:03d}",
                    },
                }
            )
    return {
        "schema": "dreamco.canonical_120_division_catalog.v1",
        "canonical_division_count": 120,
        "divisions": divisions,
    }


class WrongSplitCandidate(BetterCandidate):
    def evaluate(self, holdout_records, *, suite_id, split_id):
        return MetricResult(
            "perplexity", 1.0, "minimize", suite_id, "wrong-private-split", 4
        )


class WorseCandidate(BetterCandidate):
    def __init__(self):
        super().__init__()
        self.strategy_id = "test.worse_candidate"

    def evaluate(self, holdout_records, *, suite_id, split_id):
        return MetricResult("perplexity", 1000.0, "minimize", suite_id, split_id, 4)


class MismatchedSuiteLoader(FixtureLoader):
    def __init__(self):
        self.calls = 0

    def load(self, target):
        batch = super().load(target)
        self.calls += 1
        if self.calls == 2:
            return TrainingDataBatch(
                batch.train_records,
                batch.holdout_records,
                batch.data_binding,
                "different-suite",
                batch.split_id,
            )
        return batch


class TrainingStrategyCollegeTests(unittest.TestCase):
    def test_catalog_has_seven_colleges_and_explicit_status(self):
        self.assertEqual(len(COLLEGES), 7)
        self.assertEqual(validate_catalog(), [])
        self.assertEqual(
            COLLEGES[0]["strategies"]["higher_order_markov_ngram"], "implemented"
        )
        self.assertEqual(COLLEGES[2]["strategies"]["dora"], "implemented")
        self.assertEqual(
            COLLEGES[2]["strategies"]["assistant_only_label_masking"], "implemented"
        )
        self.assertEqual(
            COLLEGES[4]["strategies"]["white_box_logit_kl_distillation"], "planned"
        )

    def test_failure_registry_ids_and_statuses_are_consistent(self):
        registry = (
            Path(__file__).resolve().parents[1]
            / "docs"
            / "engineering"
            / "FAILURE_REGISTRY.md"
        )
        content = registry.read_text(encoding="utf-8")
        rows = [line for line in content.splitlines() if line.startswith("| DC-FIX-")]
        identifiers = [line.split("|")[1].strip() for line in rows]
        self.assertEqual(len(identifiers), len(set(identifiers)))
        self.assertEqual(
            identifiers,
            [f"DC-FIX-{index:06d}" for index in range(1, len(identifiers) + 1)],
        )
        allowed = {
            "DISCOVERED",
            "INVESTIGATING",
            "ROOT_CAUSE_CONFIRMED",
            "REPAIR_IN_PROGRESS",
            "REPAIR_IMPLEMENTED",
            "REPOSITORY_TESTED",
            "SANDBOX_TESTED",
            "INTEGRATION_TESTED",
            "INDEPENDENTLY_VERIFIED",
            "CLOSED",
        }
        for line in rows:
            self.assertIn(line.split("|")[-2].strip(), allowed)

    def test_runtime_status_is_explicit_and_evidence_scoped(self):
        self.assertEqual(
            set(RUNTIME_IMPLEMENTATION_STATUS["higher_order_markov_ngram"]),
            {"python", "c", "rust", "swift"},
        )
        self.assertEqual(
            RUNTIME_IMPLEMENTATION_STATUS["dora"]["python"], "implemented_unverified"
        )
        self.assertEqual(RUNTIME_IMPLEMENTATION_STATUS["dora"]["c"], "planned")
        self.assertEqual(
            RUNTIME_IMPLEMENTATION_STATUS["assistant_only_label_masking"]["python"],
            "implemented_unverified",
        )
        self.assertEqual(
            RUNTIME_IMPLEMENTATION_STATUS["higher_order_markov_ngram"],
            {
                "python": "implemented_unverified",
                "c": "verified",
                "rust": "verified",
                "swift": "verified",
            },
        )
        for statuses in RUNTIME_IMPLEMENTATION_STATUS.values():
            self.assertEqual(set(statuses), {"python", "c", "rust", "swift"})
            self.assertTrue(
                all(
                    status in {"planned", "implemented_unverified", "verified"}
                    for status in statuses.values()
                )
            )

    def test_classical_catalog_contains_100_methods_and_valid_assignments(self):
        self.assertEqual(len(CLASSICAL_METHODS), 100)
        self.assertEqual(validate_catalog(), [])

    def test_bakeoff_runner_rejects_reused_strategy_instances(self):
        targets = canonical_catalog()["divisions"][:2]
        shared_candidate = BetterCandidate()
        with tempfile.TemporaryDirectory() as directory:  # noqa: SIM117
            with self.assertRaisesRegex(TrainingContractError, "fresh, independent"):
                run_bakeoffs(
                    targets=targets,
                    data_loader=FixtureLoader(),
                    candidate_factory=lambda target: shared_candidate,
                    baseline_factory=lambda target: NGramMarkovStrategy(),
                    checkpoint_root=Path(directory) / "checkpoints",
                    evidence_ledger=Path(directory) / "evidence.jsonl",
                )

    def test_bakeoff_runner_rejects_mixed_benchmark_suites(self):
        targets = canonical_catalog()["divisions"][:2]
        with tempfile.TemporaryDirectory() as directory:  # noqa: SIM117
            with self.assertRaisesRegex(TrainingContractError, "same benchmark suite"):
                run_bakeoffs(
                    targets=targets,
                    data_loader=MismatchedSuiteLoader(),
                    candidate_factory=lambda target: BetterCandidate(),
                    baseline_factory=lambda target: NGramMarkovStrategy(),
                    checkpoint_root=Path(directory) / "checkpoints",
                    evidence_ledger=Path(directory) / "evidence.jsonl",
                )

    def test_bakeoff_runner_executes_all_120_targets_independently(self):
        targets = canonical_catalog()["divisions"]
        with tempfile.TemporaryDirectory() as directory:
            ledger = Path(directory) / "evidence.jsonl"
            evidence = run_bakeoffs(
                targets=targets,
                data_loader=FixtureLoader(),
                candidate_factory=lambda target: BetterCandidate(),
                baseline_factory=lambda target: NGramMarkovStrategy(),
                checkpoint_root=Path(directory) / "checkpoints",
                evidence_ledger=ledger,
            )
            self.assertEqual(len(evidence), 120)
            self.assertEqual(len({row.division_target for row in evidence}), 120)
            self.assertEqual(len(ledger.read_text(encoding="utf-8").splitlines()), 120)

    def test_canonical_target_binding_preserves_65_plus_55_independent_identities(self):
        targets = validate_canonical_catalog(canonical_catalog())
        self.assertEqual(len(targets), 120)
        self.assertEqual(
            sum(row["division_type"] == "masterbot" for row in targets), 65
        )
        self.assertEqual(sum(row["division_type"] == "domain" for row in targets), 55)

    def test_canonical_target_binding_rejects_shared_weights(self):
        catalog = canonical_catalog()
        catalog["divisions"][0]["shared_trainable_weights"] = True
        with self.assertRaisesRegex(TrainingContractError, "shared or adapter-only"):
            validate_canonical_catalog(catalog)

    def test_canonical_target_binding_rejects_wrong_parameter_target(self):
        catalog = canonical_catalog()
        catalog["divisions"][0]["parameter_count_target"] = 45000000
        with self.assertRaisesRegex(TrainingContractError, "54,342,144"):
            validate_canonical_catalog(catalog)

    def test_metric_direction_is_normalized(self):
        baseline = MetricResult(
            "accuracy", 0.70, "maximize", "suite-a", "holdout-a", 100
        )
        candidate = MetricResult(
            "accuracy", 0.80, "maximize", "suite-a", "holdout-a", 100
        )
        self.assertAlmostEqual(candidate.improvement_over(baseline), 0.10)
        loss_baseline = MetricResult(
            "loss", 1.2, "minimize", "suite-b", "holdout-b", 100
        )
        loss_candidate = MetricResult(
            "loss", 0.9, "minimize", "suite-b", "holdout-b", 100
        )
        self.assertAlmostEqual(loss_candidate.improvement_over(loss_baseline), 0.3)

    def test_incomparable_metrics_are_rejected(self):
        baseline = MetricResult("accuracy", 0.7, "maximize", "suite-a", "holdout-a", 10)
        candidate = MetricResult(
            "perplexity", 2.0, "minimize", "suite-a", "holdout-a", 10
        )
        with self.assertRaises(TrainingContractError):
            candidate.improvement_over(baseline)

    def test_markov_ngram_produces_finite_perplexity(self):
        strategy = NGramMarkovStrategy(order=2, alpha=0.1)
        train = [
            {"record_id": "t1", "text": "red blue red"},
            {"record_id": "t2", "text": "red blue green"},
        ]
        holdout = [{"record_id": "h1", "text": "red blue green"}]
        strategy.train_step(strategy.prepare_data(train))
        result = strategy.evaluate(
            holdout, suite_id="language-v1", split_id="sealed-holdout-v1"
        )
        self.assertEqual(result.metric_name, "perplexity")
        self.assertEqual(result.direction, "minimize")
        self.assertTrue(result.value >= 1.0)

    def test_clean_room_policy_rejects_share_alike_and_noncommercial_licenses(self):
        verified_binding()
        invalid_training = VerifiedDatasetSplit(
            dataset_id="training-dataset-v1",
            manifest_sha256="1" * 64,
            split_id="train-split-v1",
            loader_split_id="train-split-v1",
            data_plane="licensed_training",
            license_id="CC-BY-SA-4.0",
            rights_verified=True,
            provenance_verified=True,
            split_hash_verified=True,
            rights_receipt_sha256="2" * 64,
            provenance_receipt_sha256="3" * 64,
            split_receipt_sha256="4" * 64,
            holdout=False,
            training_approved=True,
        )
        with self.assertRaisesRegex(TrainingContractError, "license is not approved"):
            invalid_training.validate("training")

    def test_private_holdout_requires_verified_separate_evaluation_only_binding(self):
        binding = verified_binding()
        invalid_holdout = VerifiedDatasetSplit(
            dataset_id="private-holdout-v1",
            manifest_sha256="5" * 64,
            split_id="sealed-holdout-v1",
            loader_split_id="different-loader-split",
            data_plane="evaluation_only_holdout",
            license_id="PUBLIC-DOMAIN",
            rights_verified=True,
            provenance_verified=True,
            split_hash_verified=True,
            rights_receipt_sha256="6" * 64,
            provenance_receipt_sha256="7" * 64,
            split_receipt_sha256="8" * 64,
            holdout=True,
            training_approved=False,
        )
        with self.assertRaisesRegex(TrainingContractError, "exact immutable split ID"):
            VerifiedDataSplitBinding(binding.training, invalid_holdout).validate(
                "sealed-holdout-v1"
            )

    def test_certification_rejects_split_leakage(self):
        train = [
            {
                "record_id": "same",
                "dataset_id": "training-dataset-v1",
                "split_id": "train-split-v1",
                "text": "a b",
            }
        ]
        holdout = [
            {
                "record_id": "same",
                "dataset_id": "private-holdout-v1",
                "split_id": "sealed-holdout-v1",
                "text": "a b",
            }
        ]
        with tempfile.TemporaryDirectory() as directory:  # noqa: SIM117
            with self.assertRaisesRegex(TrainingContractError, "leakage"):
                certify_strategy(
                    candidate=BetterCandidate(),
                    baseline=NGramMarkovStrategy(),
                    train_records=train,
                    holdout_records=holdout,
                    data_binding=verified_binding(),
                    division_target="masterbot-001",
                    suite_id="language-v1",
                    split_id="sealed-holdout-v1",
                    checkpoint_path=Path(directory) / "candidate.json",
                    evidence_ledger=Path(directory) / "evidence.jsonl",
                )

    def test_candidate_cannot_claim_a_different_private_holdout_split(self):
        train = [
            {
                "record_id": "t1",
                "dataset_id": "training-dataset-v1",
                "split_id": "train-split-v1",
                "text": "red blue red",
            }
        ]
        holdout = [
            {
                "record_id": "h1",
                "dataset_id": "private-holdout-v1",
                "split_id": "sealed-holdout-v1",
                "text": "red blue green",
            }
        ]
        with (
            tempfile.TemporaryDirectory() as directory,
            self.assertRaisesRegex(
                TrainingContractError, "exact private holdout split"
            ),
        ):
            certify_strategy(
                candidate=WrongSplitCandidate(),
                baseline=NGramMarkovStrategy(),
                train_records=train,
                holdout_records=holdout,
                data_binding=verified_binding(),
                division_target="masterbot-001",
                suite_id="language-v1",
                split_id="sealed-holdout-v1",
                checkpoint_path=Path(directory) / "wrong-split.json",
                evidence_ledger=Path(directory) / "evidence.jsonl",
            )

    def test_negative_improvement_threshold_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:  # noqa: SIM117
            with self.assertRaisesRegex(TrainingContractError, "non-negative"):
                certify_strategy(
                    candidate=BetterCandidate(),
                    baseline=NGramMarkovStrategy(),
                    train_records=[
                        {
                            "record_id": "t1",
                            "dataset_id": "training-dataset-v1",
                            "split_id": "train-split-v1",
                            "text": "red blue red",
                        }
                    ],
                    holdout_records=[
                        {
                            "record_id": "h1",
                            "dataset_id": "private-holdout-v1",
                            "split_id": "sealed-holdout-v1",
                            "text": "red blue green",
                        }
                    ],
                    data_binding=verified_binding(),
                    division_target="masterbot-001",
                    suite_id="language-v1",
                    split_id="sealed-holdout-v1",
                    checkpoint_path=Path(directory) / "candidate.json",
                    evidence_ledger=Path(directory) / "evidence.jsonl",
                    min_improvement=-0.1,
                )

    def test_non_improving_candidate_is_rejected_without_promotion(self):
        train = [
            {
                "record_id": "t1",
                "dataset_id": "training-dataset-v1",
                "split_id": "train-split-v1",
                "text": "red blue red",
            },
            {
                "record_id": "t2",
                "dataset_id": "training-dataset-v1",
                "split_id": "train-split-v1",
                "text": "red blue green",
            },
        ]
        holdout = [
            {
                "record_id": "h1",
                "dataset_id": "private-holdout-v1",
                "split_id": "sealed-holdout-v1",
                "text": "red blue green",
            }
        ]
        with tempfile.TemporaryDirectory() as directory:
            evidence = certify_strategy(
                candidate=WorseCandidate(),
                baseline=NGramMarkovStrategy(),
                train_records=train,
                holdout_records=holdout,
                data_binding=verified_binding(),
                division_target="masterbot-001",
                suite_id="language-v1",
                split_id="sealed-holdout-v1",
                checkpoint_path=Path(directory) / "worse-candidate.json",
                evidence_ledger=Path(directory) / "evidence.jsonl",
            )
            self.assertFalse(evidence.passed_gate)
            self.assertEqual(evidence.promotion_status, "REJECTED")

    def test_certification_writes_auditable_candidate_evidence(self):
        train = [
            {
                "record_id": "t1",
                "dataset_id": "training-dataset-v1",
                "split_id": "train-split-v1",
                "text": "red blue red",
            },
            {
                "record_id": "t2",
                "dataset_id": "training-dataset-v1",
                "split_id": "train-split-v1",
                "text": "red blue green",
            },
        ]
        holdout = [
            {
                "record_id": "h1",
                "dataset_id": "private-holdout-v1",
                "split_id": "sealed-holdout-v1",
                "text": "red blue green",
            }
        ]
        with tempfile.TemporaryDirectory() as directory:
            evidence = certify_strategy(
                candidate=BetterCandidate(),
                baseline=NGramMarkovStrategy(),
                train_records=train,
                holdout_records=holdout,
                data_binding=verified_binding(),
                division_target="masterbot-001",
                suite_id="language-v1",
                split_id="sealed-holdout-v1",
                checkpoint_path=Path(directory) / "candidate.json",
                evidence_ledger=Path(directory) / "evidence.jsonl",
            )
            self.assertTrue(evidence.passed_gate)
            self.assertEqual(evidence.promotion_status, "ELIGIBLE_FOR_SEPARATE_REVIEW")
            self.assertTrue(evidence.checkpoint_sha256)
            self.assertEqual(
                len((Path(directory) / "evidence.jsonl").read_text().splitlines()), 1
            )

    def test_certification_rejects_checkpoint_ledger_path_collision(self):
        train = [
            {
                "record_id": "t1",
                "dataset_id": "training-dataset-v1",
                "split_id": "train-split-v1",
                "text": "red blue red",
            }
        ]
        holdout = [
            {
                "record_id": "h1",
                "dataset_id": "private-holdout-v1",
                "split_id": "sealed-holdout-v1",
                "text": "red blue green",
            }
        ]
        with tempfile.TemporaryDirectory() as directory:
            same_path = Path(directory) / "evidence.jsonl"
            with self.assertRaisesRegex(TrainingContractError, "different files"):
                certify_strategy(
                    candidate=BetterCandidate(),
                    baseline=NGramMarkovStrategy(),
                    train_records=train,
                    holdout_records=holdout,
                    data_binding=verified_binding(),
                    division_target="masterbot-001",
                    suite_id="language-v1",
                    split_id="sealed-holdout-v1",
                    checkpoint_path=same_path,
                    evidence_ledger=same_path,
                )

    def test_certification_rejects_preexisting_checkpoint_destination(self):
        train = [
            {
                "record_id": "t1",
                "dataset_id": "training-dataset-v1",
                "split_id": "train-split-v1",
                "text": "red blue red",
            }
        ]
        holdout = [
            {
                "record_id": "h1",
                "dataset_id": "private-holdout-v1",
                "split_id": "sealed-holdout-v1",
                "text": "red blue green",
            }
        ]
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "candidate.json"
            destination.write_text("stale-checkpoint", encoding="utf-8")
            with self.assertRaisesRegex(TrainingContractError, "already exists"):
                certify_strategy(
                    candidate=BetterCandidate(),
                    baseline=NGramMarkovStrategy(),
                    train_records=train,
                    holdout_records=holdout,
                    data_binding=verified_binding(),
                    division_target="masterbot-001",
                    suite_id="language-v1",
                    split_id="sealed-holdout-v1",
                    checkpoint_path=destination,
                    evidence_ledger=Path(directory) / "evidence.jsonl",
                )

    def test_certification_rejects_noop_checkpoint_export(self):
        class NoopCandidate(BetterCandidate):
            def export_checkpoint(self, destination: Path):
                return {"format": "no-op"}

        train = [
            {
                "record_id": "t1",
                "dataset_id": "training-dataset-v1",
                "split_id": "train-split-v1",
                "text": "red blue red",
            }
        ]
        holdout = [
            {
                "record_id": "h1",
                "dataset_id": "private-holdout-v1",
                "split_id": "sealed-holdout-v1",
                "text": "red blue green",
            }
        ]
        with (
            tempfile.TemporaryDirectory() as directory,
            self.assertRaisesRegex(
                TrainingContractError, "fresh, non-empty regular staging file"
            ),
        ):
            certify_strategy(
                candidate=NoopCandidate(),
                baseline=NGramMarkovStrategy(),
                train_records=train,
                holdout_records=holdout,
                data_binding=verified_binding(),
                division_target="masterbot-001",
                suite_id="language-v1",
                split_id="sealed-holdout-v1",
                checkpoint_path=Path(directory) / "candidate.json",
                evidence_ledger=Path(directory) / "evidence.jsonl",
            )


if __name__ == "__main__":
    unittest.main()
