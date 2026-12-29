import unittest
from datetime import UTC, datetime
from urllib.error import HTTPError

from services.opportunity_engine.free_resource_scout import (
    _SameDomainRedirectHandler,
    enrich_opportunity_with_free_resources,
    evaluate_free_resource,
    resolve_official_endpoint,
    resource_feed_sections,
    scout_free_resources,
)

NOW = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)


def resource(**overrides):
    value = {
        "resource_id": "free_api_open_meteo_2026",
        "title": "Open-Meteo Weather API",
        "category": "free_api",
        "official_url": "https://api.open-meteo.com/v1/forecast",
        "provider_id": "open-meteo",
        "official_domain": "open-meteo.com",
        "resolved_url": "https://api.open-meteo.com/v1/forecast",
        "http_status": 200,
        "value_type": "ongoing_free_tier",
        "requires_credit_card": False,
        "requires_api_key": False,
        "requires_account": False,
        "shipping_cost_usd": 0,
        "auto_renews_paid": False,
        "commercial_use_allowed": True,
        "terms_source_url": "https://open-meteo.com/en/terms",
        "terms_resolved_url": "https://open-meteo.com/en/terms",
        "terms_http_status": 200,
        "terms_checked_at": "2026-12-17T11:00:00Z",
        "terms_summary": "Reviewed provider cost and license terms.",
        "required_disclosures": ["Attribution required."],
        "eligibility": ["individual"],
        "deadline": "rolling",
        "status": "rolling",
        "last_checked_at": "2026-12-17T11:00:00Z",
        "terms_reviewed_at": "2026-12-17T10:30:00Z",
        "use_case_tags": ["weather", "logistics", "ai_agents", "no_key"],
    }
    value.update(overrides)
    return value


class Adapter:
    def __init__(self, records):
        self.records = records

    def discover(self):
        return self.records


class FreeResourceScoutTests(unittest.TestCase):
    def test_official_no_card_zero_shipping_nonrenewing_resource_is_truly_free(self):
        result = evaluate_free_resource(
            resource(), user_eligibility_tags=["individual"], now=NOW
        )
        self.assertTrue(result["visible"])
        self.assertTrue(result["is_truly_free"])
        self.assertEqual(result["status"], "rolling")
        self.assertEqual(result["verified_source_type"], "official")

    def test_free_noncommercial_api_is_hidden_from_commercial_fulfillment(self):
        result = evaluate_free_resource(
            resource(commercial_use_allowed=False),
            user_eligibility_tags=["individual"],
            now=NOW,
            commercial_use_required=True,
        )
        self.assertTrue(result["is_truly_free"])
        self.assertFalse(result["commercial_eligible"])
        self.assertFalse(result["visible"])
        self.assertIn("do not permit commercial use", " ".join(result["hide_reasons"]))

    def test_card_required_trial_is_never_100_percent_free(self):
        result = evaluate_free_resource(
            resource(
                value_type="free_trial",
                requires_credit_card=True,
                auto_renews_paid=True,
            ),
            user_eligibility_tags=["individual"],
            now=NOW,
        )
        self.assertFalse(result["is_truly_free"])
        self.assertIn("credit card required", " ".join(result["hide_reasons"]))
        self.assertEqual(
            result["cost_classification"], "free_trial_card_required_auto_renews"
        )

    def test_no_card_trial_with_paid_auto_renewal_is_not_free(self):
        result = evaluate_free_resource(
            resource(
                value_type="free_trial",
                requires_credit_card=False,
                auto_renews_paid=True,
            ),
            user_eligibility_tags=["individual"],
            now=NOW,
        )
        self.assertFalse(result["is_truly_free"])
        self.assertEqual(result["cost_classification"], "free_trial_auto_renews_paid")

    def test_shipping_fee_prevents_truly_free_sample(self):
        result = evaluate_free_resource(
            resource(value_type="verified_free_sample", shipping_cost_usd=4.99),
            user_eligibility_tags=["individual"],
            now=NOW,
        )
        self.assertFalse(result["is_truly_free"])
        self.assertFalse(result["visible"])

    def test_shortener_and_affiliate_redirect_chain_are_rejected(self):
        for url in (
            "https://bit.ly/abc",
            "https://open-meteo.com/redirect?url=https://evil.example",
        ):
            result = evaluate_free_resource(
                resource(official_url=url),
                user_eligibility_tags=["individual"],
                now=NOW,
            )
            self.assertFalse(result["visible"])
            self.assertEqual(result["status"], "unverified")

    def test_redirect_handler_blocks_off_domain_target_before_following(self):
        handler = _SameDomainRedirectHandler("open-meteo.com")
        with self.assertRaises(HTTPError):
            handler.redirect_request(
                None, None, 302, "Found", {}, "https://127.0.0.1/private"
            )

    def test_live_resolution_rejects_redirects_off_provider_domain(self):
        class Response:
            status = 200

            def geturl(self):
                return "https://affiliate.example/redirect"

            def close(self):
                pass

        result = resolve_official_endpoint(
            resource(), opener=lambda request, timeout: Response(), now=NOW
        )
        self.assertIsNone(result["http_status"])
        self.assertIn("left the reviewed provider domain", result["resolution_error"])

    def test_terms_page_must_resolve_on_the_same_official_domain(self):
        class Response:
            status = 200

            def __init__(self, url):
                self.url = url

            def geturl(self):
                return self.url

            def close(self):
                pass

        calls = []

        def opener(request, timeout):
            calls.append(request.full_url)
            destination = (
                "https://open-meteo.com/en/pricing"
                if len(calls) == 1
                else "https://evil.example/terms"
            )
            return Response(destination)

        resolved = resolve_official_endpoint(resource(), opener=opener, now=NOW)
        self.assertIsNone(resolved["terms_http_status"])
        evaluated = evaluate_free_resource(
            resolved, user_eligibility_tags=["individual"], now=NOW
        )
        self.assertFalse(evaluated["visible"])

    def test_api_endpoint_must_be_resolved_separately_from_documentation(self):
        candidate = resource()
        candidate["api_base_url"] = (
            "https://api.open-meteo.com/v1/forecast?latitude=52.52&longitude=13.41&current=temperature_2m"
        )
        result = evaluate_free_resource(
            candidate, user_eligibility_tags=["individual"], now=NOW
        )
        self.assertFalse(result["visible"])
        self.assertIn("api_resolved_url", " ".join(result["hide_reasons"]))

    def test_missing_http_resolution_evidence_is_hidden(self):
        candidate = resource()
        candidate.pop("resolved_url")
        result = evaluate_free_resource(
            candidate, user_eligibility_tags=["individual"], now=NOW
        )
        self.assertFalse(result["visible"])

    def test_wrong_official_domain_is_rejected(self):
        result = evaluate_free_resource(
            resource(official_url="https://not-open-meteo.example/api"),
            user_eligibility_tags=["individual"],
            now=NOW,
        )
        self.assertFalse(result["visible"])

    def test_stale_terms_review_is_hidden_even_when_endpoint_is_live(self):
        result = evaluate_free_resource(
            resource(terms_reviewed_at="2026-12-01T00:00:00Z"),
            user_eligibility_tags=["individual"],
            now=NOW,
        )
        self.assertFalse(result["visible"])
        self.assertFalse(result["is_truly_free"])

    def test_stale_resource_is_hidden(self):
        result = evaluate_free_resource(
            resource(last_checked_at="2026-12-01T00:00:00Z"),
            user_eligibility_tags=["individual"],
            now=NOW,
        )
        self.assertFalse(result["visible"])
        self.assertEqual(result["status"], "unverified")

    def test_expired_cohort_is_closed_and_hidden(self):
        result = evaluate_free_resource(
            resource(deadline="2026-12-16"),
            user_eligibility_tags=["individual"],
            now=NOW,
        )
        self.assertFalse(result["visible"])
        self.assertEqual(result["status"], "closed")

    def test_exact_eligibility_tags_are_required(self):
        result = evaluate_free_resource(
            resource(eligibility=["us_only", "student"]),
            user_eligibility_tags=["individual", "student"],
            now=NOW,
        )
        self.assertFalse(result["visible"])
        self.assertFalse(result["eligibility_match"])

    def test_scout_only_returns_verified_fresh_eligible_resources(self):
        records = [
            resource(),
            resource(resource_id="stale", last_checked_at="2026-11-01T00:00:00Z"),
        ]
        found = scout_free_resources(
            [Adapter(records)], user_eligibility_tags=["individual"], now=NOW
        )
        self.assertEqual(
            [x["resource_id"] for x in found], ["free_api_open_meteo_2026"]
        )

    def test_feed_sections_and_free_stack_check(self):
        evaluated = evaluate_free_resource(
            resource(), user_eligibility_tags=["individual"], now=NOW
        )
        sections = resource_feed_sections([evaluated])
        self.assertEqual(len(sections["free_software_api_credits"]), 1)
        trial = evaluate_free_resource(
            resource(
                resource_id="trial",
                category="software_trial",
                value_type="free_trial",
                requires_credit_card=True,
                auto_renews_paid=True,
            ),
            user_eligibility_tags=["individual"],
            now=NOW,
        )
        trial["visible"] = True
        sections = resource_feed_sections([trial])
        self.assertEqual(len(sections["free_trials_terms_apply"]), 1)
        self.assertEqual(len(sections["free_software_api_credits"]), 0)
        enriched = enrich_opportunity_with_free_resources(
            {"resource_use_case_tags": ["weather"]},
            [resource()],
            user_eligibility_tags=["individual"],
            now=NOW,
        )
        self.assertTrue(enriched["free_resource_check_performed"])
        self.assertTrue(enriched["paid_stack_selection_deferred"])
        self.assertEqual(len(enriched["free_resource_alternatives"]), 1)

    def test_unreviewed_provider_cannot_self_assert_official_domain(self):
        candidate = resource(
            provider_id="made-up-provider", official_domain="open-meteo.com"
        )
        result = evaluate_free_resource(
            candidate, user_eligibility_tags=["individual"], now=NOW
        )
        self.assertFalse(result["visible"])

    def test_caller_cannot_override_status_or_free_flag(self):
        result = evaluate_free_resource(
            resource(
                status="open",
                is_truly_free=True,
                last_checked_at="2026-11-01T00:00:00Z",
            ),
            user_eligibility_tags=["individual"],
            now=NOW,
        )
        self.assertEqual(result["status"], "unverified")
        self.assertFalse(result["is_truly_free"])


if __name__ == "__main__":
    unittest.main()
