import unittest
from datetime import UTC, datetime

from services.opportunity_engine.scorer import (
    evaluate_opportunity,
    score_opportunity,
    validate_opportunity,
)
from services.opportunity_engine.scout import scout_opportunities


class FakeAdapter:
    source_id = "test-feed"

    def discover(self):
        return [
            {
                "external_id": "one",
                "title": "Month-end document chasing for solo bookkeepers",
                "url": "https://example.com/pain",
            },
            {"title": "bad unsafe", "url": "javascript:alert(1)"},
        ]


def card():
    return {
        "idea_id": "opp_bookkeeper_close",
        "title": "Month-end document chasing for solo bookkeepers",
        "category": "b2b_workflow",
        "source_evidence_url": "https://example.com/opportunity",
        "detected_at": "2026-12-01T00:00:00Z",
        "target_buyer": {
            "role": "solo bookkeeper",
            "company_size": "1-5",
            "niche": "monthly close",
        },
        "workflow": {
            "recurring_task": "chase missing client receipts",
            "deadline": "monthly close by the 5th",
        },
        "deliverable_outcome": "A tracked reminder queue and missing-document report",
        "suggested_pricing": {
            "setup_usd": 500,
            "monthly_retainer_usd": 150,
            "est_monthly_cost_usd": 25,
        },
        "lead_source": "Public bookkeeping firm directories",
        "proof_hook": "Sample a consented dummy client workflow",
        "buddy_adapters": ["dify", "activepieces", "twenty"],
        "adapter_coverage_pct": 85,
        "validation_evidence": {
            "tier": "revenue_verified",
            "pain_sources": ["https://example.com/review"],
            "existing_price_anchor_usd": 450,
            "existing_price_anchor_url": "https://example.com/pricing",
            "workaround_today": "Manual spreadsheet and email follow-ups",
            "smoke_test_metrics": {
                "impressions": 20,
                "clicks": 3,
                "reply_count": 1,
                "deposit_count": 0,
                "evidence_url": "https://example.com/smoke-test",
            },
            "commitment_rule": {
                "target_paid_customers": 3,
                "deadline_days": 14,
                "deadline_at": "2026-12-15T00:00:00Z",
                "auto_archive_if_missed": True,
            },
            "buyer_commitments": [],
            "settled_payment_receipts": [],
        },
        "status": "revenue_verified",
        "autonomy_level": "unsupervised",
    }


class OpportunityEngineTests(unittest.TestCase):
    def test_scout_normalizes_only_safe_source_backed_signals(self):
        items = scout_opportunities(
            [FakeAdapter()], detected_at=datetime(2026, 12, 1, tzinfo=UTC)
        )
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["status"], "signal")
        self.assertEqual(items[0]["autonomy_level"], "supervised")

    def test_empty_receipts_cannot_promote_to_revenue_verified(self):
        result = evaluate_opportunity(card(), now=datetime(2026, 12, 10, tzinfo=UTC))
        self.assertEqual(result["status"], "demand_evidenced")
        self.assertEqual(
            result["validation_evidence"]["verified_paid_customer_count"], 0
        )
        self.assertEqual(result["autonomy_level"], "supervised")

    def test_missing_price_anchor_or_commitment_rule_stays_signal(self):
        for key in ("existing_price_anchor_usd", "commitment_rule"):
            candidate = card()
            candidate["validation_evidence"][key] = None
            result = evaluate_opportunity(
                candidate, now=datetime(2026, 12, 10, tzinfo=UTC)
            )
            self.assertEqual(result["status"], "signal")

    def test_expired_commitment_window_archives_without_target_paid_customers(self):
        result = evaluate_opportunity(card(), now=datetime(2026, 12, 16, tzinfo=UTC))
        self.assertEqual(result["status"], "archived_no_wtp")
        self.assertTrue(
            any("deadline expired" in reason for reason in result["gate_reasons"])
        )

    def test_revenue_requires_verified_settled_receipts_and_customer_threshold(self):
        candidate = card()
        candidate["validation_evidence"]["settled_payment_receipts"] = [
            {
                "provider_event_id": f"evt_{i}",
                "customer_id": f"customer_{i}",
                "amount_usd": 100,
                "settled_at": "2026-12-10T00:00:00Z",
                "status": "settled",
                "verified": True,
            }
            for i in range(3)
        ]
        result = evaluate_opportunity(candidate, now=datetime(2026, 12, 11, tzinfo=UTC))
        self.assertEqual(result["status"], "revenue_verified")
        self.assertEqual(
            result["validation_evidence"]["verified_paid_customer_count"], 3
        )

    def test_unverified_receipt_does_not_count(self):
        candidate = card()
        candidate["validation_evidence"]["settled_payment_receipts"] = [
            {
                "provider_event_id": "evt_fake",
                "customer_id": "customer_1",
                "amount_usd": 100,
                "settled_at": "2026-12-10T00:00:00Z",
                "status": "settled",
                "verified": False,
            }
        ]
        result = evaluate_opportunity(candidate, now=datetime(2026, 12, 11, tzinfo=UTC))
        self.assertNotEqual(result["status"], "revenue_verified")

    def test_no_smoke_test_proof_or_under_80_percent_adapter_fit_stays_signal(self):
        candidate = card()
        candidate["validation_evidence"]["smoke_test_metrics"]["evidence_url"] = None
        self.assertEqual(
            evaluate_opportunity(candidate, now=datetime(2026, 12, 10, tzinfo=UTC))[
                "status"
            ],
            "signal",
        )
        candidate = card()
        candidate["adapter_coverage_pct"] = 79
        self.assertEqual(
            evaluate_opportunity(candidate, now=datetime(2026, 12, 10, tzinfo=UTC))[
                "status"
            ],
            "signal",
        )

    def test_buyer_commitment_requires_verified_artifact_after_demand_gate(self):
        candidate = card()
        candidate["validation_evidence"]["buyer_commitments"] = [
            {
                "commitment_type": "signed_loi",
                "verified": True,
                "evidence_url": "https://example.com/loi",
            }
        ]
        self.assertEqual(
            evaluate_opportunity(candidate, now=datetime(2026, 12, 10, tzinfo=UTC))[
                "status"
            ],
            "buyer_committed",
        )

    def test_price_anchor_requires_its_own_source_url(self):
        candidate = card()
        candidate["validation_evidence"]["existing_price_anchor_url"] = None
        self.assertEqual(
            evaluate_opportunity(candidate, now=datetime(2026, 12, 10, tzinfo=UTC))[
                "status"
            ],
            "signal",
        )

    def test_evidence_score_is_bounded_and_not_revenue(self):
        self.assertGreaterEqual(score_opportunity(card()), 0)
        self.assertLessEqual(score_opportunity(card()), 100)

    def test_opportunity_evaluation_attaches_only_verified_free_stack_alternatives(
        self,
    ):
        free_resource = {
            "resource_id": "open_meteo",
            "title": "Open-Meteo API",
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
            "commercial_use_allowed": True,
            "terms_source_url": "https://open-meteo.com/en/terms",
            "terms_resolved_url": "https://open-meteo.com/en/terms",
            "terms_http_status": 200,
            "terms_checked_at": "2026-12-10T00:00:00Z",
            "terms_summary": "Commercially permitted.",
            "required_disclosures": ["Attribution required."],
            "shipping_cost_usd": 0,
            "auto_renews_paid": False,
            "eligibility": ["individual"],
            "deadline": "rolling",
            "status": "rolling",
            "last_checked_at": "2026-12-10T00:00:00Z",
            "terms_reviewed_at": "2026-12-10T00:00:00Z",
            "use_case_tags": ["weather", "logistics"],
        }
        candidate = card()
        candidate["resource_use_case_tags"] = ["weather"]
        result = evaluate_opportunity(
            candidate,
            now=datetime(2026, 12, 10, tzinfo=UTC),
            free_resources=[free_resource],
            user_eligibility_tags=["individual"],
        )
        self.assertTrue(result["free_resource_check_performed"])
        self.assertEqual(
            [x["resource_id"] for x in result["free_resource_alternatives"]],
            ["open_meteo"],
        )

    def test_structure_validation_rejects_vague_or_incomplete_cards(self):
        candidate = card()
        candidate["target_buyer"] = {"role": "small businesses"}
        errors = validate_opportunity(candidate)
        self.assertTrue(any("target_buyer" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
