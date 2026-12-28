from __future__ import annotations

import unittest

from buddy.models.unified_model_fleet import (
    build_unified_model_fleet,
    validate_unified_model_fleet,
)


class UnifiedModelFleetTests(unittest.TestCase):
    def test_canonical_fleet_is_65_plus_55_independent_models(self):
        fleet = build_unified_model_fleet()
        self.assertEqual(fleet["target_model_count"], 120)
        self.assertEqual(fleet["counts"], {"masterbot_models": 65, "domain_models": 55})
        self.assertEqual(len(fleet["models"]), 120)
        self.assertEqual(
            fleet["parameter_count_target_by_family"],
            fleet["parameter_count_targets_by_family"],
        )
        self.assertEqual(len({row["model_id"] for row in fleet["models"]}), 120)
        self.assertEqual(len({row["artifact_root"] for row in fleet["models"]}), 120)
        self.assertEqual(
            fleet["parameter_count_target_by_family"],
            {"masterbot": 54_342_144, "domain": 45_038_208},
        )
        for family, target in fleet["parameter_count_target_by_family"].items():
            self.assertEqual(
                {
                    row["parameter_count_target"]
                    for row in fleet["models"]
                    if row["model_type"] == family
                },
                {target},
            )
        self.assertTrue(
            all(
                row["lifecycle_status"] == "SPECIFIED_NOT_TRAINED"
                for row in fleet["models"]
            )
        )

    def test_validator_rejects_shared_model_identity(self):
        fleet = build_unified_model_fleet()
        models = fleet["models"]
        models[1]["model_id"] = models[0]["model_id"]
        with self.assertRaisesRegex(ValueError, "model IDs must be unique"):
            validate_unified_model_fleet(models)

    def test_validator_rejects_shared_artifact_root(self):
        models = build_unified_model_fleet()["models"]
        models[1]["artifact_root"] = models[0]["artifact_root"]
        with self.assertRaisesRegex(ValueError, "artifact roots must be unique"):
            validate_unified_model_fleet(models)

    def test_validator_rejects_adapter_only_or_wrong_parameter_target(self):
        models = build_unified_model_fleet()["models"]
        models[0]["adapter_only_qualifies"] = True
        with self.assertRaisesRegex(ValueError, "adapter-only"):
            validate_unified_model_fleet(models)
        models = build_unified_model_fleet()["models"]
        models[0]["parameter_count_target"] = 45_000_000
        with self.assertRaisesRegex(ValueError, "45,038,208"):
            validate_unified_model_fleet(models)

    def test_validator_rejects_swapped_family_target(self):
        models = build_unified_model_fleet()["models"]
        masterbot = next(row for row in models if row["model_type"] == "masterbot")
        masterbot["parameter_count_target"] = 45_038_208
        with self.assertRaisesRegex(ValueError, "54,342,144"):
            validate_unified_model_fleet(models)

    def test_validator_rejects_fabricated_training_status(self):
        models = build_unified_model_fleet()["models"]
        models[0]["lifecycle_status"] = "TRAINED"
        with self.assertRaisesRegex(ValueError, "fabricate"):
            validate_unified_model_fleet(models)


if __name__ == "__main__":
    unittest.main()
