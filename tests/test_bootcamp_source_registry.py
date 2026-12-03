import unittest
from hashlib import sha256
from buddy.bootcamp.source_registry import SourceKind, SourceRecord, SourceUse, build_source_plan, evaluate_source, verify_content_hash

def record(kind=SourceKind.BOOTCAMP, **overrides):
    values = dict(source_id="sample-1", kind=kind, title="Sample source",
        uri="https://example.org/data", license_id="CC0-1.0",
        rights_basis="Public-domain dedication verified", commercial_use=True,
        redistribution_allowed=True, permission_evidence="https://example.org/license",
        content_sha256=sha256(b"sample").hexdigest(),
        retrieved_at="2026-12-02T00:00:00Z", terms_reviewed_at="2026-12-02T00:00:00Z",
        attribution_text="Author, Example")
    values.update(overrides)
    return SourceRecord(**values)

class SourceRegistryTests(unittest.TestCase):
    def test_first_party_requires_and_accepts_explicit_rights(self):
        self.assertEqual(evaluate_source(record()).use, SourceUse.TRAINING_APPROVED)
    def test_documented_first_party_proprietary_content_can_be_used(self):
        item = record(license_id="proprietary", rights_basis="DreamCo owns this authored curriculum",
                      owner_or_author="DreamCo Technologies",
                      permission_evidence="dreamco-authorship:bootcamp-curriculum-v1")
        self.assertEqual(evaluate_source(item).use, SourceUse.TRAINING_APPROVED)
    def test_google_is_discovery_only(self):
        self.assertEqual(evaluate_source(record(SourceKind.GOOGLE)).use, SourceUse.DISCOVERY_ONLY)
    def test_missing_permission_is_not_approved(self):
        self.assertEqual(evaluate_source(record(permission_evidence="")).use, SourceUse.TRAINING_CANDIDATE)
    def test_unknown_license_is_blocked(self):
        self.assertEqual(evaluate_source(record(license_id="unknown")).use, SourceUse.BLOCKED)
    def test_wikipedia_requires_attribution_and_share_alike(self):
        item = record(SourceKind.WIKIPEDIA, license_id="CC BY-SA 4.0", share_alike_required=False)
        self.assertEqual(evaluate_source(item).use, SourceUse.TRAINING_CANDIDATE)
    def test_hugging_face_is_asset_scoped(self):
        decision = evaluate_source(record(SourceKind.HUGGING_FACE, revision_id="a" * 40))
        self.assertIn("verify_license_for_each_dataset_or_model_revision_not_the_platform", decision.obligations)
    def test_noncommercial_license_is_never_approved_for_commercial_training(self):
        item = record(license_id="CC BY-NC 4.0", commercial_use=False)
        self.assertEqual(evaluate_source(item, commercial_training=False).use,
                         SourceUse.TRAINING_CANDIDATE)
        self.assertEqual(evaluate_source(item, commercial_training=True).use,
                         SourceUse.BLOCKED)

    def test_attribution_required_for_cc_by_license(self):
        item = record(license_id="CC BY 4.0", attribution_text="")
        decision = evaluate_source(item)
        self.assertEqual(decision.use, SourceUse.TRAINING_CANDIDATE)
        self.assertIn("required_license_attribution_or_notice_missing", decision.reasons)

    def test_unknown_or_non_allowlisted_external_license_is_blocked(self):
        self.assertEqual(evaluate_source(record(SourceKind.OTHER, license_id="Custom License")).use,
                         SourceUse.BLOCKED)

    def test_hugging_face_requires_exact_revision_and_gated_approval(self):
        missing_revision = evaluate_source(record(SourceKind.HUGGING_FACE))
        self.assertEqual(missing_revision.use, SourceUse.TRAINING_CANDIDATE)
        gated = evaluate_source(record(SourceKind.HUGGING_FACE, revision_id="a" * 40,
                                       access_gated=True, gated_access_approved=False))
        self.assertEqual(gated.use, SourceUse.TRAINING_CANDIDATE)

    def test_share_alike_review_applies_to_all_cc_by_sa_sources(self):
        item = record(SourceKind.OTHER, license_id="CC BY-SA 4.0",
                      share_alike_required=False, share_alike_review_evidence="")
        decision = evaluate_source(item)
        self.assertEqual(decision.use, SourceUse.TRAINING_CANDIDATE)
        self.assertIn("share_alike_legal_review_missing", decision.reasons)

    def test_wikipedia_requires_separate_share_alike_review(self):
        item = record(SourceKind.WIKIPEDIA, license_id="CC BY-SA 4.0",
                      share_alike_required=True, revision_id="12345",
                      share_alike_review_evidence="")
        self.assertEqual(evaluate_source(item).use, SourceUse.TRAINING_CANDIDATE)
        approved = record(SourceKind.WIKIPEDIA, license_id="CC BY-SA 4.0",
                          share_alike_required=True, revision_id="12345",
                          share_alike_review_evidence="rights-review:wikipedia-sa-1")
        self.assertEqual(evaluate_source(approved).use, SourceUse.TRAINING_CANDIDATE)
        self.assertIn("share_alike_license_requires_separate_dataset_policy_approval",
                      evaluate_source(approved).reasons)

    def test_terms_review_must_be_current_and_timestamped(self):
        stale = record(terms_reviewed_at="2020-01-01T00:00:00Z")
        decision = evaluate_source(stale)
        self.assertEqual(decision.use, SourceUse.TRAINING_CANDIDATE)
        self.assertIn("source_terms_review_is_stale", decision.reasons)

    def test_plan_does_not_claim_training_started(self):
        plan = build_source_plan([record(), record(SourceKind.GOOGLE, source_id="google-1")])
        self.assertEqual(plan["approved_for_training"], 1)
        self.assertFalse(plan["training_started"])
    def test_hash_verification(self):
        self.assertTrue(verify_content_hash(b"sample", sha256(b"sample").hexdigest()))
        self.assertFalse(verify_content_hash(b"tampered", sha256(b"sample").hexdigest()))

if __name__ == "__main__":
    unittest.main()
