import tempfile
import unittest
from pathlib import Path

from buddy.gps.hustle_ledger import BuddyGPSLedger
from buddy.hustles.buyer_registry import BuyerRegistry
from buddy.hustles.property_to_buyer_workflow import evaluate_property_for_buyers
from buddy.hustles.real_estate_flipper import ContractFlippingEngine


NOW = "2026-12-13T08:00:00Z"


def signal(**updates):
    value = {
        "property_id": "parcel-123",
        "jurisdiction": "WI",
        "signal": "foreclosure_auction_notice",
        "source_name": "County public notice portal",
        "source_record_id": "notice-456",
        "source_url": "https://records.example.gov/notices/456",
        "observed_at": "2026-12-12T12:00:00Z",
        "provenance_verified": True,
        "terms_reviewed": True,
        "explicitly_marketed_for_sale": True,
        "seller_or_representative_authority_verified": True,
        "jurisdiction_status": "APPROVED_FOR_THIS_WORKFLOW",
        "owner_name": "Must not be returned",
        "owner_phone": "555-0100",
    }
    value.update(updates)
    return value


def deal(**updates):
    value = {
        "deal_id": "deal-123",
        "property_id": "parcel-123",
        "state": "WI",
        "zip_code": "53545",
        "property_type": "single_family",
        "arv_low": 200000,
        "arv_high": 215000,
        "repair_low": 12000,
        "repair_high": 18000,
        "seller_contract_price": 90000,
        "target_assignment_fee": 10000,
        "closing_holding_buffer": 3000,
        "buyer_discount": 0.70,
        "days_on_market": 75,
        "emd_required": 0,
        "inspection_period_days": 14,
        "no_unfunded_obligations_confirmed": True,
        "verified_cash_sales_1mi_90d": 3,
        "cash_sales_source_verified": True,
        "jurisdiction_review_status": "APPROVED_FOR_THIS_WORKFLOW",
        "owner_email": "must-not-be-returned@example.com",
    }
    value.update(updates)
    return value


class PropertyToBuyerWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ledger = BuddyGPSLedger(Path(self.temp.name) / "gps.sqlite")
        self.registry = BuyerRegistry(Path(self.temp.name) / "buyers.sqlite")
        self.engine = ContractFlippingEngine(self.ledger)
        self.registry.register_buyer(
            tenant_id="tenant-a",
            user_id="user-a",
            buyer_id="buyer-opaque-001",
            states=["WI"],
            zip_prefixes=["535"],
            property_types=["single_family"],
            min_purchase_price=50000,
            max_purchase_price=180000,
            max_repair_budget=30000,
            max_ltv_ratio=0.75,
            cash_capacity_proof_reviewed=True,
            proof_reference="vault://proof/buyer-opaque-001",
            proof_verified_at="2026-12-01T00:00:00Z",
            proof_expires_at="2027-01-01T00:00:00Z",
            terms_reviewed=True,
            consent_to_receive_deal_summaries=True,
        )

    def tearDown(self):
        self.temp.cleanup()

    def evaluate(self, signal_record=None, lead=None, **kwargs):
        return evaluate_property_for_buyers(
            tenant_id="tenant-a",
            user_id="user-a",
            signal_record=signal_record or signal(),
            lead=lead or deal(),
            buyer_registry=self.registry,
            underwriting_engine=self.engine,
            generated_at=NOW,
            **kwargs,
        )

    def test_verified_property_to_verified_buyer_reaches_human_review_only(self):
        result = self.evaluate()
        self.assertEqual(result["status"], "READY_FOR_HUMAN_REVIEW")
        self.assertEqual(result["buyer_match_count"], 1)
        self.assertTrue(result["underwriting"]["qualified_for_human_review"])
        self.assertTrue(result["human_approval_required"])
        self.assertFalse(result["external_actions_enabled"])
        self.assertEqual(result["underwriting"]["evidence"]["verified_buyer_matches"], 1)

    def test_stale_and_future_source_evidence_is_held(self):
        stale = self.evaluate(signal_record=signal(observed_at="2026-12-01T00:00:00Z"))
        future = self.evaluate(signal_record=signal(observed_at="2026-12-13T08:10:00Z"))
        self.assertEqual(stale["status"], "HELD_STALE_SOURCE")
        self.assertEqual(future["status"], "HELD_FUTURE_DATED_SOURCE")

    def test_personal_life_event_is_not_eligible_for_targeting(self):
        result = self.evaluate(signal_record=signal(signal="probate"))
        self.assertEqual(result["status"], "HELD_INELIGIBLE_PROPERTY_SIGNAL")
        self.assertEqual(result["buyer_match_count"], 0)

    def test_unverified_terms_or_authority_cannot_reach_buyer_matching(self):
        result = self.evaluate(signal_record=signal(terms_reviewed=False))
        self.assertEqual(result["status"], "HELD_UNVERIFIED_PROPERTY_EVIDENCE")
        self.assertEqual(result["buyer_match_count"], 0)

    def test_unconsented_buyer_is_held_and_underwriting_does_not_qualify(self):
        self.registry.register_buyer(
            tenant_id="tenant-a",
            user_id="user-a",
            buyer_id="buyer-opaque-001",
            states=["WI"],
            zip_prefixes=["535"],
            property_types=["single_family"],
            min_purchase_price=50000,
            max_purchase_price=180000,
            max_repair_budget=30000,
            max_ltv_ratio=0.75,
            cash_capacity_proof_reviewed=True,
            proof_reference="vault://proof/buyer-opaque-001",
            proof_verified_at="2026-12-01T00:00:00Z",
            proof_expires_at="2027-01-01T00:00:00Z",
            terms_reviewed=True,
            consent_to_receive_deal_summaries=False,
        )
        result = self.evaluate()
        self.assertEqual(result["buyer_match_count"], 0)
        self.assertEqual(result["buyer_match"]["held_unverified_or_expired_count"], 1)
        self.assertEqual(result["status"], "HELD_BY_UNDERWRITING_GATES")
        self.assertFalse(result["underwriting"]["qualified_for_human_review"])

    def test_owner_contact_fields_are_not_echoed_and_digest_reads_are_side_effect_free(self):
        first = self.evaluate()
        second = self.evaluate()
        serialized = repr(first).lower()
        self.assertNotIn("must-not-be-returned", serialized)
        self.assertNotIn("owner_email", serialized)
        self.assertEqual(first["underwriting"]["deal_id"], second["underwriting"]["deal_id"])
        with self.ledger._connect() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM gps_hustle_events").fetchone()[0], 0)

    def test_property_and_jurisdiction_must_match_the_source_record(self):
        with self.assertRaises(ValueError):
            self.evaluate(lead=deal(property_id="another-parcel"))
        with self.assertRaises(ValueError):
            self.evaluate(lead=deal(state="IL"))

    def test_future_proof_and_expired_proof_do_not_match(self):
        self.registry.register_buyer(
            tenant_id="tenant-a",
            user_id="user-a",
            buyer_id="buyer-opaque-003",
            states=["WI"],
            zip_prefixes=["535"],
            property_types=["single_family"],
            min_purchase_price=50000,
            max_purchase_price=180000,
            max_repair_budget=30000,
            max_ltv_ratio=0.75,
            cash_capacity_proof_reviewed=True,
            proof_reference="vault://proof/buyer-opaque-003",
            proof_verified_at="2026-12-14T00:00:00Z",
            proof_expires_at="2027-01-01T00:00:00Z",
            terms_reviewed=True,
            consent_to_receive_deal_summaries=True,
        )
        result = self.evaluate()
        self.assertEqual(result["buyer_match_count"], 1)
        self.assertEqual(result["buyer_match"]["held_unverified_or_expired_count"], 1)


if __name__ == "__main__":
    unittest.main()
