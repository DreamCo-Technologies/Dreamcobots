"""Cross-component integration contract for the MON course and canonical Bootcamp."""
from __future__ import annotations

import unittest

from buddy.bootcamp.autonomous_money_course_adapter import AutonomousMoneyCourseAdapter


class AutonomousMoneyCourseIntegrationTests(unittest.TestCase):
    def test_catalog_summary_declares_study_only_capabilities(self):
        summary = AutonomousMoneyCourseAdapter().catalog_summary()
        self.assertEqual(summary["modules_count"], 6)
        self.assertEqual(summary["scheduler_resource_count"], 24)
        self.assertEqual(summary["scheduler"], "buddy.learning.study_resource_scheduler")
        self.assertFalse(summary["execution_enabled"])
        self.assertFalse(summary["training_enabled"])
        self.assertFalse(summary["mastery_awards_enabled"])

    def test_course_is_shared_material_not_a_model_registry_assignment(self):
        adapter = AutonomousMoneyCourseAdapter()
        ids_for_masterbot = {item.id for item in adapter.resources_for_division(1)}
        ids_for_domain = {item.id for item in adapter.resources_for_division("domain-model-01")}
        self.assertEqual(ids_for_masterbot, ids_for_domain)
        self.assertEqual(len(ids_for_masterbot), 24)

    def test_no_resource_selection_can_enable_training_or_mastery(self):
        from buddy.learning.study_resource_scheduler import Capability
        adapter = AutonomousMoneyCourseAdapter()
        capability = Capability(
            name="Commercial workflow governance",
            category="autonomous_revenue_monetization",
            score=0.0,
        )
        plan = adapter.select_next(capability)
        self.assertFalse(plan["training_eligible"])
        self.assertFalse(plan["mastery_awarded"])
        self.assertEqual(plan["execution_status"], "QUEUED_NOT_EXECUTED")


if __name__ == "__main__":
    unittest.main()
