import json
import unittest

from scripts.build_dreamco_curriculum import SOURCE, build
from scripts.build_curriculum_ownership_manifest import build as build_ownership
from scripts.validate_bootcamp_release_contract import validate_release, DIVISIONS


class BootcampReleaseContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = json.loads(SOURCE.read_text(encoding="utf-8"))
        cls.curriculum = build(cls.source)
        cls.divisions = json.loads(DIVISIONS.read_text(encoding="utf-8"))
        cls.ownership = build_ownership(cls.curriculum)

    def test_valid_candidate_bundle_passes_without_promoting_it(self):
        self.assertEqual(validate_release(self.source, self.curriculum, self.divisions, self.ownership), [])
        self.assertEqual(self.ownership["summary"]["verified_ownership_count"], 0)
        self.assertEqual(self.ownership["summary"]["training_eligible_count"], 0)

    def test_rejects_ownership_promotion_without_review(self):
        altered = json.loads(json.dumps(self.ownership))
        altered["records"][0]["ownership_status"] = "VERIFIED"
        self.assertTrue(any("must remain CANDIDATE" in item for item in validate_release(
            self.source, self.curriculum, self.divisions, altered
        )))

    def test_rejects_fabricated_signed_receipt(self):
        altered = json.loads(json.dumps(self.ownership))
        altered["records"][0]["signed_provenance_receipt"] = "receipt://invented"
        self.assertTrue(any("must not fabricate a signed receipt" in item for item in validate_release(
            self.source, self.curriculum, self.divisions, altered
        )))

    def test_rejects_automatic_publication_and_mastery(self):
        altered = json.loads(json.dumps(self.curriculum))
        altered["publication_gate"]["automatic_publication"] = True
        altered["summary"]["mastery_awards"] = 1
        errors = validate_release(self.source, altered, self.divisions, self.ownership)
        self.assertTrue(any("automatic curriculum publication" in item for item in errors))
        self.assertTrue(any("must never award mastery" in item for item in errors))

    def test_rejects_invalid_hash_and_duplicate_asset_identity(self):
        altered = json.loads(json.dumps(self.ownership))
        altered["records"][0]["asset_sha256"] = "not-a-hash"
        altered["records"][1]["asset_id"] = altered["records"][0]["asset_id"]
        errors = validate_release(self.source, self.curriculum, self.divisions, altered)
        self.assertTrue(any("invalid SHA-256" in item for item in errors))
        self.assertTrue(any("duplicate ownership asset_id" in item for item in errors))


if __name__ == "__main__":
    unittest.main()
