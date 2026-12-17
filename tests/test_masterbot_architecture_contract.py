from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path

from buddy.models.architecture_contract import count_parameters, inspect_decision, require_resolved_architecture

COMMON = {"tie_word_embeddings": True, "attention_bias": False, "mlp_bias": False, "normalization": "rmsnorm", "final_norm": True, "positional_embedding": "rotary_parameter_free", "key_value_heads": 8, "hidden_activation": "silu"}
APR020 = {**COMMON, "vocab_size": 512, "hidden_size": 384, "layers": 19, "attention_heads": 8, "intermediate_size": 1536, "norms_per_layer": 2}
LATER = {**COMMON, "vocab_size": 32000, "hidden_size": 512, "layers": 12, "attention_heads": 8, "intermediate_size": 1376, "norms_per_layer": 2}

class MasterbotArchitectureContractTests(unittest.TestCase):
    def test_apr020_topology_matches_exact_45038208_formula(self):
        self.assertEqual(count_parameters(APR020), 45_038_208)

    def test_later_requested_topology_calculates_to_54342144_not_45m(self):
        self.assertEqual(count_parameters(LATER), 54_342_144)
        self.assertNotEqual(count_parameters(LATER), 45_038_208)

    def test_checked_in_conflict_is_explicit_and_blocks_optimizer_execution(self):
        report = inspect_decision()
        self.assertEqual(report["decision"]["status"], "OWNER_DECISION_REQUIRED")
        self.assertFalse(report["decision"]["training_execution_allowed"])
        self.assertEqual(report["decision"]["runtime_parameter_count_evidence"]["status"], "NOT_MEASURED_NO_VERIFIED_MODEL_INSTANCE")
        self.assertIsNone(report["decision"]["runtime_parameter_count_evidence"]["measured_parameter_count"])
        with self.assertRaisesRegex(PermissionError, "optimizer execution is blocked"):
            require_resolved_architecture()

    def test_resolved_contract_requires_target_to_equal_formula_count(self):
        decision = {
            "schema": "dreamco.model_architecture_decision.v1",
            "status": "RESOLVED",
            "training_execution_allowed": True,
            "alternatives": [
                {"id": "APR-020", "architecture": APR020, "derived_parameter_count": 45_038_208},
                {"id": "LATER", "architecture": LATER, "derived_parameter_count": 54_342_144},
            ],
            "resolution": {"architecture": APR020, "parameter_count_target": 45_038_208},
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "decision.json"
            path.write_text(json.dumps(decision), encoding="utf-8")
            result = require_resolved_architecture(path)
            self.assertEqual(result["parameter_count"], 45_038_208)
            decision["resolution"]["parameter_count_target"] = 45_000_000
            path.write_text(json.dumps(decision), encoding="utf-8")
            with self.assertRaisesRegex(PermissionError, "must equal"):
                require_resolved_architecture(path)

    def test_invalid_attention_geometry_is_rejected(self):
        bad = dict(APR020, hidden_size=512, attention_heads=7, key_value_heads=7)
        with self.assertRaisesRegex(ValueError, "even RoPE"):
            count_parameters(bad)

    def test_grouped_query_attention_cannot_reuse_full_mha_parameter_formula(self):
        bad = dict(APR020, key_value_heads=4)
        with self.assertRaisesRegex(ValueError, "full multi-head attention"):
            count_parameters(bad)

if __name__ == "__main__":
    unittest.main()
