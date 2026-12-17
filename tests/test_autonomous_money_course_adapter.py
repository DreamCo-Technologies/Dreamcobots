"""Tests for routing the revenue course through the canonical learning scheduler."""
from __future__ import annotations

import unittest

from buddy.bootcamp.autonomous_money_course_adapter import (
    AutonomousMoneyCourseAdapter,
    COURSE_CATEGORY,
)
from buddy.learning.study_resource_scheduler import Capability


class AutonomousMoneyCourseAdapterTests(unittest.TestCase):
    def setUp(self):
        self.adapter = AutonomousMoneyCourseAdapter()

    def test_exposes_all_course_material_as_scheduler_resources(self):
        resources = self.adapter.resources_for_division("any-division")
        self.assertEqual(len(resources), 24)
        self.assertEqual(len({resource.id for resource in resources}), 24)
        self.assertTrue(all(resource.category == COURSE_CATEGORY for resource in resources))
        self.assertTrue(all(resource.url.startswith("dreamco://bootcamp/") for resource in resources))

    def test_scheduler_selects_resource_and_returns_non_execution_plan(self):
        capability = Capability(
            name="Revenue workflow unit economics",
            category=COURSE_CATEGORY,
            score=0.2,
            failed_benchmarks=2,
        )
        plan = self.adapter.select_next(capability)
        self.assertIsNotNone(plan)
        self.assertEqual(plan["course_id"], "DREAMCO-BOOTCAMP-MON-2026")
        self.assertEqual(plan["execution_status"], "QUEUED_NOT_EXECUTED")
        self.assertFalse(plan["training_eligible"])
        self.assertFalse(plan["mastery_awarded"])
        self.assertIn("run_independent_holdout", plan["required_follow_up"])

    def test_lab_resource_includes_guardrails_rubric_and_reference_solution(self):
        resources = self.adapter.resources_for_division()
        lab_resource = next(resource for resource in resources if resource.name.endswith("practical lab"))
        metadata = self.adapter._resources[lab_resource.id]
        self.assertIn("Required guardrails", metadata["content"])
        self.assertIn("Grading rubric", metadata["content"])
        self.assertIn("Reference solution", metadata["content"])

    def test_recent_resources_are_excluded_by_existing_scheduler(self):
        capability = Capability(name="Revenue", category=COURSE_CATEGORY)
        first = self.adapter.select_next(capability)
        second = self.adapter.select_next(capability, recent_resource_ids={first["resource_id"]})
        self.assertNotEqual(first["resource_id"], second["resource_id"])

    def test_training_policy_defaults_fail_closed(self):
        decision = self.adapter.evaluate_training_use()
        self.assertFalse(decision["first_party_policy_decision"]["eligible"])
        self.assertFalse(decision["training_eligible"])
        self.assertFalse(decision["training_gate_authorized"])

    def test_first_party_policy_pass_is_not_training_authorization(self):
        decision = self.adapter.evaluate_training_use({
            "ownership_confirmed": True,
            "safety_review_passed": True,
        })
        self.assertTrue(decision["first_party_policy_decision"]["eligible"])
        self.assertFalse(decision["training_eligible"])
        self.assertFalse(decision["training_gate_authorized"])

    def test_invalid_capability_type_is_rejected(self):
        with self.assertRaises(TypeError):
            self.adapter.select_next({"category": COURSE_CATEGORY})


if __name__ == "__main__":
    unittest.main()
