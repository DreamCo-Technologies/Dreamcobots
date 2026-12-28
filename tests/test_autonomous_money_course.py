"""Offline contract tests for the Autonomous Revenue Bootcamp course."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from buddy.bootcamp.autonomous_money_course import AutonomousMoneyBootcampCourse
from scripts.export_autonomous_money_course import DEFAULT_JSONL, export_course


EXPECTED_CODES = ["MON-101", "MON-201", "MON-301", "MON-401", "MON-501", "MON-601"]


class AutonomousMoneyBootcampCourseTests(unittest.TestCase):
    def test_default_export_is_quarantined_outside_training_ingestion_path(self):
        self.assertEqual(DEFAULT_JSONL.parts[-4:-1], ("data", "bootcamp", "candidates"))
        self.assertNotIn("training", DEFAULT_JSONL.parts)
    def test_course_has_six_ordered_tiers_and_complete_delegation_contract(self):
        course = AutonomousMoneyBootcampCourse()
        catalog = course.get_course_catalog()
        self.assertEqual(catalog["schema"], "dreamco.autonomous_money_course.v1")
        self.assertEqual(catalog["total_modules"], 6)
        self.assertEqual([module["course_code"] for module in catalog["modules"]], EXPECTED_CODES)
        for module in catalog["modules"]:
            self.assertEqual(
                set(module["task_delegation_matrix"]),
                {"ai_buddy", "software", "robots", "human_owner"},
            )
            self.assertGreaterEqual(len(module["teach_back_questions"]), 2)
            self.assertEqual(
                len(module["teach_back_questions"]),
                len(module["teach_back_reference_answers"]),
            )
            self.assertTrue(module["lab"]["grading_rubric"])

    def test_unit_economics_lab_arithmetic_is_exact(self):
        solution = AutonomousMoneyBootcampCourse.MODULES[0].lab.reference_solution
        self.assertIn("11.90", solution)
        self.assertIn("370.10", solution)
        self.assertIn("92.525%", solution)

    def test_mao_lab_arithmetic_is_exact_and_qualified(self):
        solution = AutonomousMoneyBootcampCourse.MODULES[3].lab.reference_solution
        self.assertIn("107,000", solution)
        self.assertIn("assumption", solution.lower())

    def test_export_includes_lessons_labs_and_all_teach_backs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            jsonl_path = root / "autonomous_money_course.jsonl"
            catalog_path = root / "autonomous_money_course_catalog.json"
            receipt = export_course(jsonl_path=jsonl_path, catalog_path=catalog_path)
            rows = [
                json.loads(line)
                for line in jsonl_path.read_text(encoding="utf-8").splitlines()
            ]
            catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        self.assertEqual(receipt["modules_count"], 6)
        self.assertEqual(receipt["training_pairs_count"], 24)
        self.assertEqual(receipt["teach_back_pairs_count"], 12)
        self.assertEqual(len(rows), 24)
        self.assertFalse(catalog["training_eligibility"]["eligible_for_training"])
        self.assertTrue(all(row["training_eligible"] is False for row in rows))
        self.assertEqual(len({row["sample_id"] for row in rows}), len(rows))
        for row in rows:
            self.assertEqual(len(row["messages"]), 3)
            self.assertEqual(
                [message["role"] for message in row["messages"]],
                ["system", "user", "assistant"],
            )
            self.assertEqual(len(row["sha256"]), 64)

    def test_export_is_deterministic_for_same_curriculum(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = root / "first.jsonl"
            second = root / "second.jsonl"
            export_course(first, root / "first.json")
            export_course(second, root / "second.json")
            self.assertEqual(first.read_bytes(), second.read_bytes())


    def test_cli_imports_from_an_external_working_directory_without_pythonpath(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            jsonl_path = root / "candidate.jsonl"
            catalog_path = root / "catalog.json"
            env = os.environ.copy()
            env.pop("PYTHONPATH", None)
            result = subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).resolve().parents[1] / "scripts/export_autonomous_money_course.py"),
                    "--jsonl", str(jsonl_path),
                    "--catalog", str(catalog_path),
                ],
                cwd=root,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            receipt = json.loads(result.stdout)
            self.assertFalse(receipt["training_eligible"])
            self.assertTrue(jsonl_path.is_file())
            self.assertTrue(catalog_path.is_file())

    def test_course_rejects_incomplete_teach_back_pairs(self):
        course = AutonomousMoneyBootcampCourse()
        broken = list(course.MODULES)
        broken[0] = replace(broken[0], teach_back_reference_answers=())
        course.MODULES = tuple(broken)
        with self.assertRaisesRegex(ValueError, "teach-back"):
            course.validate()


if __name__ == "__main__":
    unittest.main()
