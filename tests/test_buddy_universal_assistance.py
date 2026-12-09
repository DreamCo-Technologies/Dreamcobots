"""Contract tests for Buddy's universal-assistance entry point."""
import unittest

from buddy.universal_assistance import (
    build_opportunity_review_plan,
    rank_money_opportunities,
    route_request,
)
from money.buddy_hustle_engine import HustleProfile


class UniversalAssistanceRuntimeTests(unittest.TestCase):
    def test_catalog_route_is_explicitly_not_live_execution(self):
        result = route_request(
            domain_id="income_and_work",
            audience="job_seekers",
            goal="Find realistic work and income options",
        )
        self.assertEqual(result["status"], "catalog_route_ready")
        self.assertFalse(result["execution_started"])
        self.assertFalse(result["external_actions_enabled"])
        self.assertFalse(result["live_service_verified"])
        self.assertIn("human_approval_points", result["required_output_fields"])

    def test_unknown_domain_and_audience_fail_closed(self):
        with self.assertRaises(ValueError):
            route_request(domain_id="not-a-domain", audience="job_seekers", goal="Find work")
        with self.assertRaises(ValueError):
            route_request(domain_id="income_and_work", audience="unknown", goal="Find work")

    def test_ranked_templates_are_not_misrepresented_as_market_evidence(self):
        rows = rank_money_opportunities(
            HustleProfile(skills=("writing", "coding"), hours_per_week=8, budget=0),
            limit=5,
        )
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(row["score_kind"] == "heuristic_profile_fit_not_probability" for row in rows))
        self.assertTrue(all(row["evidence_status"] == "catalog_template_not_live_market_evidence" for row in rows))
        self.assertTrue(all(row["demand_verified"] is False for row in rows))
        self.assertTrue(all(row["earnings_verified"] is False for row in rows))

    def test_rank_limit_is_bounded(self):
        with self.assertRaises(ValueError):
            rank_money_opportunities(HustleProfile(), limit=0)
        with self.assertRaises(ValueError):
            rank_money_opportunities(HustleProfile(), limit=True)

    def test_verified_candidate_still_stops_for_human_review(self):
        result = build_opportunity_review_plan(
            opportunity_id="test-001",
            title="Local workflow automation service",
            category="software_automation",
            pitch="Build a booking and quote dashboard for a local business.",
            evidence_urls=["https://example.org/customer-interview"],
            controls={
                "source_evidence_verified": True,
                "business_identity_verified": True,
                "customer_demand_evidence": True,
                "rights_and_permissions_verified": True,
                "terms_of_service_reviewed": True,
                "required_license_verified": True,
            },
            economics={
                "expected_revenue_usd": 900,
                "startup_cost_usd": 0,
                "variable_cost_usd": 80,
                "platform_fees_usd": 20,
                "hours_required": 10,
            },
            budget_usd=0,
            software_credentials_configured=False,
            software_spending_cap_usd=0,
        )
        self.assertEqual(result["status"], "review_required")
        self.assertFalse(result["execution_performed"])
        self.assertFalse(result["external_actions_enabled"])
        self.assertFalse(result["spending_enabled"])
        self.assertFalse(result["promotion_eligible"])
        self.assertEqual(result["economics"]["estimated_net_usd"], 800)

    def test_deceptive_opportunity_is_rejected(self):
        result = build_opportunity_review_plan(
            opportunity_id="bad-001",
            title="Guaranteed returns",
            category="general",
            pitch="A guaranteed income pyramid scheme",
            evidence_urls=["https://example.org/pitch"],
            controls={"source_evidence_verified": True, "business_identity_verified": True},
            economics={},
            budget_usd=0,
        )
        self.assertEqual(result["status"], "rejected")
        self.assertFalse(result["legitimate"])
        self.assertEqual(result["steps"], [])


if __name__ == "__main__":
    unittest.main()
