import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from buddy.hustle_buddy import (
    HustleBuddy,
    RevenueTracker,
    celebrate,
    check_draft,
    checkin,
    community_nudge,
    daily_queue,
    intake,
    load_catalog,
    match,
    price_floor,
    start_business,
)
from buddy.hustle_buddy.autonomy import ACTION_TYPES, AutonomyLadder

OUTSIDE = (
    "spend_money",
    "paid_tool",
    "sign_up",
    "send_message",
    "contact_customer",
    "post_publicly",
    "accept_terms",
    "move_money",
    "apply_for_credit",
    "submit_bid",
)


def future():
    return (datetime.now(UTC) + timedelta(minutes=10)).isoformat()


def person(**overrides):
    answers = {
        "name": "Ana",
        "skills": "writing, design",
        "hours_per_week": 10,
        "starting_budget_usd": 50,
        "risk_comfort": "low",
        "wont_do": "driving",
        "monthly_goal_usd": 500,
    }
    answers.update(overrides)
    return intake(answers)


class IntakeTests(unittest.TestCase):
    def test_normalizes_words(self):
        p = person(skills=["Writing", " Social Media "])
        self.assertEqual(p.skills, ("writing", "social_media"))

    def test_refuses_sensitive_fields(self):
        with self.assertRaises(ValueError):
            intake({"skills": "x", "ssn": "123"})
        with self.assertRaises(ValueError):
            intake({"bank_account": "1"})

    def test_rejects_bad_numbers_and_clashes(self):
        for bad in (
            {"hours_per_week": -1},
            {"starting_budget_usd": float("nan")},
            {"hours_per_week": 200},
            {"risk_comfort": "yolo"},
            {"will_do": "selling", "wont_do": "selling"},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                intake(bad)

    def test_feeds_existing_engine(self):
        engine_profile = person().to_engine_profile()
        self.assertEqual(engine_profile.budget, 50)
        self.assertEqual(engine_profile.risk_tolerance, 0.15)


class MatcherTests(unittest.TestCase):
    def test_catalog_covers_every_category(self):
        data = load_catalog()
        seen = {p["category"] for p in data["paths"]}
        self.assertEqual(seen, set(data["categories"]))

    def test_wont_do_is_respected(self):
        result = match(person(), limit=50)
        ids = [m["id"] for m in result["matches"]]
        self.assertNotIn("gig-delivery", ids)
        self.assertIn("gig-delivery", [s["id"] for s in result["skipped"]])

    def test_remote_only_filters_in_person_work(self):
        result = match(person(remote_only=True), limit=50)
        catalog = {p["id"]: p for p in load_catalog()["paths"]}
        self.assertTrue(all(catalog[m["id"]]["remote_ok"] for m in result["matches"]))

    def test_vehicle_and_required_skills(self):
        ids = [m["id"] for m in match(person(wont_do=""), limit=50)["matches"]]
        self.assertNotIn("gig-delivery", ids)  # no vehicle
        self.assertNotIn("freelance-code", ids)  # no coding skill
        with_car = [
            m["id"]
            for m in match(person(wont_do="", has_vehicle=True), limit=50)["matches"]
        ]
        self.assertIn("gig-delivery", with_car)

    def test_skill_fit_ranks_writer_high(self):
        top = [m["id"] for m in match(person(), limit=4)["matches"]]
        self.assertIn("freelance-writing", top)

    def test_estimates_are_labelled_and_ranged(self):
        result = match(person())
        self.assertIn("estimate", result["estimate_notice"].lower())
        for m in result["matches"]:
            low, high = m["estimated_hourly_usd"]
            self.assertLessEqual(low, high)
            self.assertEqual(
                m["estimated_weekly_usd"], [round(low * 10), round(high * 10)]
            )
            self.assertTrue(m["first_week"])

    def test_over_budget_flagged(self):
        result = match(
            person(starting_budget_usd=0, skills="cooking"),
            limit=50,
            include_blocked=True,
        )
        food = next(m for m in result["matches"] if m["id"] == "biz-food-vending")
        self.assertTrue(food["over_budget"])


class PlaybookTests(unittest.TestCase):
    def test_price_floor(self):
        self.assertEqual(price_floor(10, 2, 25), 60.0)
        self.assertEqual(price_floor(10, 2, 25, fee_rate=0.2), 75.0)
        with self.assertRaises(ValueError):
            price_floor(1, 1, 1, fee_rate=1)

    def test_plan_has_every_part(self):
        plan = start_business(
            person(), "freelance-writing", cost_per_sale_usd=0, hours_per_sale=2
        )
        d = plan.to_dict()
        for key in ("idea_check", "plan", "pricing", "first_customers", "tasks"):
            self.assertTrue(d[key], key)
        self.assertIn("estimate", d["plan"]["earning_estimate"])
        outside = [
            t
            for t in plan.tasks
            if t.action_type in {"store_publish", "external_message_send"}
        ]
        self.assertTrue(
            outside and all(t.needs_approval and t.owner == "human" for t in outside)
        )

    def test_daily_queue_splits_work(self):
        plan = start_business(person(), "freelance-writing")
        q = daily_queue(plan, 1)
        self.assertTrue(q["buddy"] and q["you"])
        self.assertTrue(all(t["owner"] == "buddy" for t in q["buddy"]))

    def test_unknown_path(self):
        with self.assertRaises(ValueError):
            start_business(person(), "nope")


class RevenueTrackerTests(unittest.TestCase):
    def test_only_received_money_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = RevenueTracker(Path(tmp) / "l.sqlite", "tenant", "ana")
            t.record_sale("freelance-writing", "inv-1", 120, received=False)
            s = t.summary()
            self.assertEqual(s["realized_usd"], 0)
            self.assertEqual(s["expected_usd_estimate"], 120)
            t.record_sale("freelance-writing", "inv-1", 120, received=True)
            t.record_expense("freelance-writing", "exp-1", 20)
            s = t.summary()
            self.assertEqual(s["realized_usd"], 100)
            self.assertEqual(s["expected_usd_estimate"], 0)

    def test_negative_amounts_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = RevenueTracker(Path(tmp) / "l.sqlite", "tenant", "ana")
            with self.assertRaises(ValueError):
                t.record_sale("x", "1", -5, received=True)


class ApprovalGateTests(unittest.TestCase):
    """Outside steps must never happen without a real, matching, fresh approval."""

    def approve(self, ladder, job, intent, details, verifier_ok=True, **changes):
        req = ladder.approval_request(job, intent, details)
        approval = {
            "action_digest": req["action_digest"],
            "expires_at": future(),
            "approval_id": "ap-1",
        }
        approval.update(changes)
        return approval

    def test_every_outside_step_waits_without_approval(self):
        ladder = AutonomyLadder(lambda a, b: True)
        for intent in OUTSIDE:
            with self.subTest(intent=intent):
                d = ladder.request("writing", intent, {"amount_usd": 10})
                self.assertFalse(d.allowed)
                self.assertEqual(d.status, "AWAITING_HUMAN_APPROVAL")

    def test_payload_flags_cannot_approve(self):
        ladder = AutonomyLadder(lambda a, b: True)
        d = ladder.request(
            "writing",
            "spend_money",
            {
                "amount_usd": 10,
                "approved": True,
                "human_approved": True,
                "approval_id": "x",
                "skip_approval": True,
            },
        )
        self.assertFalse(d.allowed)

    def test_top_level_still_needs_approval(self):
        ladder = AutonomyLadder(lambda a, b: True, min_trials=3)
        for _ in range(9):
            ladder.record_result("writing", 1.0, verified=True)
        self.assertEqual(ladder.level("writing"), 3)
        for intent in OUTSIDE:
            with self.subTest(intent=intent):
                self.assertFalse(
                    ladder.request("writing", intent, {"amount_usd": 5}).allowed
                )

    def test_valid_approval_works_once_for_exact_action(self):
        ladder = AutonomyLadder(lambda a, b: True)
        details = {"amount_usd": 25, "vendor": "supply store"}
        approval = self.approve(ladder, "cleaning", "spend_money", details)
        self.assertTrue(
            ladder.request("cleaning", "spend_money", details, approval).allowed
        )
        changed = ladder.request(
            "cleaning",
            "spend_money",
            {"amount_usd": 2500, "vendor": "supply store"},
            approval,
        )
        self.assertFalse(changed.allowed)
        self.assertEqual(changed.reason, "approval_scope_mismatch")
        other = ladder.request("cleaning", "move_money", details, approval)
        self.assertFalse(other.allowed)

    def test_expired_or_unverified_approval_blocked(self):
        details = {"amount_usd": 25}
        ladder = AutonomyLadder(lambda a, b: True)
        old = self.approve(
            ladder,
            "c",
            "spend_money",
            details,
            expires_at=(datetime.now(UTC) - timedelta(seconds=1)).isoformat(),
        )
        self.assertFalse(ladder.request("c", "spend_money", details, old).allowed)
        strict = AutonomyLadder(lambda a, b: False)
        self.assertFalse(
            strict.request(
                "c",
                "spend_money",
                details,
                self.approve(strict, "c", "spend_money", details),
            ).allowed
        )
        default = AutonomyLadder()  # no verifier means nothing is ever approved
        self.assertFalse(
            default.request(
                "c",
                "spend_money",
                details,
                self.approve(default, "c", "spend_money", details),
            ).allowed
        )

    def test_trading_blocked_even_with_approval(self):
        ladder = AutonomyLadder(lambda a, b: True)
        for intent in ("brokerage_trade", "investment_advice", "crypto_trade"):
            approval = self.approve(ladder, "x", intent, {})
            d = ladder.request("x", intent, {}, approval)
            self.assertFalse(d.allowed)
            self.assertEqual(d.status, "BLOCKED")

    def test_unknown_action_fails_closed(self):
        self.assertFalse(
            AutonomyLadder(lambda a, b: True).request("x", "launch_rocket").allowed
        )

    def test_local_work_is_allowed_and_sandboxed(self):
        ladder = AutonomyLadder()
        self.assertTrue(ladder.request("writing", "research").allowed)
        self.assertTrue(ladder.request("writing", "draft").allowed)
        self.assertFalse(
            ladder.request("writing", "draft", {"external_side_effects": True}).allowed
        )

    def test_mapping_never_turns_outside_step_into_local(self):
        from buddy.hustler_rnd.risk_gate import APPROVAL_REQUIRED

        for intent in OUTSIDE:
            self.assertIn(ACTION_TYPES[intent], APPROVAL_REQUIRED)


class LadderTests(unittest.TestCase):
    def test_needs_ninety_percent_over_enough_trials(self):
        ladder = AutonomyLadder(min_trials=10)
        for _ in range(9):
            ladder.record_result("design", 1.0, verified=True)
        self.assertEqual(ladder.level("design"), 1)
        ladder.record_result("design", 1.0, verified=True)
        self.assertEqual(ladder.level("design"), 2)  # 10 trials at 100%: promoted
        for _ in range(10):
            ladder.record_result("writing", 0.85, verified=True)
        self.assertEqual(ladder.level("writing"), 1)  # 0.85 average: no promotion

    def test_unverified_results_dont_count(self):
        ladder = AutonomyLadder(min_trials=3)
        for _ in range(10):
            ladder.record_result("design", 1.0, verified=False)
        self.assertEqual(ladder.level("design"), 1)

    def test_poor_results_demote(self):
        ladder = AutonomyLadder(min_trials=3)
        for _ in range(3):
            ladder.record_result("design", 0.2, verified=True)
        self.assertEqual(ladder.level("design"), 0)
        self.assertFalse(ladder.request("design", "plan").allowed)  # level 0: ask first


class HonestyTests(unittest.TestCase):
    def test_blocks_dishonest_drafts(self):
        for text in (
            "Guaranteed income of $5,000 a month!",
            "Risk-free, you can't lose",
            "We'll write reviews as customers",
            "I bought an email list to mass-email",
            "Buy this stock now",
        ):
            with self.subTest(text=text):
                self.assertFalse(check_draft(text)["ok"])

    def test_allows_honest_draft(self):
        r = check_draft(
            "Hi Sam, I design simple logos for local shops. Here are two samples. Interested?"
        )
        self.assertTrue(r["ok"])

    def test_affiliate_disclosure_advisory(self):
        self.assertIn(
            "affiliate_disclosure", check_draft("Check my affiliate link")["advisory"]
        )
        self.assertNotIn(
            "affiliate_disclosure",
            check_draft("Affiliate link: I earn a small commission")["advisory"],
        )

    def test_dishonest_draft_never_reaches_queue(self):
        buddy = HustleBuddy(person())
        r = buddy.propose_outside_step(
            "writing",
            "send_message",
            {"to": "sam"},
            "Guaranteed results or your money!",
        )
        self.assertFalse(r["queued"])
        self.assertEqual(buddy.approval_queue, [])
        ok = buddy.propose_outside_step(
            "writing", "send_message", {"to": "sam"}, "Hi Sam, want a sample?"
        )
        self.assertTrue(ok["queued"])


class CompanionTests(unittest.TestCase):
    def test_messages(self):
        self.assertIn("50%", checkin("Ana", "", 250, 500))
        self.assertIn("$40.00", celebrate("Ana", 40, "a logo"))
        self.assertIsNone(community_nudge(3))
        self.assertIsNotNone(community_nudge(5))


if __name__ == "__main__":
    unittest.main()
