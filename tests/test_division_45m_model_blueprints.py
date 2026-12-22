import json
import unittest
from pathlib import Path

from tools.build_division_54m_model_blueprints import ARCHITECTURE, build, count_parameters


class DivisionModelBlueprintTests(unittest.TestCase):
    def test_reference_architecture_matches_exact_54342144_architecture(self):
        count = count_parameters(ARCHITECTURE)
        self.assertEqual(count, 54342144)
        self.assertLess(abs(count - 54342144), 100000)

    def test_builds_one_design_only_blueprint_for_each_division(self):
        registry = {"divisions": [{"id": i, "name": f"Division{i}"} for i in range(1, 66)]}
        result = build(registry, b'{"registry":"fixture"}')
        self.assertEqual(result["division_count"], 65)
        self.assertEqual(result["trained_model_count"], 0)
        self.assertEqual(result["actual_parameter_count"], 54342144)
        self.assertTrue(all(row["training_status"] == "SPECIFIED_NOT_TRAINED" for row in result["blueprints"]))
        self.assertTrue(all(row["training_approved"] is False for row in result["blueprints"]))
        self.assertTrue(all(row["weights_sha256"] is None for row in result["blueprints"]))

    def test_legacy_45m_masterbot_blueprints_are_explicitly_superseded_and_unmeasured(self):
        root = Path(__file__).resolve().parents[1]
        legacy = json.loads(
            (root / "config/generated/division-45m-model-blueprints.json").read_text(encoding="utf-8")
        )
        self.assertFalse(legacy["canonical"])
        self.assertEqual(legacy["status"], "SUPERSEDED_LEGACY_MASTERBOT_BLUEPRINTS_NOT_CANONICAL")
        self.assertIsNone(legacy["actual_parameter_count"])
        self.assertEqual(legacy["actual_parameter_count_status"], "NOT_MEASURED")
        self.assertEqual(legacy["trained_model_count"], 0)

    def test_rejects_incomplete_or_duplicate_registry(self):
        with self.assertRaises(ValueError):
            build({"divisions": [{"id": 1, "name": "OnlyOne"}]}, b"{}")
        duplicates = [{"id": i, "name": f"D{i}"} for i in range(1, 65)] + [{"id": 64, "name": "Duplicate"}]
        with self.assertRaises(ValueError):
            build({"divisions": duplicates}, b"{}")


if __name__ == "__main__":
    unittest.main()
