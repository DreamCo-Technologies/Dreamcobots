import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "dreamco_model_release_candidate",
    ROOT / "tools" / "build_model_release_candidate.py",
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class ModelReleaseCandidateFamilyContractTests(unittest.TestCase):
    def test_masterbot_release_candidate_requires_apr_021_size(self):
        metadata = {
            "model_id": "dreamco/masterbot/001-dreamfinance-54342144",
            "parameter_count": 54_342_144,
        }
        self.assertEqual(MODULE.resolve_model_family(metadata), "masterbot")

    def test_domain_release_candidate_keeps_separate_size(self):
        metadata = {
            "model_id": "dreamco/domain/commandcore-45038208",
            "parameter_count": 45_038_208,
        }
        self.assertEqual(MODULE.resolve_model_family(metadata), "domain")

    def test_model_id_and_family_mismatch_fails_closed(self):
        metadata = {
            "model_family": "masterbot",
            "model_id": "dreamco/domain/commandcore-45038208",
            "parameter_count": 54_342_144,
        }
        with self.assertRaisesRegex(ValueError, "different model families"):
            MODULE.resolve_model_family(metadata)

    def test_wrong_family_size_fails_closed(self):
        metadata = {
            "model_family": "masterbot",
            "model_id": "dreamco/masterbot/001-dreamfinance",
            "parameter_count": 45_038_208,
        }
        with self.assertRaisesRegex(ValueError, "masterbot checkpoint must contain exactly 54,342,144"):
            MODULE.resolve_model_family(metadata)


if __name__ == "__main__":
    unittest.main()
