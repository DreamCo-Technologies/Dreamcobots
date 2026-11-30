"""Structural acceptance tests for Buddy's Module 13 curriculum contract."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "config/buddy-operating-systems-computer-intelligence-curriculum.json"


class OperatingSystemsCurriculumTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(MANIFEST.read_text(encoding="utf-8"))

    def test_manifest_schema_and_module_numbering(self):
        self.assertEqual(
            self.data["schema"],
            "dreamco.buddy.operating_systems_computer_intelligence_curriculum.v1",
        )
        self.assertIn("Module 13", self.data["title"])
        self.assertIn("without renumbering", self.data["numbering_policy"])

    def test_sections_are_unique_and_have_topics(self):
        sections = self.data["sections"]
        ids = [section["id"] for section in sections]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(sections), 10)
        for section in sections:
            self.assertTrue(section["title"].strip())
            self.assertTrue(section["topics"])

    def test_practical_labs_and_evidence_contract_exist(self):
        self.assertGreaterEqual(len(self.data["practical_labs"]), 10)
        required = self.data["evidence_contract"]["required"]
        for field in (
            "source_license_evidence",
            "environment",
            "tool_or_command_trace",
            "test_results",
            "benchmark_measurements",
            "verified_at",
        ):
            self.assertIn(field, required)

    def test_safety_controls_are_fail_closed(self):
        safety = self.data["safety"]
        self.assertTrue(safety["authorized_systems_only"])
        self.assertTrue(safety["least_privilege"])
        self.assertTrue(safety["production_changes_require_human_approval"])
        self.assertTrue(safety["sandbox_required_for_untrusted_code"])

    def test_repository_ownership_is_defined(self):
        owners = self.data["repository_ownership"]
        for key in (
            "buddy_core",
            "edge_runner",
            "sandbox_executor",
            "model_foundry",
            "reverse_architect",
            "repo_sentinel",
            "ci_autofixer",
            "pr_auditor",
            "division_evaluator",
            "dream_brain",
            "master_teacher",
        ):
            self.assertTrue(owners.get(key), f"Missing owner contract: {key}")


if __name__ == "__main__":
    unittest.main()
