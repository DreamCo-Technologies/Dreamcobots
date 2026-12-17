import unittest

from services.opportunity_engine.bridge import handle


class OpportunityBridgeTests(unittest.TestCase):
    def test_client_cannot_inject_payment_receipts_to_claim_revenue(self):
        card = {
            "idea_id": "bridge_test", "title": "Example service", "category": "service",
            "source_evidence_url": "https://example.com/idea", "detected_at": "2026-12-01T00:00:00Z",
            "target_buyer": {"role": "owner", "company_size": "1-5", "niche": "bookkeeping"},
            "workflow": {"recurring_task": "monthly close", "deadline": "day five"},
            "deliverable_outcome": "Document queue", "suggested_pricing": {"setup_usd": 100, "monthly_retainer_usd": 20, "est_monthly_cost_usd": 2},
            "lead_source": "public directory", "proof_hook": "test with dummy records",
            "buddy_adapters": ["workflow"], "adapter_coverage_pct": 90,
            "validation_evidence": {
                "pain_sources": ["https://example.com/pain"], "existing_price_anchor_usd": 50,
                "existing_price_anchor_url": "https://example.com/pricing", "workaround_today": "manual work",
                "smoke_test_metrics": {"clicks": 2, "evidence_url": "https://example.com/test"},
                "commitment_rule": {"target_paid_customers": 1, "deadline_days": 30, "deadline_at": "2027-01-01T00:00:00Z", "auto_archive_if_missed": True},
                "settled_payment_receipts": [{"provider_event_id": "fake", "customer_id": "fake", "amount_usd": 100, "settled_at": "2026-12-16T00:00:00Z", "status": "settled", "verified": True}],
                "buyer_commitments": [{"commitment_type": "signed_loi", "verified": True, "evidence_url": "https://example.com/fake-loi"}],
            },
            "status": "revenue_verified",
        }
        result = handle({"operation": "evaluate_opportunity", "card": card})
        self.assertTrue(result["ok"])
        self.assertNotEqual(result["result"]["status"], "revenue_verified")
        self.assertEqual(result["result"]["validation_evidence"]["verified_paid_customer_count"], 0)
        self.assertEqual(result["result"]["autonomy_level"], "supervised")

    def test_client_cannot_inject_free_resources_into_verified_feed(self):
        fake = {"resource_id": "fake", "title": "Fake free resource", "visible": True, "is_truly_free": True}
        result = handle({"operation": "evaluate_resources", "resources": [fake], "user_eligibility_tags": ["individual"]})
        self.assertTrue(result["ok"])
        self.assertEqual(result["resources"], [])

    def test_role_matching_returns_archetypes_not_vacancies(self):
        result = handle({"operation": "match_roles", "title": "travel itinerary designer", "description": "create family vacation guides"})
        self.assertTrue(result["ok"])
        self.assertTrue(any(item["role_id"] == "travel_itinerary_designer" for item in result["matches"]))
        self.assertTrue(all(item["availability_status"] == "catalogued_not_a_live_opening" for item in result["matches"]))

    def test_role_catalog_is_exposed_as_archetypes(self):
        result = handle({"operation": "list_roles"})
        self.assertTrue(result["ok"])
        self.assertGreaterEqual(len(result["roles"]), 60)
        self.assertTrue(all(role["availability_status"] == "catalogued_not_a_live_opening" for role in result["roles"]))

    def test_travel_proposal_bridge_never_authorizes_booking(self):
        result = handle({"operation": "build_travel_package", "package": {
            "target_persona": "Family", "season_window": "Spring", "base_cost_estimate_usd": 100,
            "markup_or_fee_model": {"type": "fixed_fee", "amount_usd": 10},
            "supplier_links": ["https://supplier.example/trip"], "cancellation_policy": "See supplier terms.",
            "disclosures": ["No booking included."], "booking_type": "hosted_booking"
        }})
        self.assertTrue(result["ok"])
        self.assertFalse(result["result"]["bookable"])
        self.assertFalse(result["result"]["booking_gate"]["authorized"])


if __name__ == "__main__":
    unittest.main()
