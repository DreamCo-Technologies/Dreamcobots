import unittest
from scripts.source_rights_gate import evaluate
from scripts.cleanroom_blueprint_extractor import extract
from scripts.originality_similarity_checker import compare
from scripts.build_curriculum_ownership_manifest import build as build_ownership
from scripts.build_dreamco_curriculum import SOURCE, build
import json


class CleanRoomOwnershipTests(unittest.TestCase):
    def test_rights_gate_requires_signed_approved_corpus_and_record_permissions(self):
        manifest = {
            "rights_review_status": "APPROVED",
            "signature_status": "VERIFIED",
            "signed_provenance_receipt": "receipt://verified/123",
            "training_permission": True,
            "commercial_use_permission": True,
            "privacy_review": "PASSED",
            "records": [{
                "approval_status": "APPROVED", "privacy_review": "PASSED",
                "training_permission": True, "commercial_use_permission": True,
                "source_rights_refs": ["rights://item/1"],
                "content_sha256": "a" * 64, "license_id": "Apache-2.0"
            }]
        }
        result = evaluate(manifest)
        self.assertTrue(result["eligible_for_training_gate"])
        self.assertFalse(result["training_started"])

    def test_rights_gate_blocks_unknown_license_and_missing_signature(self):
        result = evaluate({"rights_review_status": "APPROVED", "training_permission": True, "records": [{
            "approval_status": "APPROVED", "privacy_review": "PASSED",
            "training_permission": True, "commercial_use_permission": True,
            "source_rights_refs": ["rights://item/1"], "content_sha256": "a" * 64,
            "license_id": "UNKNOWN"
        }]})
        self.assertFalse(result["eligible_for_training_gate"])
        self.assertIn("independently_verified_signed_provenance_required", result["errors"])
        self.assertIn("record_0_license_not_allowlisted", result["errors"])

    def test_cleanroom_extractor_accepts_reviewed_facts_not_raw_source_prose(self):
        payload = extract({
            "source_id": "public-spec-1", "source_revision": "rev-abc",
            "rights_policy": "FACT_EXTRACTION_ONLY",
            "rights_evidence_ref": "review://rights/1",
            "human_fact_review": "APPROVED",
            "approved_facts": [{"fact": "The protocol uses a request-response exchange.", "source_locator": "section-2"}]
        })
        self.assertFalse(payload["source_prose_copied"])
        self.assertFalse(payload["training_permission_granted"])
        with self.assertRaisesRegex(ValueError, "raw source content"):
            extract({"source_text": "copied passage", "source_id": "x"})

    def test_originality_screen_flags_exact_duplicate_without_legal_clearance(self):
        text = "DreamCo-authored example explaining a system contract and its independent test."
        result = compare(text, {"source-1": text})
        self.assertTrue(result["human_review_required"])
        self.assertFalse(result["legal_clearance_established"])

    def test_ownership_manifest_keeps_candidate_status(self):
        curriculum = build(json.loads(SOURCE.read_text(encoding="utf-8")))
        manifest = build_ownership(curriculum)
        self.assertEqual(manifest["summary"]["asset_count"], 196)
        self.assertEqual(manifest["summary"]["verified_ownership_count"], 0)
        self.assertTrue(all(row["ownership_status"] == "CANDIDATE" for row in manifest["records"]))


if __name__ == "__main__":
    unittest.main()
