"""Tests for measured, county-scoped 211 provider coverage."""
import importlib.util
import json
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "stages/09_watchtower/211_coverage_registry.py"
SPEC = importlib.util.spec_from_file_location("211_coverage_registry", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def registry():
    return {
        "schema": "dreamco.buddy.211_coverage_registry.v1",
        "operators": [{
            "operator_id": "sample-211",
            "name": "Sample County 211",
            "official_url": "https://211.example.org/",
            "access_channels": ["phone", "web"],
            "coverage_areas": [{
                "state_code": "WI",
                "county_name": "Rock County",
                "coverage_status": "verified",
                "verification_source_url": "https://211.example.org/coverage",
                "last_verified_at": "2026-12-08",
                "service_categories": ["food", "housing", "utilities"],
            }],
        }],
    }


class CoverageRegistryTests(unittest.TestCase):
    def test_real_wisconsin_seed_only_claims_explicit_rock_county(self):
        data = json.loads((ROOT / "config/watchtower/211-coverage-registry.json").read_text())
        result = MODULE.report_211_coverage(
            data, state_code="WI", county_name="Rock County", as_of=date(2026, 12, 9),
        )
        self.assertEqual(result["status"], "verified_for_requested_county")
        canonical = MODULE.report_211_coverage(
            data, state_code="WI", county_name="Rock", as_of=date(2026, 12, 9),
        )
        self.assertEqual(canonical["status"], result["status"])
        self.assertEqual(
            [row["operator_id"] for row in canonical["operators"]],
            ["united_way_dane_county_211"],
        )
        self.assertEqual([row["operator_id"] for row in result["operators"]], ["united_way_dane_county_211"])
        self.assertFalse(result["nationwide_completeness_claim"])
        self.assertFalse(result["all_211_services_claim"])
        self.assertEqual(result["operators"][0]["service_categories"], [])

    def test_wisconsin_211_directory_maps_all_72_counties_without_category_claims(self):
        data = json.loads((ROOT / "config/watchtower/211-coverage-registry.json").read_text())
        areas = [area for operator in data["operators"] for area in operator["coverage_areas"]]
        counties = [area["county_name"].casefold() for area in areas]
        self.assertEqual(len(data["operators"]), 7)
        self.assertEqual(len(counties), 72)
        self.assertEqual(len(set(counties)), 72)
        self.assertTrue(all(area["state_code"] == "WI" for area in areas))
        self.assertTrue(all(area["coverage_status"] == "verified" for area in areas))
        self.assertTrue(all(area["service_categories"] == [] for area in areas))
        self.assertFalse(data["nationwide_completeness_claim"])
        self.assertFalse(data["all_211_services_claim"])

    def test_real_wisconsin_seed_does_not_infer_unlisted_state_county_pair(self):
        data = json.loads((ROOT / "config/watchtower/211-coverage-registry.json").read_text())
        result = MODULE.report_211_coverage(
            data, state_code="NE", county_name="Rock County", as_of=date(2026, 12, 9),
        )
        self.assertEqual(result["status"], "not_catalogued_for_requested_county")
        self.assertEqual(result["operators"], [])

    def test_verified_county_and_requested_categories_are_reported(self):
        result = MODULE.report_211_coverage(
            registry(), state_code="wi", county_name="Rock County",
            required_categories=["food", "housing"], as_of=date(2026, 12, 9),
        )
        self.assertEqual(result["status"], "verified_for_requested_county_and_categories")
        self.assertEqual(result["verified_fresh_operator_count"], 1)
        self.assertFalse(result["nationwide_completeness_claim"])
        self.assertFalse(result["all_211_services_claim"])
        self.assertEqual(result["coverage_scope"], "requested county and categories only")

    def test_missing_categories_produce_partial_status(self):
        result = MODULE.report_211_coverage(
            registry(), state_code="WI", county_name="Rock County",
            required_categories=["food", "childcare"], as_of=date(2026, 12, 9),
        )
        self.assertEqual(result["status"], "verified_partial_for_requested_categories")
        self.assertEqual(result["missing_requested_categories"], ["childcare"])

    def test_neighboring_county_is_not_inferred(self):
        result = MODULE.report_211_coverage(
            registry(), state_code="WI", county_name="Dane County",
            required_categories=["food"], as_of=date(2026, 12, 9),
        )
        self.assertEqual(result["status"], "not_catalogued_for_requested_county")
        self.assertEqual(result["operators"], [])

    def test_stale_operator_is_not_counted_as_verified_fresh(self):
        data = registry()
        data["operators"][0]["coverage_areas"][0]["last_verified_at"] = "2026-01-01"
        result = MODULE.report_211_coverage(
            data, state_code="WI", county_name="Rock County",
            required_categories=["food"], as_of=date(2026, 12, 9),
        )
        self.assertEqual(result["status"], "coverage_found_but_not_verified_and_fresh")
        self.assertEqual(result["verified_fresh_operator_count"], 0)

    def test_partial_operator_is_not_treated_as_verified(self):
        data = registry()
        data["operators"][0]["coverage_areas"][0]["coverage_status"] = "partial"
        result = MODULE.report_211_coverage(
            data, state_code="WI", county_name="Rock County",
            required_categories=["food"], as_of=date(2026, 12, 9),
        )
        self.assertEqual(result["status"], "coverage_found_but_not_verified_and_fresh")

    def test_wisconsin_local_pilot_catalogues_city_county_and_state_sources(self):
        pilot = json.loads((ROOT / "config/global-government-pilot-wisconsin.json").read_text())
        levels = {row["type"] for row in pilot["jurisdiction_chain"]}
        self.assertTrue({"city", "county", "state"}.issubset(levels))
        self.assertEqual(pilot["verified_211_coverage"]["county_name"], "Rock County")
        self.assertEqual(pilot["verified_211_coverage"]["wisconsin_counties_mapped"], 72)
        self.assertEqual(pilot["verified_211_coverage"]["coverage_registry_operator_count"], 7)
        self.assertEqual(pilot["status"], "official_sources_catalogued_no_live_adapters")
        self.assertIn("no live integrations", pilot["truth_rule"])
        national = {row["source_id"] for row in pilot["source_inventory"] if row["level"] == "national"}
        self.assertTrue({"us_usa_gov_services_benefits", "us_grants_gov", "us_sam_assistance_listings", "us_sam_contract_opportunities", "us_sba_loans", "us_govloans", "us_studentaid"}.issubset(national))
        grants = next(row for row in pilot["source_evidence"] if row["source_url"] == "https://www.grants.gov/")
        self.assertIn("personal financial assistance", grants["claim"])

    def test_registry_rejects_missing_explicit_county(self):
        data = registry()
        del data["operators"][0]["coverage_areas"][0]["county_name"]
        with self.assertRaises(ValueError):
            MODULE.validate_211_registry(data)

    def test_registry_rejects_non_https_verification_source(self):
        data = registry()
        data["operators"][0]["coverage_areas"][0]["verification_source_url"] = "http://example.org"
        with self.assertRaises(ValueError):
            MODULE.validate_211_registry(data)

    def test_invalid_jurisdiction_is_rejected(self):
        with self.assertRaises(ValueError):
            MODULE.report_211_coverage(registry(), state_code="Wisconsin", county_name="Rock County")

if __name__ == "__main__":
    unittest.main()
