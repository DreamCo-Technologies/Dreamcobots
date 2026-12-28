import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from tools.build_65_lane_benchmark_plan import build_plan


class BenchmarkPlanTests(unittest.TestCase):
    def fixture_root(self, root):
        (root / "config").mkdir()
        (root / "config/generated").mkdir(parents=True)
        (root / "evidence/frontier").mkdir(parents=True)
        divisions = [{"id": i, "name": f"Lane{i}"} for i in range(1, 66)]
        (root / "config/masterbot-65-registry.json").write_text(
            json.dumps({"canonical_count": 65, "divisions": divisions}),
            encoding="utf-8",
        )
        (root / "config/model-architecture-decision.json").write_text(
            json.dumps(
                {
                    "status": "OWNER_APPROVED_CANONICAL_MASTERBOT_ARCHITECTURE",
                    "training_execution_allowed": False,
                    "resolution": {
                        "decision_id": "APR-021",
                        "status": "OWNER_APPROVED",
                        "derived_parameter_count": 54342144,
                        "training_authorized": False,
                        "architecture": {
                            "vocab_size": 32000,
                            "hidden_size": 512,
                            "layers": 12,
                            "attention_heads": 8,
                            "intermediate_size": 1376,
                        },
                    },
                }
            ),
            encoding="utf-8",
        )
        (root / "config/division-model-training-policy.json").write_text(
            json.dumps(
                {
                    "student_size": {
                        "initial_parameter_target": 45038208,
                        "scope": "55_domain_models_only",
                        "parameter_targets_by_family": {
                            "masterbot": 54342144,
                            "domain_model": 45038208,
                        },
                    },
                    "tokenizer": {
                        "default_mode": "division_owned_native_byte_fallback",
                        "vocab_size": 512,
                        "fit_split": "train",
                        "shared_across_divisions": False,
                        "scope": "55_domain_models_only",
                    },
                    "training": {
                        "qualifying_parameter_count": 45038208,
                        "qualifying_parameter_count_scope": "domain_models_only",
                        "qualifying_parameter_counts_by_family": {
                            "masterbot": 54342144,
                            "domain_model": 45038208,
                        },
                        "qualifying_training_scope": "all_model_parameters_full_weight",
                        "strategy": "Full-weight SFT or full-weight continued pretraining only",
                        "adapter_methods": {
                            "qualifies_as_independent_45m_model": False
                        },
                    },
                }
            ),
            encoding="utf-8",
        )
        (root / "config/generated/division-resource-readiness-map.json").write_text(
            json.dumps(
                {
                    "resource_contract": {
                        "model_strategy": "65 canonical MasterBots use a 54,342,144-parameter full-weight model under APR-021. 55 Domain Models remain a separate 45,038,208-parameter target family. No shared trainable weights or adapter-only substitutes count toward the 65 MasterBots. Each MasterBot has an APR-021 32,000-token tokenizer; Domain Models retain a separately scoped 512-token tokenizer."
                    }
                }
            ),
            encoding="utf-8",
        )
        (root / "config/benchmark-adapter-map.json").write_text(
            json.dumps(
                {
                    "adapter_status": "planned-until-verified",
                    "routing": [
                        {"division": 1, "masterbot": "Lane1", "benchmarks": [1, 2]}
                    ],
                }
            ),
            encoding="utf-8",
        )
        (root / "config/verified-model-inventory.json").write_text(
            json.dumps({"models": []}), encoding="utf-8"
        )
        suite = {
            "suite_id": "fixture-suite",
            "minimum_repetitions": 3,
            "score_threshold": 0.8,
            "lanes": [],
        }
        suite_path = root / "config/frontier-evidence-suite.json"
        suite_path.write_text(json.dumps(suite), encoding="utf-8")
        suite_hash = hashlib.sha256(suite_path.read_bytes()).hexdigest()
        (root / "evidence/frontier/current-status.bundle.json").write_text(
            json.dumps(
                {"suite_id": "fixture-suite", "suite_hash": suite_hash, "runs": []}
            ),
            encoding="utf-8",
        )

    def test_all_65_lanes_are_preserved_and_unverified_stays_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture_root(root)
            result = build_plan(root)
            self.assertEqual(result["canonical_lane_count"], 65)
            self.assertEqual(result["mapped_lane_count"], 1)
            self.assertTrue(result["model_training_policy_verified"])
            self.assertTrue(result["division_resource_strategy_verified"])
            self.assertEqual(result["verified_adapter_count"], 0)
            self.assertEqual(result["blocked_lane_count"], 65)
            self.assertFalse(result["mastery_claimed"])
            self.assertFalse(result["provider_calls_performed"])
            self.assertEqual(result["independent_holdout_verified_lane_count"], 0)
            self.assertEqual(result["frontier_comparison_verified_lane_count"], 0)

    def test_masterbot_apr021_architecture_mismatch_blocks_every_lane(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture_root(root)
            path = root / "config/model-architecture-decision.json"
            decision = json.loads(path.read_text(encoding="utf-8"))
            decision["resolution"]["derived_parameter_count"] = 45038208
            decision["resolution"]["architecture"]["vocab_size"] = 512
            path.write_text(json.dumps(decision), encoding="utf-8")
            result = build_plan(root)
            self.assertFalse(result["model_training_policy_verified"])
            self.assertIn(
                "model_training_policy_not_65_apr021_full_weight",
                result["lanes"][0]["blockers"],
            )

    def test_shared_tokenizer_policy_blocks_every_lane(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture_root(root)
            path = root / "config/division-model-training-policy.json"
            policy = json.loads(path.read_text(encoding="utf-8"))
            policy["tokenizer"]["default_mode"] = "shared_per_base_model"
            path.write_text(json.dumps(policy), encoding="utf-8")
            result = build_plan(root)
            self.assertFalse(result["model_training_policy_verified"])
            self.assertIn(
                "model_training_policy_not_65_apr021_full_weight",
                result["lanes"][0]["blockers"],
            )

    def test_resource_map_must_require_native_lane_tokenizer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture_root(root)
            path = root / "config/generated/division-resource-readiness-map.json"
            path.write_text(
                json.dumps(
                    {
                        "resource_contract": {
                            "model_strategy": "65 independent 45M full-weight models, no shared trainable weights"
                        }
                    }
                ),
                encoding="utf-8",
            )
            result = build_plan(root)
            self.assertFalse(result["division_resource_strategy_verified"])
            self.assertIn(
                "division_resource_strategy_not_65_apr021_full_weight",
                result["lanes"][0]["blockers"],
            )

    def test_shared_adapter_resource_strategy_blocks_every_lane(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture_root(root)
            path = root / "config/generated/division-resource-readiness-map.json"
            path.write_text(
                json.dumps(
                    {
                        "resource_contract": {
                            "model_strategy": "shared base model with division-specific adapters"
                        }
                    }
                ),
                encoding="utf-8",
            )
            result = build_plan(root)
            self.assertFalse(result["division_resource_strategy_verified"])
            self.assertIn(
                "division_resource_strategy_not_65_apr021_full_weight",
                result["lanes"][0]["blockers"],
            )

    def test_frontier_suite_id_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture_root(root)
            (root / "evidence/frontier/current-status.bundle.json").write_text(
                json.dumps({"suite_id": "wrong", "suite_hash": "0" * 64, "runs": []}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "suite_id"):
                build_plan(root)

    def test_frontier_suite_hash_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture_root(root)
            path = root / "evidence/frontier/current-status.bundle.json"
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["suite_hash"] = "0" * 64
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "suite_hash"):
                build_plan(root)

    def test_adapter_status_alone_does_not_prove_adapter_readiness(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture_root(root)
            path = root / "config/benchmark-adapter-map.json"
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["adapter_status"] = "verified"
            path.write_text(json.dumps(payload), encoding="utf-8")
            result = build_plan(root)
            self.assertEqual(result["verified_adapter_count"], 0)
            self.assertIn(
                "benchmark_adapter_contract_not_verified",
                result["lanes"][0]["blockers"],
            )

    def test_frontier_comparisons_require_pinned_verified_subject_and_three_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture_root(root)
            revision = "a" * 40
            model = {
                "model_id": "provider/model-a",
                "model_revision": revision,
                "adapter_id": "adapter-a",
                "model_card_uri": "https://models.example.invalid/model-a",
                "access_status": "AVAILABLE",
                "license_review_status": "APPROVED",
                "evaluation_authorized": True,
                "review_record_id": "review-a",
                "benchmark_suites": ["fixture-suite"],
            }
            (root / "config/verified-model-inventory.json").write_text(
                json.dumps({"models": [model]}), encoding="utf-8"
            )
            suite_path = root / "config/frontier-evidence-suite.json"
            suite_hash = hashlib.sha256(suite_path.read_bytes()).hexdigest()
            runs = []
            for i in range(2):
                runs.append(
                    {
                        "run_id": f"run-{i}",
                        "masterbot_id": 1,
                        "subject_id": "provider/model-a",
                        "model_revision": revision,
                        "suite_id": "fixture-suite",
                        "suite_hash": suite_hash,
                        "fixture_hash": "b" * 64,
                        "grader_version": "grader-v1",
                        "same_conditions": True,
                        "conditions_sha256": "c" * 64,
                        "evaluation_dataset_sha256": "d" * 64,
                        "sample_count": 20,
                        "dataset_rights_status": "APPROVED",
                        "rights_review_record_id": "dataset-review",
                        "evaluation_authorized": True,
                        "license_review_status": "APPROVED",
                        "safety_passed": True,
                        "regression_passed": True,
                        "score": 0.9,
                        "latency_ms": 100,
                        "memory_mb": 256,
                        "cost_usd": 0.01,
                        "timestamp": "2026-12-03T00:00:00Z",
                        "external_assistance": False,
                    }
                )
            runs.append(
                {
                    "run_id": "wrong-subject",
                    "masterbot_id": 1,
                    "subject_id": "buddy",
                    "model_revision": revision,
                    "suite_id": "fixture-suite",
                    "suite_hash": suite_hash,
                    "fixture_hash": "b" * 64,
                    "grader_version": "grader-v1",
                    "same_conditions": True,
                    "conditions_sha256": "c" * 64,
                    "evaluation_dataset_sha256": "d" * 64,
                    "sample_count": 20,
                    "dataset_rights_status": "APPROVED",
                    "rights_review_record_id": "dataset-review",
                    "evaluation_authorized": True,
                    "license_review_status": "APPROVED",
                    "safety_passed": True,
                    "regression_passed": True,
                    "score": 0.99,
                    "latency_ms": 90,
                    "memory_mb": 200,
                    "cost_usd": 0.01,
                    "timestamp": "2026-12-03T00:00:00Z",
                    "external_assistance": False,
                }
            )
            (root / "evidence/frontier/current-status.bundle.json").write_text(
                json.dumps(
                    {
                        "suite_id": "fixture-suite",
                        "suite_hash": suite_hash,
                        "runs": runs,
                    }
                ),
                encoding="utf-8",
            )
            result = build_plan(root)
            lane = result["lanes"][0]
            self.assertEqual(lane["frontier_policy"]["live_comparison_run_count"], 2)
            self.assertIn(
                "insufficient_independent_frontier_repetitions_for_this_masterbot",
                lane["blockers"],
            )
            self.assertFalse(lane["frontier_comparison_verified"])
            bundle_path = root / "evidence/frontier/current-status.bundle.json"
            bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
            third = dict(runs[0], run_id="third", conditions_sha256="f" * 64)
            bundle["runs"].append(third)
            bundle_path.write_text(json.dumps(bundle), encoding="utf-8")
            lane = build_plan(root)["lanes"][0]
            self.assertEqual(lane["frontier_policy"]["max_comparable_repetitions"], 2)
            self.assertIn(
                "insufficient_independent_frontier_repetitions_for_this_masterbot",
                lane["blockers"],
            )
            third["conditions_sha256"] = "c" * 64
            bundle_path.write_text(json.dumps(bundle), encoding="utf-8")
            lane = build_plan(root)["lanes"][0]
            self.assertEqual(lane["frontier_policy"]["max_comparable_repetitions"], 3)
            self.assertFalse(lane["frontier_comparison_verified"])
            third["dataset_rights_status"] = "UNKNOWN"
            bundle_path.write_text(json.dumps(bundle), encoding="utf-8")
            self.assertEqual(
                build_plan(root)["lanes"][0]["frontier_policy"][
                    "max_comparable_repetitions"
                ],
                2,
            )

    def test_holdout_requires_rights_and_independent_evaluator_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture_root(root)
            model = {
                "model_id": "dreamco/lane-1",
                "model_revision": "e" * 40,
                "adapter_id": "adapter-1",
                "model_card_uri": "https://models.example.invalid/lane-1",
                "access_status": "AVAILABLE",
                "license_review_status": "APPROVED",
                "evaluation_authorized": True,
                "review_record_id": "model-review-1",
                "benchmark_suites": ["fixture-suite"],
            }
            (root / "config/verified-model-inventory.json").write_text(
                json.dumps({"models": [model]}), encoding="utf-8"
            )
            record = {
                "masterbot_id": 1,
                "benchmark_execution_verified": True,
                "holdout_pass": True,
                "transfer_pass": True,
                "regression_pass": True,
                "safety_pass": True,
                "independent_run_count": 3,
                "independent_run_ids": ["r1", "r2", "r3"],
                "training_dataset_sha256": "a" * 64,
                "holdout_dataset_sha256": "b" * 64,
                "validation_dataset_sha256": "f" * 64,
                "split_manifest_sha256": "9" * 64,
                "training_sample_count": 100,
                "validation_sample_count": 20,
                "holdout_sample_count": 20,
                "cross_split_duplicate_count": 0,
                "evaluation_split": "test",
                "test_used_for_tuning": False,
                "independent_attestation_sha256": "c" * 64,
                "tested_commit_sha": "d" * 40,
                "model_id": "dreamco/lane-1",
                "model_revision": "e" * 40,
            }
            index = root / "config/generated/division-benchmark-evidence-index.json"
            index.parent.mkdir(parents=True, exist_ok=True)
            index.write_text(json.dumps({"records": [record]}), encoding="utf-8")
            result = build_plan(root)
            self.assertIn(
                "missing_verified_domain_holdout_transfer_regression_and_independent_attestation",
                result["lanes"][0]["blockers"],
            )
            record.update(
                {
                    "dataset_rights_status": "APPROVED",
                    "rights_review_record_id": "rights-1",
                    "evaluation_authorized": True,
                    "independent_evaluator_id": "evaluator-1",
                }
            )
            index.write_text(json.dumps({"records": [record]}), encoding="utf-8")
            result = build_plan(root)
            self.assertNotIn(
                "missing_verified_domain_holdout_transfer_regression_and_independent_attestation",
                result["lanes"][0]["blockers"],
            )
            self.assertEqual(result["independent_holdout_verified_lane_count"], 0)
            for field, bad in (
                ("validation_dataset_sha256", "a" * 64),
                ("cross_split_duplicate_count", 1),
                ("holdout_sample_count", 0),
                ("evaluation_split", "validation"),
                ("test_used_for_tuning", True),
            ):
                changed = dict(record, **{field: bad})
                index.write_text(json.dumps({"records": [changed]}), encoding="utf-8")
                self.assertIn(
                    "missing_verified_domain_holdout_transfer_regression_and_independent_attestation",
                    build_plan(root)["lanes"][0]["blockers"],
                )


if __name__ == "__main__":
    unittest.main()
