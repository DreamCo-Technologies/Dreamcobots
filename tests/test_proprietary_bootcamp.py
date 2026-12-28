import json
import unittest
from pathlib import Path

from scripts.build_dreamco_curriculum import SOURCE, build
from scripts.run_bootcamp_mastery_evaluations import evaluate
from scripts.validate_curriculum_completeness import validate as validate_curriculum
from scripts.validate_original_content import validate as validate_original
from scripts.validate_120_division_education_contract import validate as validate_divisions
from scripts.build_bootcamp_learning_maps import build as build_learning_maps

ROOT = Path(__file__).resolve().parents[1]


class ProprietaryBootcampTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = json.loads(SOURCE.read_text(encoding="utf-8"))
        cls.curriculum = build(cls.source)

    def test_seven_colleges_and_g0_g6_are_complete(self):
        self.assertEqual(validate_curriculum(self.curriculum), [])
        self.assertEqual(self.curriculum["summary"]["course_count"], 49)
        self.assertEqual(self.curriculum["summary"]["lesson_count"], 147)

    def test_original_content_screen_passes_without_claiming_legal_clearance(self):
        self.assertEqual(validate_original(self.curriculum), [])
        self.assertFalse(self.curriculum["summary"]["training_permission_granted"])
        self.assertFalse(self.curriculum["publication_gate"]["automatic_publication"])

    def test_canonical_120_division_invariants(self):
        payload = json.loads((ROOT / "config/generated/canonical-120-division-catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(validate_divisions(payload), [])

    def test_learning_maps_cover_all_120_and_require_owner_review(self):
        payload = build_learning_maps()
        self.assertEqual(payload["summary"]["division_count"], 120)
        self.assertEqual(len(payload["items"]), 120)
        self.assertEqual(payload["summary"]["owner_approved_mappings"], 0)
        self.assertTrue(all(row["mapping_status"] != "owner_approved" for row in payload["items"]))

    def test_mastery_evaluator_never_awards_mastery(self):
        payload = evaluate([{
            "division_id": "masterbot-001", "course_id": "ai-machine-learning-g0",
            "learner_id": "student-1", "lesson_attempt_ref": "attempt-1",
            "exercise_result_ref": "exercise-1", "assessment_result_ref": "assessment-1",
            "unseen_transfer_result_ref": "transfer-1", "test_run_sha": "a" * 40,
            "evidence_sha256": "b" * 64, "signature_verification_ref": "verification-1",
            "review_status": "approved", "signature_verified_by_trusted_verifier": True,
            "exercise_passed": True, "assessment_passed": True, "unseen_transfer_passed": True
        }])
        self.assertEqual(payload["summary"]["eligible_for_trusted_verifier"], 1)
        self.assertEqual(payload["summary"]["mastery_awards"], 0)
        self.assertFalse(payload["items"][0]["mastery_awarded"])


if __name__ == "__main__":
    unittest.main()
