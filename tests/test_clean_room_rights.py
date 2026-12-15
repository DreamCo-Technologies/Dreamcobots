from __future__ import annotations

import json
import unittest
from pathlib import Path

from tools.minimal_json_schema import load_schema, validate
from buddy.datasets.clean_room_rights import (
    REQUIRED_PERMISSIONS,
    assess_clean_room_bundle,
    assess_clean_room_source,
)


def valid_source():
    return {
        "source_id": "fixture.dataset.v1",
        "title": "Fixture dataset",
        "url": "https://example.org/data/v1",
        "version": "v1",
        "sha256": "a" * 64,
        "license": "CC-BY-4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "ownership_class": "open_license_with_conditions",
        "permissions": {name: True for name in REQUIRED_PERMISSIONS},
        "attribution_required": True,
        "attribution_text": "Fixture dataset by Example Org, CC BY 4.0.",
        "share_alike_required": False,
        "rights_evidence_id": "rights-evidence-001",
        "rights_review_id": "human-review-001",
        "reviewed_at": "2026-12-15T00:00:00Z",
        "rights_review_status": "APPROVED",
        "privacy_review": "PASSED",
        "consent_status": "NOT_APPLICABLE",
        "withdrawal_check": "PASSED",
        "training_representation": "factual_blueprint",
    }


class CleanRoomRightsTests(unittest.TestCase):
    def test_all_explicit_rights_and_review_evidence_are_required(self):
        result = assess_clean_room_source(valid_source(), ["access_collect", "retain_transform", "train_models"])
        self.assertTrue(result["eligible"])
        self.assertEqual(result["status"], "ELIGIBLE_FOR_SEPARATE_DOWNSTREAM_APPROVAL")

    def test_missing_training_permission_blocks(self):
        source = valid_source()
        del source["permissions"]["train_models"]
        result = assess_clean_room_source(source, ["train_models"])
        self.assertFalse(result["eligible"])
        self.assertIn("permission_train_models_must_be_explicit_boolean", result["failures"])

    def test_false_training_permission_blocks_without_affecting_other_rights(self):
        source = valid_source()
        source["permissions"]["train_models"] = False
        result = assess_clean_room_source(source, ["train_models"])
        self.assertFalse(result["eligible"])
        self.assertIn("permission_train_models_not_granted", result["failures"])

    def test_public_url_without_revision_hash_is_not_enough(self):
        source = valid_source()
        source["sha256"] = None
        self.assertIn("source_revision_sha256_missing_or_invalid",
                      assess_clean_room_source(source, ["train_models"])["failures"])

    def test_share_alike_and_noncommercial_are_blocked_for_this_pipeline(self):
        for license_id in ("CC-BY-SA-4.0", "CC-BY-NC-4.0", "GPL-3.0-only"):
            source = valid_source()
            source["license"] = license_id
            result = assess_clean_room_source(source, ["train_models", "commercial_use"])
            self.assertFalse(result["eligible"], license_id)
            self.assertIn("license_requires_manual_or_prohibited_review", result["failures"])

    def test_verbatim_source_text_cannot_enter_clean_room_training_corpus(self):
        source = valid_source()
        source["training_representation"] = "verbatim_source"
        result = assess_clean_room_source(source, ["train_models"])
        self.assertFalse(result["eligible"])
        self.assertIn("verbatim_third_party_source_cannot_enter_clean_room_training_corpus",
                      result["failures"])

    def test_reference_only_and_unknown_ownership_cannot_train(self):
        for ownership in ("third_party_reference_only", "unknown_do_not_publish"):
            source = valid_source()
            source["ownership_class"] = ownership
            result = assess_clean_room_source(source, ["train_models"])
            self.assertFalse(result["eligible"], ownership)
            self.assertIn("ownership_class_not_eligible_for_model_training", result["failures"])

    def test_share_alike_obligation_blocks_proprietary_training(self):
        source = valid_source()
        source["share_alike_required"] = True
        result = assess_clean_room_source(source, ["train_models", "commercial_use"])
        self.assertFalse(result["eligible"])
        self.assertIn("share_alike_obligation_not_approved_for_proprietary_pipeline", result["failures"])

    def test_missing_privacy_or_consent_review_blocks(self):
        source = valid_source()
        source["privacy_review"] = "PENDING"
        source["consent_status"] = "UNKNOWN"
        result = assess_clean_room_source(source, ["train_models"])
        self.assertFalse(result["eligible"])
        self.assertIn("privacy_review_not_passed", result["failures"])
        self.assertIn("consent_status_not_verified", result["failures"])

    def test_bundle_requires_every_source_to_pass(self):
        good = valid_source()
        bad = valid_source()
        bad["source_id"] = "fixture.blocked"
        bad["permissions"]["train_models"] = False
        result = assess_clean_room_bundle([good, bad], ["train_models"])
        self.assertFalse(result["eligible"])
        self.assertEqual(result["source_count"], 2)
        self.assertTrue(any("fixture.blocked:permission_train_models_not_granted" in item
                            for item in result["failures"]))

    def test_source_rights_schema_accepts_complete_record_and_rejects_unknown_fields(self):
        root = Path(__file__).resolve().parents[1]
        schema = load_schema(root / "schemas" / "clean-room-source-rights.schema.json")
        source = valid_source()
        self.assertEqual(validate(source, schema), [])
        source["unreviewed_extra"] = True
        self.assertTrue(validate(source, schema))

    def test_empty_bundle_fails_closed(self):
        self.assertFalse(assess_clean_room_bundle([], ["train_models"])["eligible"])


if __name__ == "__main__":
    unittest.main()
