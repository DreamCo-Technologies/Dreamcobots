"""Tests for the repository inventory-only frontier readiness scanner."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.scan_frontier_readiness import scan_repo


class FrontierReadinessScannerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def touch(self, relative: str, content: str = "") -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def test_reports_existing_repository_layout_without_claiming_runtime_readiness(self):
        for directory in ("buddy", "buddy_os", "framework", "schemas", "benchmarks", "evidence", ".github/workflows"):
            (self.root / directory).mkdir(parents=True, exist_ok=True)
        self.touch("capabilities/demo.capability.json", "{}")
        self.touch("buddy_os/assets/digital_asset_registry.py")
        self.touch("buddy/models/provider_runtime.py")
        self.touch("stages/05_model_foundry/train_tokenizer.py")
        self.touch("stages/05_model_foundry/pack_tokens.py")
        self.touch("stages/05_model_foundry/train_weights.py")
        self.touch("stages/05_model_foundry/generate_self_play_pairs.py")
        self.touch("buddy/datasets/private_holdout_runner.py")
        self.touch("tools/validate_ai_college_graduation_evidence.py")
        self.touch(".github/workflows/repository-test-matrix.yml")
        self.touch(".github/workflows/frontier-claim-trust-gate.yml")
        self.touch(".github/workflows/benchmark_500_matrix.yml")
        self.touch(".github/workflows/buddy-bootcamp-curriculum-refresh.yml")
        self.touch("tools/export_gguf.py")
        self.touch("artifacts/demo/model.gguf")
        self.touch("config/ai-college-task-routing-policy.json",
                   "tier_1_ai tier_2_robot tier_3_swarm_collaboration tier_4_human_mandatory")
        self.touch("config/ai-college-task-assignments.json",
                   '{"lanes":{"1":{"tier_1_ai":["task-1"],"tier_2_robot":[],"tier_3_swarm_collaboration":[],"tier_4_human_mandatory":[]}}}')
        self.touch("config/buddy-universal-departments-and-technical-tiers.json",
                   json.dumps({"status": "catalogued_owner_review_and_coverage_pending",
                               "universal_departments": [{} for _ in range(8)],
                               "technical_tiers": [{} for _ in range(6)]}))

        report = scan_repo(self.root)
        self.assertEqual(report["capability_status"]["tokenizer_and_weights"]["status"], "FOUND")
        self.assertEqual(report["workflow_coverage"]["Repository Test Matrix"]["status"], "FOUND")
        self.assertEqual(report["readiness_signals"]["quantization_export"]["status"], "ARTIFACTS_AND_SCRIPT_FOUND")
        self.assertEqual(report["readiness_signals"]["four_tier_task_lead_taxonomy"]["status"], "FOUND")
        self.assertEqual(report["readiness_signals"]["four_tier_task_assignment_coverage"]["status"], "ASSIGNMENTS_PRESENT")
        self.assertEqual(report["readiness_signals"]["curriculum_coverage"]["universal_department_count"], 8)
        self.assertEqual(report["readiness_signals"]["curriculum_coverage"]["technical_tier_count"], 6)
        self.assertEqual(report["readiness_signals"]["curriculum_coverage"]["requested_eight_departments_and_six_technical_tiers"],
                         "MANIFEST_DEFINED_OWNER_REVIEW_AND_COVERAGE_PENDING")
        self.assertIn("not whether code executes correctly", " ".join(report["limitations"]))

    def test_missing_repository_components_are_reported_as_gaps(self):
        report = scan_repo(self.root)
        self.assertEqual(report["file_count"], 0)
        self.assertEqual(report["capability_status"]["tokenizer_and_weights"]["status"], "MISSING")
        self.assertEqual(report["readiness_signals"]["checkpoint_inventory"]["status"], "NO_CHECKPOINT_FILES_TRACKED")
        self.assertTrue(report["frontier_gaps"])

    def test_empty_four_tier_assignment_matrix_is_reported(self):
        self.touch("config/ai-college-task-routing-policy.json",
                   "tier_1_ai tier_2_robot tier_3_swarm_collaboration tier_4_human_mandatory")
        self.touch("config/ai-college-task-assignments.json",
                   '{"lanes":{"1":{"tier_1_ai":[],"tier_2_robot":[],"tier_3_swarm_collaboration":[],"tier_4_human_mandatory":[]}}}')
        report = scan_repo(self.root)
        self.assertEqual(
            report["readiness_signals"]["four_tier_task_assignment_coverage"]["status"],
            "POLICY_DEFINED_ASSIGNMENTS_EMPTY",
        )
        self.assertTrue(any("zero assigned tasks" in gap for gap in report["frontier_gaps"]))

    def test_reports_partial_onet_task_assignment_coverage(self):
        self.touch("data/onet/onet-task-index.json", json.dumps({
            "schema": "dreamco.buddy_onet_task_index.v1",
            "inventory": {"complete": True},
            "tasks": [
                {"occupation_code": "11-1011.00", "task_id": "1"},
                {"occupation_code": "11-1011.00", "task_id": "2"},
            ],
        }))
        assignment = {
            "schema": "dreamco.ai_college_task_assignments.v1",
            "lanes": {
                "1": {
                    "tier_1_ai": [{
                        "task_id": "onet:11-1011.00:1",
                        "source": {"occupation_code": "11-1011.00", "record_id": "1", "rights_review_status": "approved"},
                        "execution_controls": {"execution_mode": "digital", "external_side_effects": False},
                    }],
                    "tier_2_robot": [],
                    "tier_3_swarm_collaboration": [],
                    "tier_4_human_mandatory": [],
                }
            },
        }
        self.touch("config/ai-college-task-assignments.json", json.dumps(assignment))
        report = scan_repo(self.root)
        coverage = report["readiness_signals"]["onet_task_assignment_coverage"]
        self.assertEqual(coverage["status"], "PARTIAL_OR_REVIEW_REQUIRED")
        self.assertEqual(coverage["task_index_count"], 2)
        self.assertEqual(coverage["assigned_task_count"], 1)
        self.assertEqual(coverage["pending_task_count"], 1)
        self.assertEqual(coverage["coverage_percent"], 50.0)
        self.assertEqual(coverage["rights_unapproved_count"], 0)
        self.assertEqual(coverage["execution_controls_missing_count"], 0)

    def test_large_vendor_directories_are_excluded(self):
        self.touch("node_modules/vendor/model.gguf")
        self.touch("buddy/readme.md")
        report = scan_repo(self.root)
        self.assertEqual(report["file_count"], 1)
        self.assertEqual(report["model_artifacts"]["gguf"], [])


if __name__ == "__main__":
    unittest.main()
