import tempfile
import unittest
from pathlib import Path

from buddy.hustles.buyer_registry import BuyerRegistry, apply_verified_buyer_matches


class BuyerRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.registry = BuyerRegistry(Path(self.temp.name) / "buyers.sqlite")

    def tearDown(self):
        self.temp.cleanup()

    def register(self, **overrides):
        values = {
            "tenant_id": "tenant-a",
            "user_id": "user-a",
            "buyer_id": "buyer-opaque-001",
            "states": ["WI"],
            "zip_prefixes": ["535"],
            "property_types": ["single_family"],
            "min_purchase_price": 50000,
            "max_purchase_price": 180000,
            "max_repair_budget": 30000,
            "max_ltv_ratio": 0.75,
            "cash_capacity_proof_reviewed": True,
            "proof_reference": "vault://proof/buyer-opaque-001",
            "proof_verified_at": "2026-12-01T00:00:00Z",
            "proof_expires_at": "2027-01-01T00:00:00Z",
            "terms_reviewed": True,
            "consent_to_receive_deal_summaries": True,
        }
        values.update(overrides)
        return self.registry.register_buyer(**values)

    def match(self, **overrides):
        values = {
            "tenant_id": "tenant-a",
            "user_id": "user-a",
            "state": "WI",
            "zip_code": "53545",
            "property_type": "single_family",
            "purchase_price": 100000,
            "repair_estimate": 20000,
            "after_repair_value": 200000,
            "now": "2026-12-13T12:00:00Z",
        }
        values.update(overrides)
        return self.registry.match_buyers(**values)

    def test_verified_consented_buybox_matches_with_evidence_only(self):
        self.register()
        result = self.match()
        self.assertEqual(result["match_count"], 1)
        self.assertEqual(result["matches"][0]["buyer_id"], "buyer-opaque-001")
        self.assertTrue(result["no_contact_details_returned"])
        self.assertTrue(result["human_approval_required"])
        self.assertFalse(result["external_actions_enabled"])

    def test_tenant_and_user_isolation_prevents_cross_scope_matches(self):
        self.register()
        self.assertEqual(self.match(tenant_id="tenant-b")["match_count"], 0)
        self.assertEqual(self.match(user_id="user-b")["match_count"], 0)

    def test_unverified_or_nonconsenting_buyers_are_held(self):
        self.register(cash_capacity_proof_reviewed=False, consent_to_receive_deal_summaries=False)
        result = self.match()
        self.assertEqual(result["match_count"], 0)
        self.assertEqual(result["held_unverified_or_expired_count"], 1)

    def test_future_dated_proof_is_held(self):
        self.register(proof_verified_at="2026-12-14T00:00:00Z")
        result = self.match()
        self.assertEqual(result["match_count"], 0)
        self.assertEqual(result["held_unverified_or_expired_count"], 1)
    def test_expired_proof_is_held(self):
        self.register(proof_expires_at="2026-12-12T00:00:00Z")
        result = self.match()
        self.assertEqual(result["match_count"], 0)
        self.assertEqual(result["held_unverified_or_expired_count"], 1)

    def test_buybox_criteria_must_all_match(self):
        self.register()
        self.assertEqual(self.match(zip_code="53703")["match_count"], 0)
        self.assertEqual(self.match(property_type="land")["match_count"], 0)
        self.assertEqual(self.match(purchase_price=190000)["match_count"], 0)
        self.assertEqual(self.match(repair_estimate=40000)["match_count"], 0)

    def test_invalid_identifiers_and_criteria_are_rejected(self):
        with self.assertRaises(ValueError):
            self.register(buyer_id="A")
        with self.assertRaises(ValueError):
            self.register(buyer_id="5551234567")
        with self.assertRaises(ValueError):
            self.register(states=["Wisconsin"])
        with self.assertRaises(ValueError):
            self.register(max_ltv_ratio=1.2)

    def test_registry_result_binds_verified_evidence_for_underwriting(self):
        self.register()
        result = self.match()
        lead = apply_verified_buyer_matches({"deal_id": "deal-1"}, result, tenant_id="tenant-a", user_id="user-a")
        self.assertEqual(lead["identified_vetted_buyers"], 1)
        self.assertEqual(lead["verified_buyer_matches"], 1)
        self.assertTrue(lead["buyer_match_evidence_verified"])
        self.assertEqual(lead["verified_buyer_match_ids"], ["buyer-opaque-001"])

    def test_untrusted_match_payload_cannot_be_bound(self):
        with self.assertRaises(ValueError):
            apply_verified_buyer_matches({}, {"tenant_id": "tenant-a", "user_id": "user-a", "no_contact_details_returned": False, "matches": []}, tenant_id="tenant-a", user_id="user-a")
    def test_registry_evidence_cannot_cross_tenant_or_user_scope(self):
        self.register()
        result = self.match()
        with self.assertRaises(ValueError):
            apply_verified_buyer_matches({}, result, tenant_id="tenant-b", user_id="user-a")
        with self.assertRaises(ValueError):
            apply_verified_buyer_matches({}, result, tenant_id="tenant-a", user_id="user-b")
    def test_no_personal_contact_fields_are_returned(self):
        self.register()
        result = self.match()
        serialized = str(result).lower()
        self.assertNotIn("phone", serialized)
        self.assertNotIn("email", serialized)
        self.assertNotIn("contact_name", serialized)


if __name__ == "__main__":
    unittest.main()
