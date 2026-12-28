import hashlib
import hmac
import json
import tempfile
import unittest
from pathlib import Path

from buddy.learning.daily_distillation_measurements import (
    CATEGORIES,
    build_report,
    canonical,
)


class DailyDistillationMeasurementsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.evidence = self.root / "evidence"
        self.evidence.mkdir()
        self.key = b"test-only-key"
        self.registry = self.root / "registry.json"
        masterbots = [
            {"model_id": f"masterbot-{i:03d}", "parameter_count_target": 54_342_144}
            for i in range(1, 66)
        ]
        domains = [
            {"model_id": f"domain-{i:03d}", "parameter_count_target": 45_038_208}
            for i in range(1, 56)
        ]
        domain_registry = self.root / "domain-registry.json"
        domain_registry.write_text(
            json.dumps({"canonical_count": 55, "domains": domains}), encoding="utf-8"
        )
        self.registry.write_text(
            json.dumps(
                {
                    "canonical_model_count": 120,
                    "masterbot_models": masterbots,
                    "domain_registry": "domain-registry.json",
                }
            ),
            encoding="utf-8",
        )
        self.events = self.root / "events.json"
        self.events.write_text(
            json.dumps(
                {
                    "schema": "dreamco.buddy.daily_distillation_events.v1",
                    "events": [],
                }
            ),
            encoding="utf-8",
        )

    def write_evidence(self, name, value):
        path = self.evidence / name
        path.write_text(json.dumps(value, sort_keys=True), encoding="utf-8")
        return path

    def event(self, event_id, model_id, category, evidence):
        evidence_path = self.write_evidence(event_id + ".json", evidence)
        event = {
            "event_id": event_id,
            "event_date": "2026-12-14",
            "model_id": model_id,
            "category": category,
            "evidence_path": evidence_path.name,
            "evidence_sha256": hashlib.sha256(evidence_path.read_bytes()).hexdigest(),
        }
        if category in {CATEGORIES[2], CATEGORIES[3]}:
            event["model_class"] = evidence.get("model_class")
        event["attestation_hmac_sha256"] = hmac.new(
            self.key, canonical(event), hashlib.sha256
        ).hexdigest()
        return event

    def write_events(self, events):
        self.events.write_text(
            json.dumps(
                {
                    "schema": "dreamco.buddy.daily_distillation_events.v1",
                    "events": events,
                }
            ),
            encoding="utf-8",
        )

    def report(self, events):
        self.write_events(events)
        return build_report(
            self.registry, self.events, self.evidence, "2026-12-14", self.key
        )

    def test_actual_canonical_registry_resolves_65_plus_55_distinct_targets(self):
        repo_root = Path(__file__).resolve().parents[2]
        targets = __import__(
            "buddy.learning.daily_distillation_measurements",
            fromlist=["load_targets"],
        ).load_targets(repo_root / "config" / "model-fleet-120-registry.json")
        self.assertEqual(len(targets), 120)
        self.assertEqual(sum(row["model_class"] == "masterbot" for row in targets), 65)
        self.assertEqual(sum(row["model_class"] == "domain" for row in targets), 55)
        self.assertEqual(
            {54_342_144},
            {
                row["parameter_count_target"]
                for row in targets
                if row["model_class"] == "masterbot"
            },
        )
        self.assertEqual(
            {45_038_208},
            {
                row["parameter_count_target"]
                for row in targets
                if row["model_class"] == "domain"
            },
        )

    def test_empty_day_reports_all_120_targets_unknown_in_all_three_streams(self):
        report = self.report([])
        self.assertEqual(len(report["models"]), 120)
        for category in CATEGORIES:
            self.assertEqual(report["fleet"][category]["unknown_targets"], 120)
            self.assertEqual(report["fleet"][category]["passed_targets"], 0)

    def test_three_independent_verified_measurements_are_counted_separately(self):
        study = {
            "model_id": "masterbot-001",
            "lesson_id": "lesson-1",
            "source_provenance": "https://example.org/lesson",
            "rights_approval_ref": "rights-1",
            "rights_status": "VERIFIED",
            "teach_back": "learner explanation",
            "assessment": {"evaluator_id": "eval-1", "passed": True},
        }
        artifact = self.evidence / "exercise.py"
        artifact.write_text("print('verified')\n", encoding="utf-8")
        coding = {
            "model_id": "masterbot-001",
            "task_id": "task-1",
            "source_revision": "a" * 40,
            "rights_approval_ref": "rights-code",
            "sandbox": {"isolated": True, "attestation_id": "sandbox-1"},
            "tests": {"exit_code": 0, "count": 3, "independent_verification": "passed"},
            "artifact_path": artifact.name,
            "artifact_sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
            "rubric": {"score": 0.95, "minimum_score": 0.8},
        }
        checkpoint = self.evidence / "checkpoint.bin"
        checkpoint.write_bytes(b"actual checkpoint bytes")
        training = {
            "model_id": "masterbot-001",
            "model_class": "masterbot",
            "training": {
                "parameter_count": 54342144,
                "trainable_parameter_count": 54342144,
                "training_scope": "all_model_parameters",
                "optimizer_steps": 5,
                "before_weights_sha256": "1" * 64,
                "after_weights_sha256": "2" * 64,
                "checkpoint_path": checkpoint.name,
                "checkpoint_sha256": hashlib.sha256(
                    checkpoint.read_bytes()
                ).hexdigest(),
                "checkpoint_reload_verified": True,
                "independent_holdout_passed": True,
                "regression_passed": True,
                "safety_passed": True,
                "dataset_manifest_sha256": "3" * 64,
                "rights_approval_ref": "rights-2",
                "train_split_sha256": "5" * 64,
                "validation_split_sha256": "6" * 64,
                "holdout_sha256": "7" * 64,
                "evaluation_receipt_sha256": "8" * 64,
                "holdout_evaluator_id": "independent-evaluator",
                "run_id": "training-run-1",
                "code_revision": "b" * 40,
                "dependency_lock_sha256": "4" * 64,
                "seed": 7,
                "hardware": "cpu-test",
                "compute_budget": {"max_cost_usd": 0},
                "optimizer_configuration": {"name": "AdamW"},
                "metrics": {"train_loss": 1.2, "validation_loss": 1.4},
            },
        }
        events = [
            self.event("study-1", "masterbot-001", CATEGORIES[0], study),
            self.event("coding-1", "masterbot-001", CATEGORIES[1], coding),
            self.event("weights-1", "masterbot-001", CATEGORIES[2], training),
        ]
        domain_training = json.loads(json.dumps(training))
        domain_training["model_id"] = "domain-001"
        domain_training["model_class"] = "domain"
        domain_training["training"]["parameter_count"] = 45_038_208
        domain_training["training"]["trainable_parameter_count"] = 45_038_208
        events.append(
            self.event("domain-weights-1", "domain-001", CATEGORIES[2], domain_training)
        )
        report = self.report(events)
        row = next(
            item for item in report["models"] if item["model_id"] == "masterbot-001"
        )["measurements"]
        domain_row = next(
            item for item in report["models"] if item["model_id"] == "domain-001"
        )["measurements"]
        self.assertEqual(
            [row[category]["status"] for category in CATEGORIES[:3]], ["passed"] * 3
        )
        self.assertEqual(domain_row[CATEGORIES[2]]["status"], "passed")
        self.assertEqual(row[CATEGORIES[3]]["status"], "unknown")
        for category in CATEGORIES[:3]:
            expected = 2 if category == CATEGORIES[2] else 1
            self.assertEqual(report["fleet"][category]["passed_targets"], expected)
            self.assertEqual(report["fleet"][category]["denominator"], 120)
        self.assertEqual(report["fleet"][CATEGORIES[3]]["unknown_targets"], 120)

    def test_image_distillation_requires_rights_visual_runtime_and_independent_holdout(
        self,
    ):
        image = self.evidence / "source-image.png"
        image.write_bytes(b"rights-cleared test image bytes")
        visual_output = self.evidence / "visual-output.json"
        visual_output.write_text(
            json.dumps({"caption": "synthetic chart with rising trend"}),
            encoding="utf-8",
        )
        evidence = {
            "model_id": "masterbot-001",
            "model_class": "masterbot",
            "task_id": "image-task-1",
            "image_asset_path": image.name,
            "image_asset_sha256": hashlib.sha256(image.read_bytes()).hexdigest(),
            "image_source_url": "https://example.org/rights-cleared-image",
            "image_license": "CC-BY-4.0",
            "rights_approval_ref": "image-rights-1",
            "rights_status": "APPROVED_FOR_IMAGE_DISTILLATION",
            "visual_output_path": visual_output.name,
            "visual_output_sha256": hashlib.sha256(
                visual_output.read_bytes()
            ).hexdigest(),
            "visual_runtime": {
                "vision_capable": True,
                "runtime_id": "vision-runtime-1",
            },
            "assessment": {
                "evaluator_id": "visual-eval-1",
                "passed": True,
                "independent_holdout": True,
                "holdout_used_for_training": False,
            },
        }
        event = self.event("image-1", "masterbot-001", CATEGORIES[3], evidence)
        report = self.report([event])
        row = report["models"][0]["measurements"]
        self.assertEqual(row[CATEGORIES[3]]["status"], "passed")
        self.assertEqual(row[CATEGORIES[0]]["status"], "unknown")
        self.assertEqual(row[CATEGORIES[1]]["status"], "unknown")
        self.assertEqual(row[CATEGORIES[2]]["status"], "unknown")
        self.assertEqual(report["fleet"][CATEGORIES[3]]["passed_targets"], 1)

    def test_image_distillation_without_vision_runtime_or_rights_is_blocked(self):
        evidence = {
            "model_id": "masterbot-001",
            "model_class": "masterbot",
            "task_id": "image-task-2",
        }
        event = self.event("image-2", "masterbot-001", CATEGORIES[3], evidence)
        report = self.report([event])
        self.assertEqual(
            report["models"][0]["measurements"][CATEGORIES[3]]["status"], "blocked"
        )

    def test_pr_safe_rollup_blocks_signed_events_without_trusted_hmac_key(self):
        event = self.event(
            "no-key",
            "masterbot-001",
            CATEGORIES[0],
            {
                "model_id": "masterbot-001",
                "source_ref": "approved-source",
                "rights_status": "APPROVED",
                "teach_back": "complete",
                "assessment": {"evaluator_id": "independent", "passed": True},
            },
        )
        self.write_events([event])
        report = build_report(
            self.registry, self.events, self.evidence, "2026-12-14", None
        )
        self.assertEqual(
            report["models"][0]["measurements"][CATEGORIES[0]]["status"], "blocked"
        )
        self.assertIn(
            "trusted_runtime_hmac_secret_unavailable",
            report["models"][0]["measurements"][CATEGORIES[0]]["blockers"],
        )

    def test_invalid_attestation_never_passes(self):
        event = self.event(
            "study-2",
            "masterbot-001",
            CATEGORIES[0],
            {
                "model_id": "masterbot-001",
                "lesson_id": "lesson-2",
                "source_provenance": "https://example.org",
                "rights_approval_ref": "rights",
                "rights_status": "VERIFIED",
                "teach_back": "explanation",
                "assessment": {"evaluator_id": "eval", "passed": True},
            },
        )
        event["attestation_hmac_sha256"] = "0" * 64
        report = self.report([event])
        self.assertEqual(
            report["models"][0]["measurements"][CATEGORIES[0]]["status"], "blocked"
        )

    def test_missing_trusted_key_blocks_even_a_well_formed_signature(self):
        event = self.event(
            "study-no-key",
            "masterbot-001",
            CATEGORIES[0],
            {
                "model_id": "masterbot-001",
                "lesson_id": "lesson-3",
                "source_provenance": "https://example.org",
                "rights_approval_ref": "rights",
                "rights_status": "VERIFIED",
                "teach_back": "explanation",
                "assessment": {"evaluator_id": "eval", "passed": True},
            },
        )
        self.write_events([event])
        report = build_report(
            self.registry, self.events, self.evidence, "2026-12-14", None
        )
        self.assertEqual(
            report["models"][0]["measurements"][CATEGORIES[0]]["status"], "blocked"
        )

    def test_unknown_model_is_rejected_and_does_not_change_counts(self):
        event = self.event(
            "study-3",
            "unregistered-model",
            CATEGORIES[0],
            {"model_id": "unregistered-model"},
        )
        report = self.report([event])
        self.assertEqual(
            report["rejected_events"][0]["reason"], "unknown_or_malformed_model_id"
        )
        self.assertEqual(report["fleet"][CATEGORIES[0]]["unknown_targets"], 120)


if __name__ == "__main__":
    unittest.main()
