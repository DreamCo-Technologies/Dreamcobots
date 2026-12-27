import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "dreamco_benchmark_vs_baselines",
    ROOT / "scripts" / "benchmark_vs_baselines.py",
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class CompetitiveBenchmarkFamilyContractTests(unittest.TestCase):
    def test_masterbot_candidate_uses_apr_021_parameter_target(self):
        family, target = MODULE.expected_parameter_count_for_candidate(
            {"division_type": "masterbot"},
            "masterbot-001",
        )
        self.assertEqual(family, "masterbot")
        self.assertEqual(target, 54_342_144)

    def test_domain_candidate_keeps_separate_parameter_target(self):
        family, target = MODULE.expected_parameter_count_for_candidate(
            {"division_type": "domain"},
            "domain-dreamfinance",
        )
        self.assertEqual(family, "domain")
        self.assertEqual(target, 45_038_208)

    def test_model_id_and_family_mismatch_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "different model families"):
            MODULE.expected_parameter_count_for_candidate(
                {"model_family": "masterbot", "model_id": "dreamco/domain/commandcore-45038208"},
                "dreamfinance",
            )

    def test_unknown_candidate_family_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "recognized masterbot or domain"):
            MODULE.expected_parameter_count_for_candidate({}, "unknown-001")


if __name__ == "__main__":
    unittest.main()
