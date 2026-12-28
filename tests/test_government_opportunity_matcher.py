"""Tests for consent-aware public-service and opportunity matching."""
import importlib.util
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "stages/09_watchtower/government_opportunity_matcher.py"
SPEC = importlib.util.spec_from_file_location("government_opportunity_matcher", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def opportunity(**overrides):
    row = {
        "opportunity_id": "wi-small-business-support",
        "title": "Wisconsin small-business support",
        "funding_type": "grant_or_technical_assistance",
        "source_url": "https://wedc.org/build-your-small-business/",
        "applicant_types": ["small_business"],
        "jurisdictions": ["WI"],
        "eligible_uses": ["equipment", "working_capital"],
        "required_capabilities": ["manufacturing"],
        "required_naics_codes": ["332710"],
        "required_certifications": [],
        "service_categories": [],
        "required_eligibility_facts": {"active_business": True},
        "last_verified_at": "2026-12-08",
        "deadline": "2027-01-15",
        "is_open": True,
    }
    row.update(overrides)
    return row


class GovernmentOpportunityMatcherTests(unittest.TestCase):
    def test_full_consented_profile_produces_potential_match_not_approval(self):
        profile = {
            "consented_fields": [
                "applicant_type", "jurisdiction", "uses_of_funds",
                "capabilities", "naics_codes", "eligibility_facts",
            ],
            "applicant_type": "small_business",
            "jurisdiction": "WI",
            "uses_of_funds": ["equipment"],
            "capabilities": ["manufacturing"],
            "naics_codes": ["332710"],
            "eligibility_facts": {"active_business": True},
        }
        result = MODULE.match_opportunities(
            profile, [opportunity()], as_of=date(2026, 12, 9)
        )[0]
        self.assertEqual(result["status"], "potential_match_needs_official_verification")
        self.assertEqual(result["match_score"], 100)
        self.assertFalse(result["eligibility_determined"])
        self.assertFalse(result["approval_or_award_guaranteed"])
        self.assertFalse(result["credit_inquiry_authorized"])
        self.assertFalse(result["score_is_probability"])

    def test_unconsented_fields_are_not_used_or_assumed(self):
        profile = {
            "consented_fields": [],
            "applicant_type": "small_business",
            "jurisdiction": "WI",
        }
        result = MODULE.match_opportunities(
            profile, [opportunity()], as_of=date(2026, 12, 9)
        )[0]
        self.assertEqual(result["status"], "possible_match_missing_information")
        self.assertIn("applicant_type", result["unknowns_to_resolve"])
        self.assertIn("jurisdiction", result["unknowns_to_resolve"])

    def test_known_applicant_or_jurisdiction_mismatch_excludes_result(self):
        profile = {
            "consented_fields": ["applicant_type", "jurisdiction"],
            "applicant_type": "individual",
            "jurisdiction": "IL",
        }
        result = MODULE.match_opportunities(
            profile, [opportunity()], as_of=date(2026, 12, 9)
        )[0]
        self.assertEqual(result["status"], "excluded_by_known_constraint")
        self.assertIn("applicant_type_not_eligible", result["known_blockers"])
        self.assertIn("outside_service_area", result["known_blockers"])

    def test_protected_fields_do_not_change_ranking(self):
        base = {
            "consented_fields": ["applicant_type", "jurisdiction"],
            "applicant_type": "small_business",
            "jurisdiction": "WI",
        }
        with_sensitive = dict(base, race="invented", religion="invented")
        a = MODULE.match_opportunities(base, [opportunity()], as_of=date(2026, 12, 9))[0]
        b = MODULE.match_opportunities(with_sensitive, [opportunity()], as_of=date(2026, 12, 9))[0]
        self.assertEqual(a["match_score"], b["match_score"])
        self.assertEqual(a["status"], b["status"])

    def test_stale_sources_are_flagged_not_presented_as_current(self):
        result = MODULE.match_opportunities(
            {"consented_fields": ["applicant_type"], "applicant_type": "small_business"},
            [opportunity(last_verified_at="2026-01-01")],
            as_of=date(2026, 12, 9),
        )[0]
        self.assertEqual(result["source_freshness"], "stale")
        self.assertIn("source_freshness:stale", result["unknowns_to_resolve"])

    def test_required_eligibility_fact_mismatch_is_a_blocker(self):
        profile = {
            "consented_fields": ["eligibility_facts"],
            "eligibility_facts": {"active_business": False},
        }
        result = MODULE.match_opportunities(
            profile, [opportunity()], as_of=date(2026, 12, 9)
        )[0]
        self.assertEqual(result["status"], "excluded_by_known_constraint")
        self.assertIn("eligibility_fact_mismatch:active_business", result["known_blockers"])

    def test_closed_opportunity_is_excluded(self):
        result = MODULE.match_opportunities(
            {}, [opportunity(is_open=False)], as_of=date(2026, 12, 9)
        )[0]
        self.assertIn("opportunity_closed", result["known_blockers"])

    def test_non_https_or_credentialed_source_is_rejected(self):
        for url in ("http://example.org", "https://user:pass@example.org/path"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                MODULE.match_opportunities({}, [opportunity(source_url=url)])

    def test_results_are_sorted_by_score_then_identifier(self):
        rows = [
            opportunity(opportunity_id="z", title="Z", required_capabilities=[],
                        required_naics_codes=[], required_eligibility_facts={}),
            opportunity(opportunity_id="a", title="A", required_capabilities=[],
                        required_naics_codes=[], required_eligibility_facts={}),
        ]
        profile = {
            "consented_fields": ["applicant_type", "jurisdiction"],
            "applicant_type": "small_business",
            "jurisdiction": "WI",
        }
        result = MODULE.match_opportunities(profile, rows, as_of=date(2026, 12, 9))
        self.assertEqual([item["opportunity_id"] for item in result], ["a", "z"])

    def test_bad_opportunity_url_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            MODULE.match_opportunities({}, [opportunity(source_url="javascript:alert(1)")])

if __name__ == "__main__":
    unittest.main()
