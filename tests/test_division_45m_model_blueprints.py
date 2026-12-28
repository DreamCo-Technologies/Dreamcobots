import unittest
from pathlib import Path

from tools.build_division_45m_model_blueprints import (
    ARCHITECTURE,
    build,
    count_parameters,
)


class DivisionModelBlueprintTests(unittest.TestCase):
    def test_workflow_references_real_files_and_checks_committed_artifact(self):
        root = Path(__file__).resolve().parents[1]
        workflow = root / ".github/workflows/buddy-division-45m-model-blueprints.yml"
        content = workflow.read_text(encoding="utf-8")
        for name in (
            "tools/build_division_45m_model_blueprints.py",
            "tests/test_division_45m_model_blueprints.py",
            "config/generated/division-45m-model-blueprints.json",
        ):
            self.assertTrue((root / name).is_file())
            self.assertIn(name, content)
        self.assertIn(
            "run: python tools/build_division_45m_model_blueprints.py --check", content
        )
        self.assertNotIn(
            "run: python tools/build_division_45m_model_blueprints.py\n", content
        )

    def test_reference_architecture_is_matches_exact_54m_architecture(self):
        count = count_parameters(ARCHITECTURE)
        self.assertEqual(count, 54342144)
        self.assertLess(abs(count - 54342144), 100000)

    def test_builds_one_design_only_blueprint_for_each_division(self):
        registry = {
            "divisions": [{"id": i, "name": f"Division{i}"} for i in range(1, 66)]
        }
        result = build(registry, b'{"registry":"fixture"}')
        self.assertEqual(result["division_count"], 65)
        self.assertEqual(result["trained_model_count"], 0)
        self.assertEqual(result["actual_parameter_count"], 54342144)
        self.assertTrue(
            all(
                row["training_status"] == "design_only_not_trained"
                for row in result["blueprints"]
            )
        )
        self.assertTrue(
            all(row["training_approved"] is False for row in result["blueprints"])
        )
        self.assertTrue(
            all(row["model_family"] == "masterbot" for row in result["blueprints"])
        )
        self.assertEqual(
            result["blueprints"][0]["model_id"],
            "dreamco/masterbot/001-division1-54342144",
        )
        self.assertTrue(
            all(
                row["architecture_decision_id"] == "APR-021"
                for row in result["blueprints"]
            )
        )
        self.assertTrue(
            all(row["weights_sha256"] is None for row in result["blueprints"])
        )

    def test_rejects_incomplete_or_duplicate_registry(self):
        with self.assertRaises(ValueError):
            build({"divisions": [{"id": 1, "name": "OnlyOne"}]}, b"{}")
        duplicates = [{"id": i, "name": f"D{i}"} for i in range(1, 65)] + [
            {"id": 64, "name": "Duplicate"}
        ]
        with self.assertRaises(ValueError):
            build({"divisions": duplicates}, b"{}")


if __name__ == "__main__":
    unittest.main()
