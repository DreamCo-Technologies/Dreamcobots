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
LEGACY_45M_SHAPE = {
    **COMMON,
    "vocab_size": 512,
    "hidden_size": 384,
    "layers": 19,
    "attention_heads": 8,
    "intermediate_size": 1536,
    "norms_per_layer": 2,
}
LEGACY_45M_COUNT = 45_038_208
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
    def test_superseded_45m_shape_still_counts_to_its_old_target(self):
        self.assertEqual(count_parameters(LEGACY_45M_SHAPE), LEGACY_45M_COUNT)

    def test_canonical_topology_matches_the_registered_54m_target(self):
        self.assertEqual(count_parameters(CANONICAL_MASTERBOT), CANONICAL_FORMULA_COUNT)
        self.assertEqual(CANONICAL_FORMULA_COUNT, REGISTERED_PARAMETER_TARGET)

    def test_checked_in_decision_is_apr022_and_still_blocks_optimizer_execution(self):
        report = inspect_decision()
        decision = report["decision"]
        self.assertEqual(decision["status"], "RESOLVED")
        self.assertFalse(decision["training_execution_allowed"])
        self.assertEqual(
            decision["parameter_count_target"], REGISTERED_PARAMETER_TARGET
        )
        resolution = decision["resolution"]
        self.assertEqual(resolution["decision_id"], "APR-022")
        self.assertEqual(resolution["status"], "OWNER_APPROVED")
        self.assertIn("120", resolution["scope"])
        self.assertFalse(resolution["training_authorized"])
        self.assertEqual(
            count_parameters(resolution["architecture"]), CANONICAL_FORMULA_COUNT
        )
        self.assertEqual(resolution["parameter_count_target"], CANONICAL_FORMULA_COUNT)
        alternatives = {row["id"]: row for row in decision["alternatives"]}
        self.assertEqual(
            alternatives["APR-020"]["status"], "SUPERSEDED_BY_APR_022_NOT_USED"
        )
        self.assertEqual(
            count_parameters(alternatives["APR-020"]["architecture"]), LEGACY_45M_COUNT
        )
        self.assertEqual(
            alternatives["LATER_PROJECT_REQUIREMENT"]["status"], "APPROVED_AS_APR_022"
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
                    "id": "LEGACY_45M",
                    "architecture": LEGACY_45M_SHAPE,
                    "derived_parameter_count": LEGACY_45M_COUNT,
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
            decision["resolution"]["parameter_count_target"] = LEGACY_45M_COUNT
            path.write_text(json.dumps(decision), encoding="utf-8")
            with self.assertRaisesRegex(PermissionError, "must equal"):
                require_resolved_architecture(path)
            decision["resolution"]["parameter_count_target"] = CANONICAL_FORMULA_COUNT
            decision["training_execution_allowed"] = False
            path.write_text(json.dumps(decision), encoding="utf-8")
            with self.assertRaisesRegex(PermissionError, "not turned training on"):
                require_resolved_architecture(path)

    def test_invalid_attention_geometry_is_rejected(self):
        bad = dict(CANONICAL_MASTERBOT, attention_heads=7, key_value_heads=7)
        with self.assertRaisesRegex(ValueError, "even RoPE"):
            count_parameters(bad)

    def test_grouped_query_attention_cannot_reuse_full_mha_parameter_formula(self):
        bad = dict(LEGACY_45M_SHAPE, key_value_heads=4)
        with self.assertRaisesRegex(ValueError, "full multi-head attention"):
            count_parameters(bad)


if __name__ == "__main__":
    unittest.main()
