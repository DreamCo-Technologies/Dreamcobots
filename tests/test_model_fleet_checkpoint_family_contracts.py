import unittest

from tools.verify_model_fleet_120_checkpoints import expected_family_contract


class ModelFleetCheckpointFamilyContractTests(unittest.TestCase):
    def test_masterbot_uses_apr_021_size_and_tokenizer(self):
        self.assertEqual(expected_family_contract("masterbot"), (54_342_144, 32_000, 31_732))

    def test_domain_models_keep_their_separate_size_and_tokenizer(self):
        self.assertEqual(expected_family_contract("domain"), (45_038_208, 512, 244))

    def test_unknown_family_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "unknown model family"):
            expected_family_contract("unknown")


if __name__ == "__main__":
    unittest.main()
