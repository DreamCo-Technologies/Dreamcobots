from __future__ import annotations
import sqlite3
import tempfile
import unittest
from pathlib import Path
from dreamco_platform.privacy.community_contributions import (
    CommunityContributionError, CommunityContributionLedger, CommunityContributionRequest,
)

def request(**overrides):
    values = dict(
        owner_user_id="user-123", source_id="source-project",
        encrypted_payload_reference="vault://user-123/community-source",
        content_form="verified_procedure", title="Reusable local workflow",
        payload={"summary": "A generalized workflow", "steps": ["inspect", "test", "verify"]},
        license_id="CC-BY-4.0", explicit_opt_in=True,
        community_consent_receipt_reference="consent:community:user-123:v1",
        cross_user_sharing_opt_in=True,
        cross_user_consent_receipt_reference="consent:cross-user:user-123:v1",
        source_rights_verified=True, rights_evidence_reference="rights:source-project:v1",
        provenance_reference="provenance:source-project:v1", privacy_review_passed=True,
    )
    values.update(overrides)
    return CommunityContributionRequest(**values)

class CommunityContributionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ledger = CommunityContributionLedger(Path(self.temp.name) / "community.sqlite3")
    def tearDown(self):
        self.temp.cleanup()
    def test_staging_requires_explicit_opt_in(self):
        with self.assertRaises(CommunityContributionError):
            self.ledger.prepare(request(explicit_opt_in=False))
    def test_rejects_sensitive_third_party_minor_credentials_and_transcripts(self):
        for field in ("contains_sensitive_data", "contains_third_party_personal_data",
                      "contains_minor_data", "contains_credentials", "raw_transcript"):
            with self.subTest(field=field), self.assertRaises(CommunityContributionError):
                self.ledger.prepare(request(**{field: True}))
    def test_requires_separate_durable_consent_receipts(self):
        with self.assertRaises(CommunityContributionError):
            self.ledger.prepare(request(community_consent_receipt_reference=""))
        with self.assertRaises(CommunityContributionError):
            self.ledger.prepare(request(cross_user_consent_receipt_reference="consent:community:user-123:v1"))

    def test_rejects_identifiers_secrets_and_contact_data(self):
        for payload in ({"email": "person@example.com"}, {"access_token": "secret"},
                        {"notes": "Call me at 555-555-1212"}):
            with self.subTest(payload=payload), self.assertRaises(CommunityContributionError):
                self.ledger.prepare(request(payload=payload))
    def test_aggregate_pattern_requires_cohort_of_twenty(self):
        with self.assertRaises(CommunityContributionError):
            self.ledger.prepare(request(content_form="aggregate_pattern", cohort_size=19))
        self.assertEqual(self.ledger.prepare(request(content_form="aggregate_pattern", cohort_size=20))["status"], "PENDING_REVIEW")
    def test_requires_rights_privacy_review_license_and_provenance(self):
        for change in ({"source_rights_verified": False}, {"privacy_review_passed": False},
                       {"license_id": "UNLICENSED"}, {"provenance_reference": ""}):
            with self.subTest(change=change), self.assertRaises(CommunityContributionError):
                self.ledger.prepare(request(**change))
    def test_approval_precedes_export_and_export_is_owner_scoped(self):
        receipt = self.ledger.prepare(request())
        cid = receipt["contribution_id"]
        with self.assertRaises(CommunityContributionError):
            self.ledger.preview_package(cid, owner_user_id="user-123", payload=request().payload)
        self.ledger.approve(cid, reviewer_reference="review:123", human_review_passed=True)
        preview = self.ledger.preview_package(cid, owner_user_id="user-123", payload=request().payload)
        self.assertTrue(preview["publication_requires_separate_confirmation"])
        with self.assertRaises(CommunityContributionError):
            self.ledger.confirm_publication(cid, owner_user_id="user-123",
                confirmed_payload_sha256="0" * 64, explicit_confirmation=True)
        with self.assertRaises(CommunityContributionError):
            self.ledger.confirm_publication(cid, owner_user_id="user-123",
                confirmed_payload_sha256=preview["payload_sha256"], explicit_confirmation=False)
        with self.assertRaises(CommunityContributionError):
            self.ledger.preview_package(cid, owner_user_id="other-user", payload=request().payload)
        self.ledger.confirm_publication(cid, owner_user_id="user-123",
            confirmed_payload_sha256=preview["payload_sha256"], explicit_confirmation=True)
        package = self.ledger.export_package(cid, owner_user_id="user-123", payload=request().payload)
        self.assertFalse(package["owner_identity_included"])
        self.assertEqual(package["license"], "CC-BY-4.0")
    def test_publication_receipt_and_revocation(self):
        receipt = self.ledger.prepare(request())
        cid = receipt["contribution_id"]
        self.ledger.approve(cid, reviewer_reference="review:123", human_review_passed=True)
        preview = self.ledger.preview_package(cid, owner_user_id="user-123", payload=request().payload)
        self.ledger.confirm_publication(cid, owner_user_id="user-123",
            confirmed_payload_sha256=preview["payload_sha256"], explicit_confirmation=True)
        with self.assertRaises(CommunityContributionError):
            self.ledger.record_publication(cid, publication_receipt="")
        self.ledger.record_publication(cid, publication_receipt="github:repo:commit:abc123")
        revoked = self.ledger.revoke(cid, owner_user_id="user-123")
        self.assertTrue(revoked["future_distribution_stopped"])
        self.assertTrue(revoked["external_takedown_request_required"])
        self.assertTrue(revoked["copies_already_downloaded_or_forked_may_persist"])
        with self.assertRaises(CommunityContributionError):
            self.ledger.export_package(cid, owner_user_id="user-123", payload=request().payload)
    def test_preview_rejects_changed_payload_and_ledger_does_not_store_payload(self):
        receipt = self.ledger.prepare(request())
        cid = receipt["contribution_id"]
        self.ledger.approve(cid, reviewer_reference="review:123", human_review_passed=True)
        changed = {"summary": "Changed content"}
        with self.assertRaises(CommunityContributionError):
            self.ledger.preview_package(cid, owner_user_id="user-123", payload=changed)
        with sqlite3.connect(self.ledger.path) as db:
            columns = {row[1] for row in db.execute("PRAGMA table_info(community_contributions)")}
        self.assertNotIn("payload_json", columns)
        self.assertIn("payload_reference_fingerprint", columns)
        self.assertIn("community_consent_fingerprint", columns)
        self.assertIn("cross_user_consent_fingerprint", columns)
        self.assertIn("consent_policy_version", columns)

    def test_wrong_owner_cannot_revoke(self):
        receipt = self.ledger.prepare(request())
        with self.assertRaises(CommunityContributionError):
            self.ledger.revoke(receipt["contribution_id"], owner_user_id="other-user")

if __name__ == "__main__":
    unittest.main()
