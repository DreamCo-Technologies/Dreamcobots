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
REGISTERED_PARAMETER_TARGET = 45_038_208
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
            count_parameters(NONCANONICAL_45M_TEST_FIXTURE), REGISTERED_PARAMETER_TARGET
        )

    def test_canonical_masterbot_topology_preserves_54342144_parameter_conflict(self):
        self.assertEqual(CANONICAL_MASTERBOT["vocab_size"], 32000)
        self.assertEqual(CANONICAL_MASTERBOT["hidden_size"], 512)
        self.assertEqual(CANONICAL_MASTERBOT["layers"], 12)
        self.assertEqual(CANONICAL_MASTERBOT["attention_heads"], 8)
        self.assertEqual(CANONICAL_MASTERBOT["intermediate_size"], 1376)
        self.assertEqual(count_parameters(CANONICAL_MASTERBOT), CANONICAL_FORMULA_COUNT)
        self.assertNotEqual(CANONICAL_FORMULA_COUNT, REGISTERED_PARAMETER_TARGET)
        self.assertEqual(
            CANONICAL_FORMULA_COUNT - REGISTERED_PARAMETER_TARGET, 9_303_936
        )

    def test_owner_approved_topology_still_blocks_optimizer_execution(self):
        report = inspect_decision()
        decision = report["decision"]
        self.assertEqual(
            decision["status"], "OWNER_APPROVED_CANONICAL_MASTERBOT_ARCHITECTURE"
        )
        self.assertFalse(decision["training_execution_allowed"])
        self.assertEqual(
            decision["parameter_count_target_currently_registered"],
            CANONICAL_FORMULA_COUNT,
        )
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
        self.assertEqual(evidence["status"], "NOT_MEASURED_NO_VERIFIED_MODEL_INSTANCE")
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
                    "derived_parameter_count": REGISTERED_PARAMETER_TARGET,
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
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "decision.json"
            path.write_text(json.dumps(decision), encoding="utf-8")
            result = require_resolved_architecture(path)
            self.assertEqual(result["parameter_count"], CANONICAL_FORMULA_COUNT)
            resolution = decision["resolution"]
            resolution["parameter_count_target"] = REGISTERED_PARAMETER_TARGET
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


if __name__ == "__main__":
    unittest.main()
