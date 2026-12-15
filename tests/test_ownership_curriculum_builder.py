import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ownership_curriculum_builder import validate_record


def fixture(**overrides):
    value = {
        "record_id": "test-001", "domain": "dreamco_ci_debugging_sims",
        "source_reference": "dreamco://test-fixture", "source_license": "DREAMCO_PROPRIETARY",
        "authorship_mode": "FIRST_PARTY", "prompt": "Explain the isolated test contract.",
        "completion": "Run the test in a network-disabled sandbox and verify the receipt.",
        "verification_test": "assert network_disabled", "rights_evidence_ref": "fixture:author-assignment",
        "training_permission": True, "commercial_use_allowed": True, "privacy_review": True, "pii_review": True,
    }
    value.update(overrides)
    return value


class OwnershipBuilderTests(unittest.TestCase):
    def test_first_party_candidate_never_claims_exclusive_ownership(self):
        item, decision = validate_record(fixture())
        self.assertIsNotNone(item)
        self.assertEqual(decision.decision, "CANDIDATE")
        self.assertFalse(item["claimed_exclusive_ownership"])

    def test_noncommercial_license_blocked(self):
        self.assertEqual(validate_record(fixture(source_license="CC-BY-NC-4.0"))[1].decision, "BLOCKED")

    def test_training_permission_required(self):
        self.assertEqual(validate_record(fixture(training_permission=False))[1].decision, "BLOCKED")

    def test_commercial_permission_required(self):
        self.assertEqual(validate_record(fixture(commercial_use_allowed=False))[1].decision, "BLOCKED")

    def test_cc_by_requires_attribution(self):
        record = fixture(source_license="CC-BY-4.0", authorship_mode="CLEAN_ROOM_SYNTHESIS",
                         attribution="", source_facts_for_overlap_check="alpha beta gamma delta epsilon zeta")
        self.assertEqual(validate_record(record)[1].reason, "CC_BY_ATTRIBUTION_REQUIRED")

    def test_clean_room_requires_facts(self):
        record = fixture(source_license="CC-BY-4.0", authorship_mode="CLEAN_ROOM_SYNTHESIS",
                         attribution="Required attribution")
        self.assertEqual(validate_record(record)[1].reason, "CLEAN_ROOM_FACTS_REQUIRED")

    def test_privacy_and_pii_reviews_required(self):
        self.assertEqual(validate_record(fixture(pii_review=False))[1].decision, "BLOCKED")

    def test_first_party_requires_proprietary_label(self):
        self.assertEqual(validate_record(fixture(source_license="MIT"))[1].reason,
                         "FIRST_PARTY_MUST_USE_DREAMCO_PROPRIETARY")


if __name__ == "__main__":
    unittest.main()
