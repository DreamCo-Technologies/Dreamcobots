import json
import unittest
from pathlib import Path

from services.opportunity_engine.role_matcher import match_roles

ROOT = Path(__file__).resolve().parents[1]


class EarningRoleCatalogTests(unittest.TestCase):
    def test_catalog_has_unique_roles_and_no_live_job_or_revenue_claims(self):
        catalog = json.loads(
            (ROOT / "money_os/config/earning_roles.catalog.json").read_text()
        )
        roles = catalog["roles"]
        ids = [item["role_id"] for item in roles]
        self.assertGreaterEqual(len(roles), 90)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(
            all(
                item["availability_status"] == "catalogued_not_a_live_opening"
                for item in roles
            )
        )
        self.assertTrue(all(item["revenue_status"] == "not_realized" for item in roles))
        self.assertTrue(
            all(item["live_opportunity_required"] is True for item in roles)
        )

    def test_ai_workflow_request_matches_service_role_archetypes(self):
        matches = match_roles(
            "Build an AI agent workflow with Dify",
            "Automate customer intake and CRM updates for small businesses",
        )
        ids = {item["role_id"] for item in matches}
        self.assertIn("ai_workflow_automation", ids)
        self.assertIn("ai_agent_builder", ids)
        self.assertTrue(
            all(
                item["availability_status"] == "catalogued_not_a_live_opening"
                for item in matches
            )
        )

    def test_travel_itinerary_request_matches_travel_income_roles(self):
        matches = match_roles(
            "Travel itinerary designer",
            "Create reusable family vacation guides and digital trip packages",
        )
        ids = {item["role_id"] for item in matches}
        self.assertIn("travel_itinerary_designer", ids)

    def test_high_risk_and_publishing_roles_remain_gated(self):
        catalog = json.loads(
            (ROOT / "money_os/config/earning_roles.catalog.json").read_text()
        )
        rules = catalog["global_rules"]
        self.assertTrue(
            rules[
                "human_approval_required_for_outreach_publishing_spending_contracts_and_payouts"
            ]
        )
        self.assertTrue(
            rules["regulated_or_high_risk_roles_require_jurisdiction_review"]
        )
        self.assertTrue(rules["creator_rights_and_likeness_consent_required"])
        for role in catalog["roles"]:
            if role["category"] in {"capital_research", "asset_business"}:
                self.assertEqual(role["autonomy_class"], "research_only")


if __name__ == "__main__":
    unittest.main()
