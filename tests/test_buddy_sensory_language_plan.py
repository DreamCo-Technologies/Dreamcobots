"""Contract tests for Buddy's sensory, animal-sound and language curriculum plan."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CURRICULUM = ROOT / "config" / "buddy-university-curriculum.json"


class BuddySensoryLanguagePlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.plan = json.loads(CURRICULUM.read_text(encoding="utf-8"))["sensory_and_language_learning"]

    def test_plan_is_explicitly_not_a_runtime_claim(self) -> None:
        self.assertEqual(self.plan["schema"], "dreamco.sensory_language_learning_plan.v1")
        self.assertEqual(self.plan["status"], "curriculum_plan_only_runtime_and_sensor_integrations_not_verified")
        self.assertIn("not proof", self.plan["shared_governance"]["promotion_rule"].lower())

    def test_requested_non_taste_smell_senses_are_covered(self) -> None:
        scope = self.plan["scope"]
        included = set(scope["included_sensory_modalities"])
        self.assertTrue({"vision", "hearing_audio", "touch_haptics", "proprioception", "vestibular_balance", "interoception", "spatial_motion"} <= included)
        self.assertEqual(set(scope["excluded_sensory_modalities"]), {"taste", "smell"})
        self.assertEqual(len(self.plan["sensory_tracks"]), len(included))

    def test_animal_sound_plan_has_evidence_and_truth_boundaries(self) -> None:
        animal = self.plan["animal_sound_track"]
        self.assertIn("bird vocalizations", animal["supported_subjects"])
        self.assertTrue(animal["evidence"])
        self.assertTrue(any("translate animal language" in item for item in animal["boundaries"]))

    def test_language_plan_covers_multilingual_and_accessible_modes(self) -> None:
        tracks = {item["id"]: item for item in self.plan["language_learning"]["tracks"]}
        self.assertTrue({"language_foundations", "multilingual_communication", "speech_and_sign_languages", "low_resource_language_support"} <= set(tracks))
        self.assertTrue(self.plan["language_learning"]["evaluation_requirements"])

    def test_sensor_and_training_promotion_requires_independent_evidence(self) -> None:
        governance = self.plan["shared_governance"]
        self.assertTrue(governance["requirements"])
        self.assertIn("checkpoint hash", governance["training_rule"].lower())
        self.assertIn("held-out evaluation", governance["training_rule"].lower())


if __name__ == "__main__":
    unittest.main()
