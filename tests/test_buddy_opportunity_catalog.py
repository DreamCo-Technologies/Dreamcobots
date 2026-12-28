import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

from buddy.opportunities.catalog import (
    Opportunity,
    OpportunityCatalog,
    normalize_opportunity,
    score_opportunity,
)
from buddy.opportunities.sources import (
    STATES,
    default_registry,
    validate_source_registry,
)


class OpportunityCatalogTests(unittest.TestCase):
    def sample(self, **extra):
        row = {
            "kind": "auction",
            "title": "Municipal pickup truck",
            "source_name": "City surplus",
            "source_url": "https://example.gov/auction/1",
            "state_code": "WI",
            "location": "Green Bay, WI",
            "price_cents": 250000,
            "retrieved_at": "2026-12-21T12:00:00Z",
        }
        row.update(extra)
        return row

    def test_all_states_are_coverage_targets_not_false_live_claims(self):
        registry = default_registry()
        self.assertEqual(len(STATES), 50)
        self.assertEqual(validate_source_registry(registry), [])
        self.assertTrue(
            all(
                x["coverage_status"] == "discovery_required"
                for x in registry["state_coverage"]
            )
        )

    def test_rejects_non_https_and_invalid_price(self):
        with self.assertRaises(ValueError):
            normalize_opportunity(self.sample(source_url="http://example.gov/x"))
        for source_url in (
            "https://@example.gov/x",
            "https://:443/x",
            "https://example.gov:bad/x",
            "https://[broken",
        ):
            with self.subTest(source_url=source_url), self.assertRaises(ValueError):
                normalize_opportunity(self.sample(source_url=source_url))
        with self.assertRaises(ValueError):
            normalize_opportunity(self.sample(price_cents=-1))

    def test_identity_and_dedupe_are_stable(self):
        self.assertEqual(
            normalize_opportunity(self.sample()).dedupe_key,
            normalize_opportunity(self.sample()).dedupe_key,
        )

    def test_local_store_upserts_and_filters(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = OpportunityCatalog(Path(tmp) / "opportunities.sqlite3")
            first = db.upsert(self.sample())
            updated = db.upsert(self.sample(title="Pickup truck relisted"))
            self.assertTrue(updated["deduplicated"])
            self.assertEqual(db.count(), 1)
            results = db.search(query="pickup", state_code="WI", kinds=["auction"])
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["opportunity_id"], first["opportunity_id"])

    def test_opportunity_instances_with_empty_dedupe_keys_are_normalized(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = OpportunityCatalog(Path(tmp) / "opportunities.sqlite3")
            first = normalize_opportunity(self.sample(opportunity_id="record-one"))
            second = normalize_opportunity(
                self.sample(
                    opportunity_id="record-two",
                    source_url="https://example.gov/auction/2",
                    title="Municipal tractor",
                )
            )
            first = Opportunity(**{**first.to_dict(), "dedupe_key": ""})
            second = Opportunity(**{**second.to_dict(), "dedupe_key": ""})
            db.upsert(first)
            db.upsert(second)
            self.assertEqual(db.count(), 2)

    def test_ranking_never_claims_deal_verified(self):
        item = normalize_opportunity(self.sample())
        result = score_opportunity(item, now=datetime(2026, 12, 21, tzinfo=UTC))
        self.assertFalse(result["is_deal_verified"])
        self.assertIn("publisher verification still required", result["reasons"])


if __name__ == "__main__":
    unittest.main()
