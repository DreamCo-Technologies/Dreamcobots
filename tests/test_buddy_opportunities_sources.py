import unittest

from buddy import opportunities
from buddy.opportunities.sources import (
    AUCTION_CATEGORIES,
    EVENT_CATEGORIES,
    STATES,
    default_registry,
    validate_source_registry,
)


class BuddyOpportunitySourceTests(unittest.TestCase):
    def test_package_exports_the_provider_neutral_opportunity_contract(self):
        for name in (
            "Opportunity",
            "OpportunityCatalog",
            "normalize_opportunity",
            "score_opportunity",
            "parse_ics_calendar",
            "parse_json_opportunity_feed",
            "default_registry",
            "validate_source_registry",
        ):
            assert hasattr(opportunities, name)

    def test_default_registry_covers_all_fifty_states_without_claiming_live_feeds(self):
        registry = default_registry()
        rows = registry["state_coverage"]
        assert len(STATES) == 50
        assert len(rows) == 50
        assert {row["code"] for row in rows} == set(STATES)
        assert validate_source_registry(registry) == []
        assert all(row["coverage_status"] == "discovery_required" for row in rows)
        assert (
            registry["status"]
            == "coverage_matrix_initialized_live_feed_coverage_unverified"
        )
        assert registry["policy"]["official_or_authorized_sources_only"] is True
        assert registry["policy"]["no_captcha_bypass"] is True
        assert (
            registry["policy"][
                "human_approval_required_for_bids_purchases_registrations_and_outbound_messages"
            ]
            is True
        )
        assert AUCTION_CATEGORIES
        assert EVENT_CATEGORIES

    def test_source_registry_rejects_duplicate_unknown_and_missing_state_codes(self):
        registry = default_registry()
        registry["state_coverage"][1]["code"] = registry["state_coverage"][0]["code"]
        registry["state_coverage"][2]["code"] = "ZZ"
        errors = validate_source_registry(registry)
        assert any(error.startswith("duplicate_state_code:") for error in errors)
        assert "unknown_state_code" in errors
        assert any(error.startswith("missing_states:") for error in errors)
