"""Regression tests for city-to-worldwide civic coverage contracts."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class GlobalCivicCoverageContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.discovery = json.loads((ROOT / "config/global-government-jurisdiction-discovery.json").read_text())
        cls.model = json.loads((ROOT / "config/global-government-operating-model.json").read_text())
        cls.opportunity = json.loads((ROOT / "config/buddy-master-scout-opportunity-resource-library-program.json").read_text())
        cls.government_os = json.loads((ROOT / "config/buddy-government-operating-system.json").read_text())

    def test_hierarchy_covers_local_and_non_us_government_types(self):
        levels = set(self.discovery["jurisdiction_hierarchy"]["levels"])
        for level in {"city_or_town_or_village_or_local_council", "county_or_district_or_department_or_municipality", "state_or_province_or_region_or_canton_or_prefecture", "country_or_sovereign_state", "tribal_or_indigenous_government", "special_district_or_public_authority", "supranational_or_multilateral"}:
            self.assertIn(level, levels)

    def test_local_enumeration_is_recursive_and_authoritative(self):
        rule = self.discovery["jurisdiction_hierarchy"]["local_enumeration"].lower()
        self.assertIn("official directories", rule)
        self.assertIn("recursively", rule)
        self.assertIn("city", rule)
        self.assertIn("tribal", rule)

    def test_all_coverage_layers_are_present(self):
        ids = {x["id"] for x in self.discovery["coverage_layers"]}
        self.assertEqual(ids, {"city_local", "county_district", "state_province_region", "national_country", "global_multilateral"})

    def test_cross_border_eligibility_is_not_assumed(self):
        rules = " ".join(self.discovery["cross_border_rules"]).lower()
        self.assertIn("never assume", rules)
        self.assertIn("citizenship", rules)
        self.assertIn("time zone", rules)

    def test_coverage_is_measured_not_claimed(self):
        rule = self.discovery["coverage_truth_rule"].lower()
        self.assertIn("auditable denominator", rule)
        metrics = set(self.model["coverage_measurement"])
        for field in {"jurisdictions_discovered", "service_categories_mapped_per_jurisdiction", "working_adapters", "stale_sources", "unresolved_sources"}:
            self.assertIn(field, metrics)

    def test_multilateral_funding_and_procurement_sources_are_catalogued(self):
        adapters = json.loads((ROOT / "config/global-government-source-adapters.json").read_text())
        ids = {source["id"] for source in adapters["sources"]}
        for source_id in {"un_global_marketplace", "world_bank_procurement", "eu_funding_tenders", "undp_procurement_notices", "adb_procurement", "afdb_procurement", "idb_procurement", "gef_projects", "green_climate_fund"}:
            self.assertIn(source_id, ids)
        self.assertTrue(adapters["global_adapter_policy"]["no_cross_border_assumption"])
        m49 = next(source for source in adapters["sources"] if source["id"] == "un_m49_country_area_codes")
        self.assertEqual(m49["official_url"], "https://unstats.un.org/unsd/methodology/m49/overview/")
        self.assertIn("not a sovereignty", m49["live_claim_rule"].lower())

    def test_global_jurisdiction_discovery_uses_m49_only_as_statistical_seed(self):
        seed = self.discovery["country_area_seed"]
        self.assertEqual(seed["source_id"], "un_m49_country_area_codes")
        self.assertIn("do not determine sovereignty", seed["identity_policy"].lower())
        self.assertEqual(seed["seed_status"], "fetch_adapter_implemented_population_pending")
        self.assertEqual(seed["normalizer_module"], "stages/09_watchtower/global_jurisdiction_seed.py")
        self.assertEqual(seed["fetch_function"], "fetch_m49_overview_seed")
        self.assertEqual(seed["parser_function"], "parse_m49_overview_html")

    def test_credit_card_matching_is_consent_based_and_never_promises_approval(self):
        contract = self.opportunity["profile_matching_and_automation"]["credit_card_matching_contract"]
        self.assertIn("user_supplied_credit_score_band", contract["consent_only_profile_fields"])
        self.assertIn("race", contract["prohibited_profile_fields"])
        self.assertTrue(any("hard credit inquiry" in gate.lower() and "approval" in gate.lower() for gate in contract["action_gates"]))
        self.assertTrue(any("prequalification is not approval" in item.lower() for item in contract["output_requirements"]))
        policy = self.government_os["safety_and_truth"]["credit_cards"]
        self.assertIn("No hard credit inquiry", policy["hard_inquiry"])

    def test_cfpb_credit_card_disclosure_sources_are_not_live_offer_claims(self):
        civic = json.loads((ROOT / "config/watchtower/civic-opportunity-sources.json").read_text())
        sources = {source["source_id"]: source for source in civic["sources"]}
        self.assertIn("us-cfpb-card-agreements", sources)
        self.assertIn("us-cfpb-card-terms-survey", sources)
        self.assertIn("not individualized offers", sources["us-cfpb-card-agreements"]["purpose"])
        adapters = json.loads((ROOT / "config/global-government-source-adapters.json").read_text())
        adapter_ids = {source["id"] for source in adapters["sources"]}
        self.assertIn("us_cfpb_card_agreements", adapter_ids)
        self.assertIn("us_cfpb_card_terms_survey", adapter_ids)

    def test_specialized_scouts_cover_global_jurisdictions_and_multilateral_opportunities(self):
        scouts = {row["id"]: row["mission"] for row in self.opportunity["specialized_scouts"]}
        self.assertIn("global-jurisdiction-discovery-scout", scouts)
        self.assertIn("multilateral-funding-and-procurement-scout", scouts)
        self.assertIn("canton", scouts["government-services-scout"])
        self.assertIn("village", scouts["government-services-scout"])
        self.assertIn("multilateral", scouts["government-contract-fit-scout"].lower())
        self.assertIn("foreign_registered_business", self.opportunity["profile_matching_and_automation"]["applicant_profiles"])
        self.assertIn("multilateral_grant", self.opportunity["profile_matching_and_automation"]["funding_classes"])

    def test_global_opportunity_classes_include_financing_and_contracts(self):
        categories = set(self.model["global_opportunity_categories"])
        self.assertIn("government procurement and subcontracting", categories)
        self.assertIn("loans guarantees and development finance", categories)
        self.assertIn("multilateral and humanitarian funding", categories)

if __name__ == "__main__":
    unittest.main()
