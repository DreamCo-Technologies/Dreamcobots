import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class UniversalVisualTaskContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = json.loads(
            (ROOT / "config/universal_visual_task_contract.json").read_text(
                encoding="utf-8"
            )
        )
        cls.schema = json.loads(
            (ROOT / "schemas/universal_visual_task_session.schema.json").read_text(
                encoding="utf-8"
            )
        )

    def test_contract_declares_domain_neutral_modalities(self):
        self.assertEqual(
            self.policy["schema"], "dreamco.universal_visual_task_contract.v1"
        )
        self.assertEqual(
            set(self.policy["modalities"]),
            {"still_image", "live_camera", "video", "screen"},
        )
        self.assertIn(
            "automotive", self.policy["verification"]["minimum_domain_families"]
        )
        self.assertGreaterEqual(
            len(self.policy["verification"]["minimum_domain_families"]), 6
        )

    def test_capture_requires_explicit_consent_and_visible_indicator(self):
        session = self.policy["session"]
        self.assertIn("consent_receipt_id", session["required_fields"])
        self.assertTrue(any("explicit" in rule.lower() for rule in session["rules"]))
        self.assertTrue(any("indicator" in rule.lower() for rule in session["rules"]))
        self.assertIn("revoked", session["statuses"])

    def test_indicator_is_required_only_for_active_camera_or_screen_sessions(self):
        condition = self.schema["allOf"][0]["if"]["properties"]
        self.assertEqual(condition["status"]["const"], "active")
        self.assertEqual(
            condition["modalities"]["contains"]["enum"], ["live_camera", "screen"]
        )
        then = self.schema["allOf"][0]["then"]
        self.assertIn("capture_indicator_visible", then["required"])
        self.assertTrue(then["properties"]["capture_indicator_visible"]["const"])

    def test_observations_are_provenance_and_uncertainty_bound(self):
        observation = self.policy["observation"]
        self.assertIn("source_sha256", observation["required_fields"])
        self.assertIn("confidence", observation["required_fields"])
        self.assertTrue(any("unknown" in rule.lower() for rule in observation["rules"]))

    def test_task_completion_requires_evidence_and_review_boundaries(self):
        task = self.policy["task"]
        self.assertIn("evidence", task["required_fields"])
        self.assertIn("needs_review", task["step_statuses"])
        self.assertTrue(any("human review" in rule.lower() for rule in task["rules"]))

    def test_raw_visual_input_requires_vision_capable_model(self):
        self.assertTrue(
            self.policy["model_routing"][
                "raw_visual_input_requires_vision_capable_model"
            ]
        )
        self.assertTrue(
            self.policy["model_routing"]["preserve_120_independent_model_identities"]
        )

    def test_schema_fails_closed_on_unknown_properties(self):
        self.assertFalse(self.schema["additionalProperties"])
        self.assertIn("consent_receipt_id", self.schema["required"])
        self.assertIn("status", self.schema["required"])
        self.assertIn("revoked", self.schema["properties"]["status"]["enum"])


if __name__ == "__main__":
    unittest.main()
