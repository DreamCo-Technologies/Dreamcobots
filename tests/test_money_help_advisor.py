from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest

MODULE_PATH = Path(__file__).resolve().parents[1] / "buddy" / "revenue" / "money_help_advisor.py"
SPEC = importlib.util.spec_from_file_location("buddy_money_help_advisor_test_module", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
import sys
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class MoneyHelpAdvisorTests(unittest.TestCase):
    def test_covers_money_help_domains_and_more(self):
        categories = {item.category for item in MODULE.OPTIONS}
        self.assertTrue({
            "emergency", "benefits", "budgeting", "bills", "debt", "credit",
            "employment", "training", "freelancing", "ai_business",
            "software_business", "research", "resale", "procurement",
            "grants_and_funding", "business", "innovation"
        }.issubset(categories))

    def test_emergency_user_gets_essentials_first(self):
        profile = MODULE.MoneyHelpProfile(goal="emergency", budget="zero", urgency="today")
        plan = MODULE.recommend_money_help(profile)
        top = [item.option.category for item in plan.ranked_options[:3]]
        self.assertTrue(set(top).intersection({"emergency", "benefits", "bills"}))
        self.assertIn("prioritize local emergency services", plan.urgent_safety_note.lower())

    def test_zero_budget_income_ranking_includes_low_cost_paths(self):
        profile = MODULE.MoneyHelpProfile(goal="income", budget="zero", urgency="this_week",
                                          wants_remote=True, skills=("writing", "spreadsheets"))
        plan = MODULE.recommend_money_help(profile, limit=7)
        self.assertTrue(any(x.option.category in {"employment", "freelancing", "ai_business"} for x in plan.ranked_options))
        self.assertTrue(all(x.option.requires_human_approval for x in plan.ranked_options))

    def test_credit_recommendations_have_no_score_guarantees(self):
        plan = MODULE.recommend_money_help(MODULE.MoneyHelpProfile(goal="credit"))
        credit = next(x.option for x in plan.ranked_options if x.option.category == "credit")
        self.assertTrue(any("No guaranteed score increases" in caution for caution in credit.cautions))

    def test_actor_split_always_separates_four_actor_types(self):
        expected = {"ai", "software", "robot", "human"}
        for option in MODULE.OPTIONS:
            self.assertEqual(set(option.actor_split), expected)

    def test_no_financial_action_is_autonomously_approved(self):
        for option in MODULE.OPTIONS:
            self.assertTrue(option.requires_human_approval)

    def test_rejects_invalid_inputs(self):
        with self.assertRaises(ValueError):
            MODULE.recommend_money_help(MODULE.MoneyHelpProfile(hours_per_week=200))
        with self.assertRaises(ValueError):
            MODULE.recommend_money_help(MODULE.MoneyHelpProfile(location_code="Wisconsin"))
        with self.assertRaises(ValueError):
            MODULE.recommend_money_help(MODULE.MoneyHelpProfile(), limit=0)


if __name__ == "__main__":
    unittest.main()
