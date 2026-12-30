import json
import os
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from services.opportunity_engine import bridge
from services.opportunity_engine.bridge import handle

# Resource checks expire after seven days, so fixtures must be dated relative to today.
RECENT = (datetime.now(UTC) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")


class OpportunityBridgeTests(unittest.TestCase):
    def test_client_cannot_inject_payment_receipts_to_claim_revenue(self):
        card = {
            "idea_id": "bridge_test",
            "title": "Example service",
            "category": "service",
            "source_evidence_url": "https://example.com/idea",
            "detected_at": "2026-12-01T00:00:00Z",
            "target_buyer": {
                "role": "owner",
                "company_size": "1-5",
                "niche": "bookkeeping",
            },
            "workflow": {"recurring_task": "monthly close", "deadline": "day five"},
            "deliverable_outcome": "Document queue",
            "suggested_pricing": {
                "setup_usd": 100,
                "monthly_retainer_usd": 20,
                "est_monthly_cost_usd": 2,
            },
            "lead_source": "public directory",
            "proof_hook": "test with dummy records",
            "buddy_adapters": ["workflow"],
            "adapter_coverage_pct": 90,
            "validation_evidence": {
                "pain_sources": ["https://example.com/pain"],
                "existing_price_anchor_usd": 50,
                "existing_price_anchor_url": "https://example.com/pricing",
                "workaround_today": "manual work",
                "smoke_test_metrics": {
                    "clicks": 2,
                    "evidence_url": "https://example.com/test",
                },
                "commitment_rule": {
                    "target_paid_customers": 1,
                    "deadline_days": 30,
                    "deadline_at": "2027-01-01T00:00:00Z",
                    "auto_archive_if_missed": True,
                },
                "settled_payment_receipts": [
                    {
                        "provider_event_id": "fake",
                        "customer_id": "fake",
                        "amount_usd": 100,
                        "settled_at": "2026-12-16T00:00:00Z",
                        "status": "settled",
                        "verified": True,
                    }
                ],
                "buyer_commitments": [
                    {
                        "commitment_type": "signed_loi",
                        "verified": True,
                        "evidence_url": "https://example.com/fake-loi",
                    }
                ],
            },
            "status": "revenue_verified",
        }
        result = handle({"operation": "evaluate_opportunity", "card": card})
        self.assertTrue(result["ok"])
        self.assertEqual(result["result"]["status"], "signal")
        self.assertEqual(
            result["result"]["validation_evidence"]["verified_paid_customer_count"], 0
        )
        self.assertEqual(result["result"]["autonomy_level"], "supervised")

    def test_noncommercial_free_tier_is_hidden_from_commercial_resource_feed(self):
        prior = os.environ.get("MONEY_OS_COMMERCIAL_USE_REQUIRED")
        os.environ["MONEY_OS_COMMERCIAL_USE_REQUIRED"] = "true"
        try:
            record = {
                "resource_id": "open_meteo",
                "title": "Open-Meteo",
                "category": "free_api",
                "official_url": "https://open-meteo.com/en/pricing",
                "provider_id": "open-meteo",
                "official_domain": "open-meteo.com",
                "resolved_url": "https://open-meteo.com/en/pricing",
                "http_status": 200,
                "value_type": "ongoing_free_tier",
                "requires_credit_card": False,
                "requires_api_key": False,
                "requires_account": False,
                "shipping_cost_usd": 0,
                "auto_renews_paid": False,
                "commercial_use_allowed": False,
                "terms_source_url": "https://open-meteo.com/en/terms",
                "terms_resolved_url": "https://open-meteo.com/en/terms",
                "terms_http_status": 200,
                "terms_checked_at": RECENT,
                "terms_reviewed_at": RECENT,
                "terms_summary": "Non-commercial only.",
                "required_disclosures": ["No paid client use."],
                "eligibility": ["individual", "non_commercial_use"],
                "deadline": "rolling",
                "status": "rolling",
                "last_checked_at": RECENT,
                "use_case_tags": ["weather"],
            }
            result = handle(
                {
                    "operation": "evaluate_resources",
                    "resources": [record],
                    "user_eligibility_tags": ["individual", "non_commercial_use"],
                }
            )
            self.assertTrue(result["ok"])
            self.assertEqual(len(result["resources"]), 1)
            self.assertFalse(result["resources"][0]["visible"])
            self.assertTrue(result["resources"][0]["is_truly_free"])
        finally:
            if prior is None:
                os.environ.pop("MONEY_OS_COMMERCIAL_USE_REQUIRED", None)
            else:
                os.environ["MONEY_OS_COMMERCIAL_USE_REQUIRED"] = prior

    def test_opportunity_evaluation_uses_persisted_verified_free_stack_before_paid_stack(
        self,
    ):
        prior_dir = bridge.DATA_DIR
        prior_tags = os.environ.get("MONEY_OS_VERIFIED_ELIGIBILITY_TAGS")
        prior_commercial = os.environ.get("MONEY_OS_COMMERCIAL_USE_REQUIRED")
        with tempfile.TemporaryDirectory() as temp:
            bridge.DATA_DIR = Path(temp)
            os.environ["MONEY_OS_VERIFIED_ELIGIBILITY_TAGS"] = "individual"
            os.environ["MONEY_OS_COMMERCIAL_USE_REQUIRED"] = "true"
            record = {
                "resource_id": "noaa_weather_api",
                "title": "National Weather Service API",
                "category": "free_api",
                "official_url": "https://api.weather.gov/points/39.7456,-97.0892",
                "provider_id": "noaa-weather",
                "official_domain": "weather.gov",
                "resolved_url": "https://api.weather.gov/points/39.7456,-97.0892",
                "http_status": 200,
                "value_type": "ongoing_free_tier",
                "requires_credit_card": False,
                "requires_api_key": False,
                "requires_account": False,
                "shipping_cost_usd": 0,
                "auto_renews_paid": False,
                "commercial_use_allowed": True,
                "terms_source_url": "https://www.weather.gov/documentation/services-web-api",
                "terms_resolved_url": "https://www.weather.gov/documentation/services-web-api",
                "terms_http_status": 200,
                "terms_checked_at": RECENT,
                "terms_reviewed_at": RECENT,
                "terms_summary": "Free public weather API; use an identifying User-Agent and observe rate limits.",
                "required_disclosures": [
                    "Identify the client in the User-Agent.",
                    "Observe published rate limits.",
                ],
                "eligibility": ["individual"],
                "deadline": "rolling",
                "status": "rolling",
                "last_checked_at": RECENT,
                "use_case_tags": ["weather", "logistics", "ai_agents"],
            }
            (bridge.DATA_DIR / "free_resources.json").write_text(
                json.dumps({"resources": [record], "quarantined": []}), encoding="utf-8"
            )
            card = {
                "idea_id": "weather-agent",
                "title": "Weather-aware logistics assistant",
                "category": "AI automation",
                "deliverable_outcome": "Weather alerts for a delivery team",
                "lead_source": "Grants.gov",
                "proof_hook": "Pilot with one dispatch team",
                "source_evidence_url": "https://www.grants.gov",
                "buyer": {
                    "role": "Operations Manager",
                    "company_size": "small",
                    "niche": "local delivery",
                },
                "workflow": {
                    "recurring_task": "Check weather before dispatch",
                    "deadline": "Daily",
                },
                "pricing": {
                    "setup_fee_usd": 500,
                    "monthly_retainer_usd": 100,
                    "monthly_cost_usd": 10,
                },
                "adapters": ["noaa_weather_api"],
                "adapter_coverage_pct": 100,
                "detected_at": "2026-12-17T00:00:00Z",
                "resource_use_case_tags": ["weather"],
                "validation_evidence": {
                    "smoke_test_metrics": {"clicks": 500},
                    "settled_payment_receipts": [{"verified": True}],
                },
            }
            result = bridge.handle({"operation": "evaluate_opportunity", "card": card})
            self.assertTrue(result["ok"])
            self.assertEqual(result["result"]["status"], "signal")
            self.assertEqual(
                [
                    item["resource_id"]
                    for item in result["result"]["free_resource_alternatives"]
                ],
                ["noaa_weather_api"],
            )
            self.assertTrue(result["result"]["free_resource_check_performed"])
            self.assertTrue(result["result"]["paid_stack_selection_deferred"])
            self.assertEqual(
                result["result"]["fulfillment_stack_decision"]["strategy"],
                "verified_free_first",
            )
            self.assertFalse(
                result["result"]["fulfillment_stack_decision"]["paid_spend_authorized"]
            )
        bridge.DATA_DIR = prior_dir
        if prior_tags is None:
            os.environ.pop("MONEY_OS_VERIFIED_ELIGIBILITY_TAGS", None)
        else:
            os.environ["MONEY_OS_VERIFIED_ELIGIBILITY_TAGS"] = prior_tags
        if prior_commercial is None:
            os.environ.pop("MONEY_OS_COMMERCIAL_USE_REQUIRED", None)
        else:
            os.environ["MONEY_OS_COMMERCIAL_USE_REQUIRED"] = prior_commercial

    def test_role_matching_returns_archetypes_not_vacancies(self):
        result = handle(
            {
                "operation": "match_roles",
                "title": "travel itinerary designer",
                "description": "create family vacation guides",
            }
        )
        self.assertTrue(result["ok"])
        self.assertTrue(
            any(
                item["role_id"] == "travel_itinerary_designer"
                for item in result["matches"]
            )
        )
        self.assertTrue(
            all(
                item["availability_status"] == "catalogued_not_a_live_opening"
                for item in result["matches"]
            )
        )

    def test_role_catalog_is_exposed_as_archetypes(self):
        result = handle({"operation": "list_roles"})
        self.assertTrue(result["ok"])
        self.assertGreaterEqual(len(result["roles"]), 90)
        self.assertTrue(
            all(
                role["availability_status"] == "catalogued_not_a_live_opening"
                for role in result["roles"]
            )
        )

    def test_travel_proposal_bridge_never_authorizes_booking(self):
        result = handle(
            {
                "operation": "build_travel_package",
                "package": {
                    "target_persona": "Family",
                    "season_window": "Spring",
                    "base_cost_estimate_usd": 100,
                    "markup_or_fee_model": {"type": "fixed_fee", "amount_usd": 10},
                    "supplier_links": ["https://supplier.example/trip"],
                    "cancellation_policy": "See supplier terms.",
                    "disclosures": ["No booking included."],
                    "booking_type": "hosted_booking",
                },
            }
        )
        self.assertTrue(result["ok"])
        self.assertFalse(result["result"]["bookable"])
        self.assertFalse(result["result"]["booking_gate"]["authorized"])


if __name__ == "__main__":
    unittest.main()
