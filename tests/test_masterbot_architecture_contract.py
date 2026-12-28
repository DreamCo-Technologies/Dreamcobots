from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from buddy.models.architecture_contract import (
    count_parameters,
    inspect_decision,
    require_resolved_architecture,
)

COMMON = {
    "tie_word_embeddings": True,
    "attention_bias": False,
    "mlp_bias": False,
    "normalization": "rmsnorm",
    "final_norm": True,
    "positional_embedding": "rotary_parameter_free",
    "key_value_heads": 8,
    "hidden_activation": "silu",
}
REGISTERED_PARAMETER_TARGET = 54_342_144
LEGACY_FIXTURE_PARAMETER_COUNT = 45_038_208
NONCANONICAL_45M_TEST_FIXTURE = {
    **COMMON,
    "vocab_size": 512,
    "hidden_size": 384,
    "layers": 19,
    "attention_heads": 8,
    "intermediate_size": 1536,
    "norms_per_layer": 2,
}
CANONICAL_MASTERBOT = {
    **COMMON,
    "vocab_size": 32000,
    "hidden_size": 512,
    "layers": 12,
    "attention_heads": 8,
    "intermediate_size": 1376,
    "norms_per_layer": 2,
}
CANONICAL_FORMULA_COUNT = 54_342_144


class MasterbotArchitectureContractTests(unittest.TestCase):
    def test_noncanonical_45m_fixture_matches_its_declared_formula_only(self):
        self.assertEqual(
            count_parameters(NONCANONICAL_45M_TEST_FIXTURE),
            LEGACY_FIXTURE_PARAMETER_COUNT,
        )
        self.assertNotEqual(
            LEGACY_FIXTURE_PARAMETER_COUNT,
            REGISTERED_PARAMETER_TARGET,
        )

    def test_canonical_masterbot_topology_matches_owner_approved_target(self):
        self.assertEqual(CANONICAL_MASTERBOT["vocab_size"], 32000)
        self.assertEqual(CANONICAL_MASTERBOT["hidden_size"], 512)
        self.assertEqual(CANONICAL_MASTERBOT["layers"], 12)
        self.assertEqual(CANONICAL_MASTERBOT["attention_heads"], 8)
        self.assertEqual(CANONICAL_MASTERBOT["intermediate_size"], 1376)
        self.assertEqual(
            count_parameters(CANONICAL_MASTERBOT),
            CANONICAL_FORMULA_COUNT,
        )
        self.assertEqual(CANONICAL_FORMULA_COUNT, REGISTERED_PARAMETER_TARGET)

    def test_legacy_architecture_document_does_not_claim_a_fleet_wide_45m_target(self):
        legacy_doc = (
            Path(__file__).resolve().parents[1]
            / "docs/architecture/CANONICAL_120_MODEL_FLEET_45038208.md"
        ).read_text(encoding="utf-8")
        self.assertIn("APR-021 supersedes it for the 65 MasterBots", legacy_doc)
        self.assertNotIn(
            "registered parameter target remains **45,038,208**",
            legacy_doc,
        )
        self.assertNotIn("The per-model target is **45,038,208**", legacy_doc)

    def test_checked_in_owner_approval_is_explicit_and_training_remains_blocked(self):
        report = inspect_decision()
        decision = report["decision"]
        self.assertEqual(
            decision["status"],
            "OWNER_APPROVED_CANONICAL_MASTERBOT_ARCHITECTURE",
        )
        self.assertFalse(decision["training_execution_allowed"])
        self.assertEqual(
            decision["parameter_count_target_currently_registered"],
            REGISTERED_PARAMETER_TARGET,
        )
        self.assertEqual(decision["resolution"]["status"], "OWNER_APPROVED")
        self.assertEqual(
            decision["resolution"]["derived_parameter_count"],
            REGISTERED_PARAMETER_TARGET,
        )
        self.assertFalse(decision["resolution"]["training_authorized"])

        alternatives = {row["id"]: row for row in decision["alternatives"]}
        self.assertEqual(
            alternatives["APR-020"]["status"],
            "LEGACY_NONCANONICAL_TEST_FIXTURE_ONLY",
        )
        self.assertEqual(
            alternatives["LATER_PROJECT_REQUIREMENT"]["status"],
            "OWNER_APPROVED_CANONICAL_MASTERBOT_ARCHITECTURE",
        )
        self.assertEqual(
            count_parameters(alternatives["LATER_PROJECT_REQUIREMENT"]["architecture"]),
            CANONICAL_FORMULA_COUNT,
        )

        evidence = decision["runtime_parameter_count_evidence"]
        self.assertEqual(
            evidence["status"],
            "NOT_MEASURED_NO_VERIFIED_MODEL_INSTANCE",
        )
        self.assertIsNone(evidence["measured_parameter_count"])
        with self.assertRaisesRegex(PermissionError, "optimizer execution is blocked"):
            require_resolved_architecture()

    def test_hypothetical_resolution_requires_target_to_match_canonical_formula(self):
        decision = {
            "schema": "dreamco.model_architecture_decision.v1",
            "status": "RESOLVED",
            "training_execution_allowed": True,
            "alternatives": [
                {
                    "id": "LEGACY_NONCANONICAL_45M_TEST_FIXTURE",
                    "architecture": NONCANONICAL_45M_TEST_FIXTURE,
                    "derived_parameter_count": LEGACY_FIXTURE_PARAMETER_COUNT,
                },
                {
                    "id": "CANONICAL_MASTERBOT",
                    "architecture": CANONICAL_MASTERBOT,
                    "derived_parameter_count": CANONICAL_FORMULA_COUNT,
                },
            ],
            "resolution": {
                "architecture": CANONICAL_MASTERBOT,
                "parameter_count_target": CANONICAL_FORMULA_COUNT,
                "training_authorized": True,
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "decision.json"
            path.write_text(json.dumps(decision), encoding="utf-8")
            result = require_resolved_architecture(path)
            self.assertEqual(result["parameter_count"], CANONICAL_FORMULA_COUNT)

            decision["resolution"][
                "parameter_count_target"
            ] = LEGACY_FIXTURE_PARAMETER_COUNT
            path.write_text(json.dumps(decision), encoding="utf-8")
            with self.assertRaisesRegex(PermissionError, "must equal"):
                require_resolved_architecture(path)

    def test_invalid_attention_geometry_is_rejected(self):
        bad = dict(CANONICAL_MASTERBOT, attention_heads=7, key_value_heads=7)
        with self.assertRaisesRegex(ValueError, "even RoPE"):
            count_parameters(bad)

    def test_grouped_query_attention_cannot_reuse_full_mha_parameter_formula(self):
        bad = dict(NONCANONICAL_45M_TEST_FIXTURE, key_value_heads=4)
        with self.assertRaisesRegex(ValueError, "full multi-head attention"):
            count_parameters(bad)

    def test_adapter_only_entries_do_not_count_as_independent_masterbots(self):
        policy_path = (
            Path(__file__).resolve().parents[1]
            / "config"
            / "masterbot-65-offline-policy.json"
        )
        policy = json.loads(policy_path.read_text(encoding="utf-8"))
        self.assertFalse(
            policy["independence"][
                "adapter_only_models_count_as_independent_masterbots"
            ]
        )
        self.assertNotIn(
            "adapter_only_models_count_as_45m_models", policy["independence"]
        )


if __name__ == "__main__":
    unittest.main()
