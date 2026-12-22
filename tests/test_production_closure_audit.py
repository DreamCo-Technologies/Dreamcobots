import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ProductionClosureContractTests(unittest.TestCase):
    def test_120_model_fleet_and_parameter_formula(self):
        fleet = json.loads((ROOT / "config/model-fleet-120-registry.json").read_text(encoding="utf-8"))
        self.assertEqual(fleet["canonical_model_count"], 120)
        self.assertEqual(len(fleet["masterbot_models"]), 65)
        self.assertEqual(len(fleet["domain_models"]), 55)
        arch = fleet["architecture"]
        h = arch["hidden_size"]
        layers = arch["layers"]
        intermediate = arch["intermediate_size"]
        vocab = arch["vocab_size"]
        count = vocab * h + layers * (4 * h * h + 3 * h * intermediate + arch["norms_per_layer"] * h) + h
        self.assertEqual(count, 45_038_208)
        self.assertEqual(arch["formula_parameter_count"], count)
        self.assertIsNone(arch["measured_runtime_parameter_count"])
        masterbot_arch = fleet["masterbot_architecture"]
        masterbot_count = (
            masterbot_arch["vocab_size"] * masterbot_arch["hidden_size"]
            + masterbot_arch["layers"] * (
                4 * masterbot_arch["hidden_size"] ** 2
                + 3 * masterbot_arch["hidden_size"] * masterbot_arch["intermediate_size"]
                + masterbot_arch["norms_per_layer"] * masterbot_arch["hidden_size"]
            )
            + masterbot_arch["hidden_size"]
        )
        self.assertEqual(masterbot_count, 54_342_144)
        self.assertEqual(masterbot_arch["formula_parameter_count"], masterbot_count)
        self.assertIsNone(masterbot_arch["measured_runtime_parameter_count"])
        self.assertTrue(all(
            row["parameter_count_target"] == 54_342_144
            for row in fleet["masterbot_models"]
        ))

    def test_domain_profiles_are_independent_training_targets(self):
        domains = json.loads((ROOT / "config/domain-55-training-registry.json").read_text(encoding="utf-8"))
        self.assertEqual(domains["canonical_count"], 55)
        self.assertEqual(len(domains["domains"]), 55)
        by_name = {row["domain_name"]: row for row in domains["domains"]}
        self.assertEqual(by_name["DreamHealth"]["division_number"], 48)
        self.assertEqual(by_name["DreamScience"]["division_number"], 47)
        self.assertEqual(len({row["model_id"] for row in domains["domains"]}), 55)
        self.assertEqual(len({row["artifacts"]["root"] for row in domains["domains"]}), 55)
        self.assertTrue(all(row["parameter_count_target"] == 45_038_208 for row in domains["domains"]))
        self.assertTrue(all(row["shared_trainable_weights"] is False for row in domains["domains"]))

    def test_approved_crosswalk_has_no_unresolved_mappings(self):
        crosswalk = json.loads((ROOT / "config/generated/masterbot-55-domain-crosswalk.json").read_text(encoding="utf-8"))
        self.assertEqual(crosswalk["status"], "owner_approved_github_identity_attested")
        counts = crosswalk["counts"]
        self.assertEqual(counts["domain_divisions"], 55)
        self.assertEqual(counts["masterbots"], 65)
        self.assertEqual(counts["unresolved_domain_divisions"], 0)
        self.assertEqual(counts["unresolved_masterbots"], 0)
        self.assertEqual(counts["approved_primary_domain_mappings"], 45)
        self.assertEqual(counts["approved_collaborator_mappings"], 10)
        self.assertEqual(counts["approved_shared_platform_services"], 20)


if __name__ == "__main__":
    unittest.main()
