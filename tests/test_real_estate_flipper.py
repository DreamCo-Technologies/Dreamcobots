import tempfile
import unittest
from pathlib import Path

from buddy.gps.hustle_ledger import BuddyGPSLedger
from buddy.hustles.real_estate_flipper import ContractFlippingEngine


class ContractFlippingEngineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ledger = BuddyGPSLedger(Path(self.temp.name) / "gps.sqlite")
        self.engine = ContractFlippingEngine(self.ledger)

    def tearDown(self):
        self.temp.cleanup()

    def valid_lead(self):
        return {
            "deal_id": "deal-1", "state": "WI", "zip_code": "53545",
            "arv_low": 200000, "arv_high": 215000, "repair_low": 12000,
            "repair_high": 18000, "seller_contract_price": 90000,
            "target_assignment_fee": 10000, "closing_holding_buffer": 3000,
            "buyer_discount": 0.70, "days_on_market": 75,
            "property_signal_tags": ["stale_listing"],
            "source_provenance_verified": True, "emd_required": 0,
            "inspection_period_days": 14, "no_unfunded_obligations_confirmed": True,
            "verified_cash_sales_1mi_90d": 3, "cash_sales_source_verified": True,
            "identified_vetted_buyers": 2, "verified_buyer_matches": 1,
            "buyer_match_evidence_verified": True,
            "jurisdiction_review_status": "APPROVED_FOR_THIS_WORKFLOW",
        }

    def test_qualifies_only_for_human_review_when_all_gates_pass(self):
        result = self.engine.evaluate_deal(tenant_id="tenant-a", user_id="user-a", lead=self.valid_lead())
        self.assertTrue(result["qualified_for_human_review"])
        self.assertTrue(result["human_approval_required"])
        self.assertFalse(result["external_actions_enabled"])
        self.assertEqual(result["hustle_score"], 100)
        self.assertIn("gps_receipt", result)

    def test_unreviewed_jurisdiction_blocks_even_high_score(self):
        lead = self.valid_lead()
        lead["jurisdiction_review_status"] = "NOT_REVIEWED"
        result = self.engine.evaluate_deal(tenant_id="tenant-a", user_id="user-a", lead=lead)
        self.assertFalse(result["qualified_for_human_review"])
        self.assertIn("JURISDICTION_REVIEW_REQUIRED_OR_BLOCKED", result["risk_flags"])

    def test_cash_sales_do_not_claim_identified_buyers(self):
        lead = self.valid_lead()
        lead["identified_vetted_buyers"] = 0
        lead["buyer_match_evidence_verified"] = False
        result = self.engine.evaluate_deal(tenant_id="tenant-a", user_id="user-a", lead=lead)
        self.assertEqual(result["evidence"]["verified_buyer_matches"], 0)
        self.assertTrue(result["evidence"]["cash_sales_are_not_buyer_identity_proof"])

    def test_no_cash_is_not_claimed_without_verified_funding_and_no_obligations(self):
        lead = self.valid_lead()
        lead["emd_required"] = 100
        lead["buyer_funded_emd_verified"] = False
        result = self.engine.evaluate_deal(tenant_id="tenant-a", user_id="user-a", lead=lead)
        self.assertFalse(result["qualified_for_human_review"])
        self.assertIn("ZERO_CASH_NOT_VERIFIED", result["risk_flags"])

    def test_verified_buyer_funded_emd_is_not_counted_as_user_cash(self):
        lead = self.valid_lead()
        lead["emd_required"] = 500
        lead["buyer_funded_emd_verified"] = True
        lead["title_company_escrow_confirmation"] = True
        lead["no_unfunded_obligations_confirmed"] = True
        self.engine.evaluate_deal(tenant_id="tenant-a", user_id="user-a", lead=lead)
        with self.ledger._connect() as conn:
            row = conn.execute(
                "SELECT upfront_cash_required FROM gps_hustle_events WHERE deal_id = ?",
                ("deal-1",),
            ).fetchone()
        self.assertEqual(row["upfront_cash_required"], 0.0)

    def test_invalid_negative_and_nonfinite_inputs_are_rejected(self):
        for value in (-1, float("nan"), float("inf")):
            lead = self.valid_lead()
            lead["arv_low"] = value
            with self.assertRaises(ValueError):
                self.engine.evaluate_deal(tenant_id="tenant-a", user_id="user-a", lead=lead)

    def test_all_qualified_strategies_require_a_verified_buyer_match(self):
        lead = self.valid_lead()
        lead["verified_buyer_matches"] = 0
        lead["buyer_match_evidence_verified"] = False
        result = self.engine.evaluate_deal(tenant_id="tenant-a", user_id="user-a", lead=lead)
        self.assertFalse(result["qualified_for_human_review"])
        self.assertIn("NO_VERIFIED_PREMATCHED_BUYER", result["risk_flags"])

    def test_co_wholesale_requires_verified_partner_agreement_and_assignability(self):
        lead = self.valid_lead()
        lead["strategy"] = "co_wholesale_jv"
        result = self.engine.evaluate_deal(tenant_id="tenant-a", user_id="user-a", lead=lead)
        self.assertFalse(result["qualified_for_human_review"])
        self.assertIn("CO_WHOLESALE_JV_PARTNER_AGREEMENT_OR_ASSIGNABILITY_UNVERIFIED", result["risk_flags"])
        lead.update({"verified_jv_partner": True, "jv_agreement_approved": True, "contract_assignability_verified": True})
        approved = self.engine.evaluate_deal(tenant_id="tenant-a", user_id="user-a", lead=lead)
        self.assertTrue(approved["qualified_for_human_review"])
    def test_watchtower_property_signals_are_recognized_by_underwriting(self):\n        signals = [\n            "foreclosure_filing", "foreclosure_auction_notice", "reo_listing",\n            "estate_property_listing", "court_ordered_property_sale_listing",\n            "stale_listing", "price_reduction", "as_is_listing", "cash_only_listing",\n            "vacant_property_verified", "code_violation_verified",\n        ]\n        for signal in signals:\n            with self.subTest(signal=signal):\n                lead = self.valid_lead()\n                lead["property_signal_tags"] = [signal]\n                result = self.engine.evaluate_deal(tenant_id="tenant-a", user_id="user-a", lead=lead)\n                self.assertEqual(result["hustle_score"], 100)\n    def test_personal_life_event_tags_do_not_score_distress(self):
        lead = self.valid_lead()
        lead["property_signal_tags"] = ["probate", "divorce", "inherited"]
        lead["days_on_market"] = 0
        result = self.engine.evaluate_deal(tenant_id="tenant-a", user_id="user-a", lead=lead)
        self.assertEqual(result["hustle_score"], 70)


if __name__ == "__main__":
    unittest.main()
