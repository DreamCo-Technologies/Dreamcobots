import unittest
from datetime import UTC, datetime

from services.opportunity_engine.travel import (
    booking_authorization_gate,
    build_travel_package,
    calculate_package_economics,
    compare_travel_quotes,
    normalize_travel_quote,
)

NOW = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)


def quote(quote_id, base, **overrides):
    value = {
        "quote_id": quote_id,
        "comparison_key": "route-abc-2027-03-10-family4",
        "trip_constraints": {
            "origin": "JFK",
            "destination": "MCO",
            "departure_date": "2027-03-10",
            "service_scope": "flight",
            "cabin_class": "economy",
            "traveler_count": 4,
        },
        "supplier": "Example Travel",
        "supplier_url": "https://travel.example/quote",
        "retrieved_at": "2026-12-17T11:00:00Z",
        "currency": "USD",
        "costs": {
            "base_fare": base,
            "taxes": 50,
            "baggage": 0,
            "seat_selection": 0,
            "resort_destination_fees": 0,
            "local_transit": 0,
            "fx_spread": 0,
            "booking_fees": 0,
            "mandatory_addons": 0,
            "airport_transfers": 0,
            "parking": 0,
            "foreign_transaction_fees": 0,
            "travel_insurance": 0,
            "visa_entry_costs": 0,
        },
    }
    value.update(overrides)
    return value


def package(**overrides):
    value = {
        "package_id": "itinerary-family-orlando",
        "target_persona": "Family of four",
        "season_window": "Spring shoulder season",
        "base_cost_estimate_usd": 1000,
        "markup_or_fee_model": {
            "type": "fixed_fee",
            "amount_usd": 150,
            "payment_fee_pct": 3,
            "payment_fee_fixed_usd": 0.30,
            "platform_fee_pct": 0,
            "platform_fee_fixed_usd": 0,
            "refund_reserve_pct": 0,
            "fulfillment_cost_usd": 0,
        },
        "base_cost_estimate_includes": ["guide production", "research", "map creation"],
        "supplier_links": ["https://supplier.example/booking"],
        "cancellation_policy": "Supplier cancellation terms apply; confirm before purchase.",
        "disclosures": ["Affiliate relationships disclosed where applicable."],
        "booking_type": "digital_itinerary",
    }
    value.update(overrides)
    return value


class TravelSavingsTests(unittest.TestCase):
    def test_quote_requires_complete_fee_breakdown_and_recent_timestamp(self):
        result = normalize_travel_quote(quote("q1", 500), now=NOW)
        self.assertTrue(result["comparable"])
        incomplete = quote("q2", 450)
        del incomplete["costs"]["baggage"]
        result = normalize_travel_quote(incomplete, now=NOW)
        self.assertFalse(result["comparable"])
        self.assertIsNone(result["all_in_total_usd"])

    def test_stale_quote_is_not_comparable(self):
        result = normalize_travel_quote(
            quote("q1", 500, retrieved_at="2026-12-16T00:00:00Z"), now=NOW
        )
        self.assertFalse(result["comparable"])
        self.assertIsNotNone(result["price_warning"])

    def test_fx_requires_recent_source(self):
        bad = quote("q1", 500, currency="EUR", fx_to_usd=1.1)
        self.assertFalse(normalize_travel_quote(bad, now=NOW)["comparable"])
        good = quote(
            "q2",
            500,
            currency="EUR",
            fx_to_usd=1.1,
            fx_rate_checked_at="2026-12-17T10:00:00Z",
            fx_rate_source_url="https://rates.example/latest",
        )
        self.assertTrue(normalize_travel_quote(good, now=NOW)["comparable"])

    def test_comparison_needs_two_comparable_quotes_and_shows_savings_basis(self):
        result = compare_travel_quotes([quote("q1", 500), quote("q2", 600)], now=NOW)
        self.assertEqual(result["status"], "compared")
        self.assertEqual(result["best_quote_id"], "q1")
        self.assertEqual(result["savings_usd"], 100)
        self.assertIn("not guaranteed", result["savings_basis"])
        insufficient = compare_travel_quotes([quote("q1", 500)], now=NOW)
        self.assertEqual(insufficient["status"], "insufficient_comparable_quotes")

    def test_different_trip_constraints_are_never_compared_as_savings(self):
        second = quote(
            "q2",
            600,
            comparison_key="different-route-or-date",
            trip_constraints={
                "origin": "ORD",
                "destination": "MCO",
                "departure_date": "2027-03-10",
                "service_scope": "flight",
                "cabin_class": "economy",
                "traveler_count": 4,
            },
        )
        result = compare_travel_quotes([quote("q1", 500), second], now=NOW)
        self.assertEqual(result["status"], "incomparable_trip_constraints")
        self.assertIsNone(result["savings_usd"])

    def test_package_margin_is_estimated_and_fee_adjusted(self):
        result = calculate_package_economics(package())
        self.assertEqual(result["suggested_retail_usd"], 1150)
        self.assertEqual(result["estimated_net_margin_usd"], 115.2)
        self.assertTrue(result["margin_is_estimate"])
        self.assertFalse(result["bookable"])

    def test_bad_economics_fail_closed(self):
        result = calculate_package_economics(package(base_cost_estimate_usd=-1))
        self.assertIsNone(result["suggested_retail_usd"])
        self.assertTrue(result["economics_errors"])

    def test_hosted_booking_requires_explicit_user_and_legal_supplier_gates(self):
        result = booking_authorization_gate(
            booking_type="hosted_booking",
            user_approved=True,
            payment_authorized=True,
            supplier_terms_verified=True,
        )
        self.assertFalse(result["authorized"])
        self.assertTrue(any("licensing" in x for x in result["requirements_not_met"]))
        allowed = booking_authorization_gate(
            booking_type="hosted_booking",
            user_approved=True,
            payment_authorized=True,
            supplier_terms_verified=True,
            licensing_verified=True,
            host_agreement_verified=True,
            seller_of_travel_verified=True,
        )
        self.assertTrue(allowed["authorized"])
        self.assertFalse(allowed["payment_or_booking_executed"])

    def test_digital_itinerary_requires_user_approval(self):
        self.assertFalse(
            booking_authorization_gate(
                booking_type="digital_itinerary", user_approved=False
            )["authorized"]
        )
        self.assertTrue(
            booking_authorization_gate(
                booking_type="digital_itinerary", user_approved=True
            )["authorized"]
        )

    def test_package_proposal_never_claims_bookable(self):
        result = build_travel_package(package(), approval={"user_approved": True})
        self.assertTrue(result["proposal_ready"])
        self.assertFalse(result["bookable"])
        self.assertFalse(result["external_booking_authorized"])


if __name__ == "__main__":
    unittest.main()
