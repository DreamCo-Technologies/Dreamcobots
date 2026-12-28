"""50-state opportunity coverage matrix; coverage targets are not live-feed claims."""

from __future__ import annotations

from typing import Any

STATES = {
    "AL": "Alabama",
    "AK": "Alaska",
    "AZ": "Arizona",
    "AR": "Arkansas",
    "CA": "California",
    "CO": "Colorado",
    "CT": "Connecticut",
    "DE": "Delaware",
    "FL": "Florida",
    "GA": "Georgia",
    "HI": "Hawaii",
    "ID": "Idaho",
    "IL": "Illinois",
    "IN": "Indiana",
    "IA": "Iowa",
    "KS": "Kansas",
    "KY": "Kentucky",
    "LA": "Louisiana",
    "ME": "Maine",
    "MD": "Maryland",
    "MA": "Massachusetts",
    "MI": "Michigan",
    "MN": "Minnesota",
    "MS": "Mississippi",
    "MO": "Missouri",
    "MT": "Montana",
    "NE": "Nebraska",
    "NV": "Nevada",
    "NH": "New Hampshire",
    "NJ": "New Jersey",
    "NM": "New Mexico",
    "NY": "New York",
    "NC": "North Carolina",
    "ND": "North Dakota",
    "OH": "Ohio",
    "OK": "Oklahoma",
    "OR": "Oregon",
    "PA": "Pennsylvania",
    "RI": "Rhode Island",
    "SC": "South Carolina",
    "SD": "South Dakota",
    "TN": "Tennessee",
    "TX": "Texas",
    "UT": "Utah",
    "VT": "Vermont",
    "VA": "Virginia",
    "WA": "Washington",
    "WV": "West Virginia",
    "WI": "Wisconsin",
    "WY": "Wyoming",
}
AUCTION_CATEGORIES = [
    "federal_surplus",
    "state_surplus",
    "county_surplus",
    "municipal_surplus",
    "police_fire_surplus",
    "school_university_surplus",
    "utility_surplus",
    "vehicle",
    "farm",
    "construction",
    "industrial",
    "estate",
    "business_liquidation",
    "real_estate",
    "storage",
]
EVENT_CATEGORIES = [
    "meetup",
    "community_group",
    "business_networking",
    "trade_show",
    "expo",
    "conference",
    "convention",
    "convention_center",
    "festival",
    "workshop",
    "job_fair",
    "startup_pitch",
    "professional_association",
    "webinar",
    "hybrid_event",
    "farmers_market",
    "craft_fair",
    "volunteer_event",
]


def default_registry() -> dict[str, Any]:
    return {
        "schema": "dreamco.buddy.universal_opportunity_sources.v1",
        "status": "coverage_matrix_initialized_live_feed_coverage_unverified",
        "policy": {
            "official_or_authorized_sources_only": True,
            "no_captcha_bypass": True,
            "no_terms_evasion": True,
            "human_approval_required_for_bids_purchases_registrations_and_outbound_messages": True,
            "search_snippets_are_not_training_data": True,
            "offline_catalog_enabled": True,
        },
        "federal_sources": [
            {
                "id": "gsa-auctions",
                "name": "GSA Auctions",
                "url": "https://gsaauctions.gov/",
                "kind": "auction",
                "status": "endpoint_requires_verification",
            },
            {
                "id": "us-treasury-auctions",
                "name": "U.S. Treasury Auctions",
                "url": "https://www.treasury.gov/auctions/",
                "kind": "auction",
                "status": "endpoint_requires_verification",
            },
            {
                "id": "us-marshals-sales",
                "name": "U.S. Marshals Asset Forfeiture",
                "url": "https://www.usmarshals.gov/what-we-do/asset-forfeiture",
                "kind": "auction",
                "status": "endpoint_requires_verification",
            },
        ],
        "state_coverage": [
            {
                "code": code,
                "name": name,
                "coverage_status": "discovery_required",
                "auction_categories": AUCTION_CATEGORIES,
                "event_categories": EVENT_CATEGORIES,
                "source_records": [],
            }
            for code, name in sorted(STATES.items())
        ],
        "national_event_source_categories": [
            {"id": x, "status": "adapter_required"}
            for x in [
                "organizer_official_calendars",
                "venue_and_convention_center_calendars",
                "public_ics_rss_json_feeds",
                "authorized_event_platform_apis",
                "professional_association_calendars",
                "municipal_tourism_calendars",
            ]
        ],
        "source_requirements": [
            "source_owner",
            "jurisdiction_or_coverage",
            "access_method",
            "terms_url",
            "allowed_purposes",
            "refresh_cadence",
            "retrieved_at",
            "verified_at",
            "provenance_url",
        ],
        "coverage_note": "All 50 states are represented as discovery targets. This does not claim that live feeds are connected or verified.",
    }


def validate_source_registry(registry: dict[str, Any]) -> list[str]:
    errors = []
    if registry.get("schema") != "dreamco.buddy.universal_opportunity_sources.v1":
        errors.append("unsupported_schema")
    rows = registry.get("state_coverage")
    if not isinstance(rows, list):
        return errors + ["state_coverage_must_be_list"]
    seen = set()
    for row in rows:
        code = row.get("code") if isinstance(row, dict) else None
        if code not in STATES:
            errors.append("unknown_state_code")
        elif code in seen:
            errors.append("duplicate_state_code:" + code)
        else:
            seen.add(code)
    missing = set(STATES) - seen
    if missing:
        errors.append("missing_states:" + ",".join(sorted(missing)))
    if len(rows) != 50:
        errors.append("state_count_must_equal_50")
    return errors
