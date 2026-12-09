"""Offline verification for isolated shopping and sports-odds lanes."""
from datetime import datetime, timedelta, timezone
import hashlib
import importlib
import json
import sys
import sqlite3
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "stages" / "09_watchtower"
PKG = "dreamco_watchtower_opportunity_tests"
pkg = types.ModuleType(PKG)
pkg.__path__ = [str(ROOT)]
sys.modules[PKG] = pkg
ledger_mod = importlib.import_module(f"{PKG}.opportunity_engine")
shop_mod = importlib.import_module(f"{PKG}.shopping_deal_scanner")
odds_mod = importlib.import_module(f"{PKG}.ev_odds_scanner")
feed_mod = importlib.import_module(f"{PKG}.opportunity_feed")
Ledger = ledger_mod.OpportunityLedger
Shopping = shop_mod.ShoppingDealScanner
Odds = odds_mod.EVOddsScanner

class OpportunityWatchtowerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ledger = Ledger(Path(self.tmp.name) / "opportunities.sqlite")
        self.now = datetime(2026, 12, 8, 18, 0, tzinfo=timezone.utc)

    def scanner(self):
        return Odds(self.ledger, bankroll_usd=1000, daily_loss_limit_usd=50,
                    min_ev_threshold_pct=1, max_single_stake_pct=.01,
                    max_source_age_seconds=300, cooldown_minutes=30)

    def args(self):
        stamp = (self.now - timedelta(seconds=10)).isoformat()
        return dict(
            event_id="event-1", sport_or_market="basketball", selection="home",
            sportsbook="Book A", offered_american_odds=120,
            sharp_decimal_odds=[1.91, 1.91], sharp_outcome_keys=["home", "away"], selection_index=0,
            sharp_source_id="sharp-feed", sharp_observed_at=stamp,
            sharp_market_key="event-1:moneyline", offered_market_key="event-1:moneyline", offered_outcome_key="home",
            offered_odds_source_id="book-feed", offered_odds_observed_at=stamp,
            jurisdiction_allowed=True, responsible_gaming_controls_active=True,
            current_daily_loss_usd=0, last_wager_at=(self.now - timedelta(hours=1)).isoformat(), now=self.now.isoformat(),
        )

    def test_receipts_are_lane_separated_and_hash_verifiable(self):
        self.ledger.record_receipt("shopping", {"item": "oats"}, self.now.isoformat())
        self.ledger.record_receipt("sports_ev", {"event": "fixture"}, self.now.isoformat())
        self.assertEqual(len(self.ledger.list_receipts("shopping")), 1)
        row = self.ledger.list_receipts("shopping")[0]
        raw = json.dumps(row["payload"], sort_keys=True, separators=(",", ":"), allow_nan=False)
        self.assertEqual(hashlib.sha256(raw.encode()).hexdigest(), row["sha256_hash"])
        self.assertEqual(len(self.ledger.list_receipts("sports_ev")), 1)

    def test_legacy_two_lane_database_migrates_without_losing_receipts(self):
        legacy_path = Path(self.tmp.name) / "legacy.sqlite"
        with sqlite3.connect(legacy_path) as conn:
            conn.execute("""CREATE TABLE opportunity_receipts (
                receipt_id TEXT PRIMARY KEY, lane TEXT NOT NULL CHECK(lane IN ('shopping','sports_ev')),
                created_at TEXT NOT NULL, payload_json TEXT NOT NULL, sha256_hash TEXT NOT NULL)""")
            raw = json.dumps({"schema":"dreamco.opportunity_receipt.v1","lane":"shopping","created_at":self.now.isoformat(),"payload":{"item":"saved"}},sort_keys=True,separators=(",",":"))
            digest = hashlib.sha256(raw.encode()).hexdigest()
            conn.execute("INSERT INTO opportunity_receipts VALUES (?,?,?,?,?)",("legacy", "shopping", self.now.isoformat(), raw, digest))
        migrated = Ledger(legacy_path)
        self.assertEqual(len(migrated.list_receipts("shopping")), 1)
        self.assertEqual(migrated.list_receipts("shopping")[0]["receipt_id"], "legacy")
        migrated.record_receipt("public_benefits", {"program":"test"})
        self.assertEqual(len(migrated.list_receipts("public_benefits")), 1)

    def test_unit_conversions(self):
        self.assertAlmostEqual(Shopping.normalize_unit_price(16, 1, "lb")[0], 1)
        self.assertEqual(Shopping.normalize_unit_price(10, 2, "L")[1], "fl_oz")
        self.assertEqual(Shopping.normalize_unit_price(20, 2, "TB")[1], "GB")
        self.assertEqual(Shopping.normalize_unit_price(1, 1, "fl oz")[1], "fl_oz")
        self.assertAlmostEqual(Shopping.normalize_unit_price(12, 12, "count")[0], 1)

    def test_deal_needs_three_prior_observation_days_and_records_history(self):
        for day in (1, 10, 20):
            self.ledger.record_price(
                retailer="Store A", item_key="oats", currency="USD", base_unit="oz",
                unit_price=1, observed_at=(self.now - timedelta(days=day)).isoformat(),
                source_id=f"hist-{day}",
            )
        deal = Shopping(self.ledger).evaluate(
            item_name="Oats", item_key="oats", retailer="Store A", sale_price=6,
            currency="USD", package_quantity=12, package_unit="oz",
            source_id="official-feed", source_url="https://store.example/item",
            observed_at=self.now.isoformat(),
        )
        self.assertTrue(deal.verified_deal)
        self.assertAlmostEqual(deal.discount_pct, 50)
        self.assertEqual(deal.history_distinct_days, 3)
        self.assertFalse(deal.purchase_automation_enabled)
        self.assertEqual(len(self.ledger.list_receipts("shopping")), 1)

    def test_median_reference_resists_one_day_price_spikes(self):
        for day, price in ((1, 1.0), (10, 1.0), (20, 10.0)):
            self.ledger.record_price(
                retailer="Store B", item_key="coffee", currency="USD", base_unit="oz",
                unit_price=price, observed_at=(self.now - timedelta(days=day)).isoformat(),
                source_id=f"spike-{day}",
            )
        deal = Shopping(self.ledger).evaluate(
            item_name="Coffee", item_key="coffee", retailer="Store B", sale_price=.9,
            currency="USD", package_quantity=1, package_unit="oz",
            source_id="store-feed", source_url="https://store.example/coffee",
            observed_at=self.now.isoformat(),
        )
        self.assertAlmostEqual(deal.rolling_median_unit_price, 1.0)
        self.assertFalse(deal.verified_deal)

    def test_missing_history_is_not_falsely_verified(self):
        deal = Shopping(self.ledger).evaluate(
            item_name="Item", item_key="sku", retailer="R", sale_price=5,
            currency="USD", package_quantity=5, package_unit="oz",
            source_id="feed", source_url="https://example.test/item",
            observed_at=self.now.isoformat(),
        )
        self.assertFalse(deal.verified_deal)
        self.assertEqual(deal.verification_status, "insufficient_verified_price_history")

    def test_history_window_excludes_old_observations(self):
        self.ledger.record_price(
            retailer="R", item_key="sku", currency="USD", base_unit="oz", unit_price=1,
            observed_at=(self.now - timedelta(days=400)).isoformat(), source_id="old",
        )
        deal = Shopping(self.ledger).evaluate(
            item_name="Item", item_key="sku", retailer="R", sale_price=5,
            currency="USD", package_quantity=5, package_unit="oz",
            source_id="feed", source_url="https://example.test/item",
            observed_at=self.now.isoformat(),
        )
        self.assertFalse(deal.verified_deal)

    def test_invalid_units_prices_and_http_source_rejected(self):
        with self.assertRaises(ValueError):
            Shopping.normalize_unit_price(2, 0, "oz")
        with self.assertRaises(ValueError):
            Shopping.normalize_unit_price(2, 1, "unknown")
        with self.assertRaises(ValueError):
            self.ledger.record_price(retailer="R", item_key="x", currency="USD",
                                     base_unit="oz", unit_price=float("nan"),
                                     observed_at=self.now.isoformat(), source_id="s")
        with self.assertRaises(ValueError):
            Shopping(self.ledger).evaluate(
                item_name="X", item_key="x", retailer="R", sale_price=1, currency="USD",
                package_quantity=1, package_unit="count", source_id="s", source_url="http://unsafe",
            )

    def test_cart_ranking_is_read_only(self):
        rows = Shopping.rank_cart_options([{"store": "B", "total_cost": 20}, {"store": "A", "total_cost": 10}])
        self.assertEqual(rows[0]["store"], "A")
        self.assertFalse(rows[0]["purchase_automation_enabled"])

    def test_cart_builder_applies_only_verified_coupons_and_delivery_thresholds(self):
        rows = Shopping.rank_cart_options([
            {"store": "A", "subtotal": 40, "coupon_discount": 5, "coupon_eligibility_verified": False,
             "loyalty_discount": 2, "loyalty_eligibility_verified": True, "fulfillment": "delivery",
             "delivery_fee": 5, "free_delivery_threshold": 50, "taxes_included": True, "inventory_verified": True},
            {"store": "B", "subtotal": 40, "coupon_discount": 5, "coupon_eligibility_verified": True,
             "fulfillment": "delivery", "delivery_fee": 5, "free_delivery_threshold": 30,
             "taxes_included": True, "inventory_verified": True},
        ])
        self.assertEqual(rows[0]["store"], "B")
        self.assertEqual(rows[0]["estimated_total_cost"], 35.0)
        self.assertEqual(rows[1]["estimated_total_cost"], 43.0)
        self.assertIn("coupon eligibility unverified; discount excluded", rows[1]["unverified_assumptions"])
        self.assertFalse(rows[0]["purchase_automation_enabled"])

    def test_odds_conversion_and_devig(self):
        self.assertEqual(self.scanner().american_to_decimal(100), 2)
        self.assertEqual(self.scanner().american_to_decimal(-200), 1.5)
        probs = self.scanner().remove_vig([1.91, 1.91])
        self.assertAlmostEqual(sum(probs), 1)
        self.assertAlmostEqual(probs[0], .5)

    def test_positive_ev_is_review_only_and_never_executable(self):
        result = self.scanner().evaluate(**self.args())
        self.assertIsNotNone(result)
        self.assertGreater(result.expected_value_pct, 0)
        self.assertTrue(result.requires_human_review)
        self.assertFalse(result.wagering_enabled)
        self.assertLessEqual(result.analytical_stake_ceiling_usd, 10)
        self.assertEqual(result.devig_method, "proportional")
        self.assertEqual(len(self.ledger.list_receipts("sports_ev")), 1)

    def test_selected_outcome_must_match_sharp_market_index(self):
        args = self.args()
        args["sharp_outcome_keys"] = ["away", "home"]
        with self.assertRaises(PermissionError):
            self.scanner().evaluate(**args)

    def test_analytical_stake_ceiling_respects_remaining_daily_loss(self):
        args = self.args()
        args["current_daily_loss_usd"] = 49.5
        result = self.scanner().evaluate(**args)
        self.assertEqual(result.analytical_stake_ceiling_usd, 0.5)
        self.assertEqual(result.daily_loss_headroom_usd, 0.5)

    def test_negative_edge_is_omitted(self):
        args = self.args()
        args["offered_american_odds"] = -120
        self.assertIsNone(self.scanner().evaluate(**args))

    def test_daily_loss_unknown_or_breached_blocks(self):
        for loss in (None, 50):
            args = self.args()
            args["current_daily_loss_usd"] = loss
            with self.assertRaises(PermissionError):
                self.scanner().evaluate(**args)

    def test_jurisdiction_and_responsible_gaming_fail_closed(self):
        for key, value in (("jurisdiction_allowed", None), ("jurisdiction_allowed", False),
                           ("responsible_gaming_controls_active", False)):
            args = self.args()
            args[key] = value
            with self.assertRaises(PermissionError):
                self.scanner().evaluate(**args)

    def test_sharp_and_offered_odds_both_must_be_fresh(self):
        for field in ("sharp_observed_at", "offered_odds_observed_at"):
            args = self.args()
            args[field] = (self.now - timedelta(minutes=10)).isoformat()
            with self.assertRaises(PermissionError):
                self.scanner().evaluate(**args)

    def test_offered_outcome_must_match_selected_outcome(self):
        args = self.args()
        args["offered_outcome_key"] = "away"
        with self.assertRaises(PermissionError):
            self.scanner().evaluate(**args)

    def test_market_keys_must_match(self):
        args = self.args()
        args["offered_market_key"] = "event-1:spread"
        with self.assertRaises(PermissionError):
            self.scanner().evaluate(**args)

    def test_commission_is_included_in_net_ev(self):
        baseline = self.scanner().evaluate(**self.args())
        args = self.args()
        args["commission_pct"] = 10.0
        charged = self.scanner().evaluate(**args)
        self.assertLess(charged.expected_value_pct, baseline.expected_value_pct)

    def test_future_and_naive_odds_timestamps_block(self):
        for stamp in ((self.now + timedelta(minutes=1)).isoformat(), "2026-12-08T17:59:00"):
            args = self.args()
            args["sharp_observed_at"] = stamp
            with self.assertRaises((PermissionError, ValueError)):
                self.scanner().evaluate(**args)

    def test_missing_last_wager_telemetry_fails_closed(self):
        args = self.args()
        args.pop("last_wager_at")
        with self.assertRaises(PermissionError):
            self.scanner().evaluate(**args)

    def test_cooldown_blocks(self):
        args = self.args()
        args["last_wager_at"] = (self.now - timedelta(minutes=5)).isoformat()
        with self.assertRaises(PermissionError):
            self.scanner().evaluate(**args)

    def test_invalid_odds_and_outcome_index_rejected(self):
        for odds in (0, True, 1.5):
            args = self.args()
            args["offered_american_odds"] = odds
            with self.assertRaises(ValueError):
                self.scanner().evaluate(**args)
        args = self.args()
        args["selection_index"] = 2
        with self.assertRaises(ValueError):
            self.scanner().evaluate(**args)

    def test_arbitrage_calculation_is_theoretical_and_non_executable(self):
        stamp = (self.now - timedelta(seconds=5)).isoformat()
        result = self.scanner().evaluate_arbitrage(
            market_key="event-1:moneyline",
            outcome_market_keys=["event-1:moneyline", "event-1:moneyline"],
            outcome_keys=["home", "away"],
            sportsbooks=["Book A", "Book B"],
            decimal_odds=[2.1, 2.1],
            source_ids=["feed-a", "feed-b"],
            observed_at=[stamp, stamp],
            jurisdiction_allowed=True,
            responsible_gaming_controls_active=True,
            current_daily_loss_usd=0,
            last_wager_at=(self.now - timedelta(hours=1)).isoformat(),
            now=self.now.isoformat(),
        )
        self.assertIsNotNone(result)
        self.assertGreater(result.theoretical_edge_pct, 0)
        self.assertAlmostEqual(sum(result.stake_allocation_fractions), 1)
        self.assertTrue(result.requires_human_review)
        self.assertFalse(result.wagering_enabled)

    def test_arbitrage_missing_edge_mismatched_market_and_stale_prices(self):
        scanner = self.scanner()
        stamp = (self.now - timedelta(seconds=5)).isoformat()
        args = dict(
            market_key="event-1:moneyline",
            outcome_market_keys=["event-1:moneyline", "event-1:moneyline"],
            outcome_keys=["home", "away"],
            sportsbooks=["Book A", "Book B"],
            decimal_odds=[1.8, 1.8],
            source_ids=["feed-a", "feed-b"],
            observed_at=[stamp, stamp],
            jurisdiction_allowed=True,
            responsible_gaming_controls_active=True,
            current_daily_loss_usd=0,
            last_wager_at=(self.now - timedelta(hours=1)).isoformat(),
            now=self.now.isoformat(),
        )
        self.assertIsNone(scanner.evaluate_arbitrage(**args))
        args["outcome_market_keys"] = ["event-1:moneyline", "event-1:spread"]
        with self.assertRaises(PermissionError):
            scanner.evaluate_arbitrage(**args)
        args["outcome_market_keys"] = ["event-1:moneyline", "event-1:moneyline"]
        args["decimal_odds"] = [2.1, 2.1]
        args["observed_at"] = [(self.now - timedelta(minutes=10)).isoformat(), stamp]
        with self.assertRaises(PermissionError):
            scanner.evaluate_arbitrage(**args)

    def test_rng_games_rejected(self):
        for game in ("slots", "online slots", "European roulette", "crash game", "lottery", "RNG"):
            with self.assertRaises(PermissionError):
                Odds.reject_rng_game(game)

    def test_repeat_receipt_is_idempotent(self):
        self.scanner().evaluate(**self.args())
        self.scanner().evaluate(**self.args())
        self.assertEqual(len(self.ledger.list_receipts("sports_ev")), 1)

    def test_command_center_feed_is_read_only_and_lane_separated(self):
        self.ledger.record_receipt("shopping", {"item_name": "oats"})
        self.ledger.record_receipt("sports_ev", {"event_id": "fixture", "wagering_enabled": False})
        self.ledger.record_receipt("hustles", {"title": "Tutor", "risk_level": "unverified"})
        self.ledger.record_receipt("free_resources", {"title": "Free class", "genuinely_free_based_on_inputs": True})
        self.ledger.record_receipt("public_benefits", {"title": "Benefit finder"})
        self.ledger.record_receipt("community_support", {"title": "211 referral"})
        self.ledger.record_receipt("workforce", {"title": "Training support"})
        self.ledger.record_receipt("government_contracts", {"title": "Contract notice"})
        self.ledger.record_receipt("grants_and_funding", {"title": "Funding notice"})
        self.ledger.record_receipt("credit", {"title": "Credit education"})
        self.ledger.record_receipt("inventor_support", {"title": "Inventor program"})
        payload = feed_mod.build_feed(self.ledger)
        self.assertEqual(payload["schema"], "dreamco.opportunity_feed.v1")
        self.assertFalse(payload["purchases_enabled"])
        self.assertFalse(payload["wagering_enabled"])
        self.assertEqual(len(payload["shopping"]), 1)
        self.assertEqual(len(payload["sports_ev"]), 1)
        self.assertEqual(len(payload["hustles"]), 1)
        self.assertEqual(len(payload["free_resources"]), 1)
        for lane in ("public_benefits", "community_support", "workforce", "government_contracts", "grants_and_funding", "credit", "inventor_support"):
            self.assertEqual(len(payload[lane]), 1)
        self.assertEqual(len(payload["civic_guides"]), 10)
        self.assertFalse(payload["job_applications_enabled"])
        self.assertFalse(payload["payments_enabled"])
        self.assertFalse(payload["freebie_redemption_enabled"])
        target = Path(self.tmp.name) / "command-center" / "opportunities.json"
        feed_mod.write_feed(target, payload)
        self.assertFalse(json.loads(target.read_text())["wagering_enabled"])

class ProviderSelectionContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import importlib.util
        path = Path(__file__).resolve().parents[1] / "stages" / "09_watchtower" / "provider_catalog.py"
        spec = importlib.util.spec_from_file_location("dreamco_provider_catalog", path)
        cls.module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = cls.module
        spec.loader.exec_module(cls.module)

    def catalog(self):
        return {"schema": "dreamco.opportunity_provider_catalog.v1", "providers": [
            {"provider_id": "retailer-a", "lane": "shopping", "adapter_type": "official_api", "enabled": True},
            {"provider_id": "rss-b", "lane": "shopping", "adapter_type": "public_rss", "enabled": True},
            {"provider_id": "odds-c", "lane": "sports_ev", "adapter_type": "custom_adapter", "enabled": True},
            {"provider_id": "gig-d", "lane": "hustles", "adapter_type": "public_json_feed", "enabled": True},
            {"provider_id": "free-e", "lane": "free_resources", "adapter_type": "public_rss", "enabled": True},
            {"provider_id": "benefits-f", "lane": "public_benefits", "adapter_type": "official_api", "enabled": True},
            {"provider_id": "community-g", "lane": "community_support", "adapter_type": "public_json_feed", "enabled": True},
            {"provider_id": "workforce-h", "lane": "workforce", "adapter_type": "official_api", "enabled": True},
            {"provider_id": "contracts-i", "lane": "government_contracts", "adapter_type": "official_api", "enabled": True},
            {"provider_id": "funding-j", "lane": "grants_and_funding", "adapter_type": "public_json_feed", "enabled": True},
            {"provider_id": "credit-k", "lane": "credit", "adapter_type": "user_import", "enabled": True},
            {"provider_id": "inventor-l", "lane": "inventor_support", "adapter_type": "official_api", "enabled": True},
            {"provider_id": "not-selected", "lane": "shopping", "adapter_type": "user_import", "enabled": False},
        ]}

    def test_users_can_select_multiple_providers_per_lane(self):
        shopping = self.module.selected_providers(self.catalog(), "shopping")
        sports = self.module.selected_providers(self.catalog(), "sports_ev")
        hustles = self.module.selected_providers(self.catalog(), "hustles")
        freebies = self.module.selected_providers(self.catalog(), "free_resources")
        civic = [self.module.selected_providers(self.catalog(), lane) for lane in ("public_benefits", "community_support", "workforce", "government_contracts", "grants_and_funding", "credit", "inventor_support")]
        self.assertEqual([p.provider_id for p in shopping], ["retailer-a", "rss-b"])
        self.assertEqual([p.provider_id for p in sports], ["odds-c"])
        self.assertEqual([p.provider_id for p in hustles], ["gig-d"])
        self.assertEqual([p.provider_id for p in freebies], ["free-e"])
        self.assertEqual([[p.lane for p in lane] for lane in civic], [[lane] for lane in ("public_benefits", "community_support", "workforce", "government_contracts", "grants_and_funding", "credit", "inventor_support")])
        self.assertTrue(all(p.status == "discovered" for p in shopping + sports))

    def test_duplicate_provider_ids_are_rejected(self):
        catalog = self.catalog()
        catalog["providers"].append(dict(catalog["providers"][0]))
        with self.assertRaises(ValueError):
            self.module.validate_provider_catalog(catalog)

    def test_credentials_must_be_secret_references_not_raw_values(self):
        catalog = self.catalog()
        catalog["providers"][0]["credential_ref"] = "plain-api-key"
        with self.assertRaises(ValueError):
            self.module.validate_provider_catalog(catalog)
        catalog["providers"][0]["credential_ref"] = "secret://dreamco/retailer-a"
        self.assertEqual(len(self.module.validate_provider_catalog(catalog)), 13)

    def test_selection_does_not_assert_connected_or_verified(self):
        catalog = self.catalog()
        catalog["providers"][0]["status"] = "production-verified"
        with self.assertRaises(ValueError):
            self.module.validate_provider_catalog(catalog)

    def test_adapter_readiness_reports_missing_contract_without_enabling_network(self):
        choice = self.module.selected_providers(self.catalog(), "shopping")[0]
        result = self.module.provider_readiness(choice, {"fetch", "normalize"})
        self.assertFalse(result["adapter_contract_complete"])
        self.assertEqual(result["missing_adapter_capabilities"], ["health_check", "provenance"])
        self.assertFalse(result["network_enabled"])
        self.assertFalse(result["authorization_verified"])

if __name__ == "__main__":
    unittest.main()
