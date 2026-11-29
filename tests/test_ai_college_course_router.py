from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from buddy.learning.ai_college_course_router import (
    AUTHORING_METHODS,
    load_ai_college_courses,
    plan_next_for_masterbot,
    resources_for_masterbot,
)
from buddy.learning.study_resource_scheduler import Capability


class AIColllegeCourseRouterTests(unittest.TestCase):
    def _root(self, root: Path) -> Path:
        (root / "config").mkdir(parents=True)
        (root / "config/generated").mkdir(parents=True)
        (root / "config/masterbot-65-registry.json").write_text(
            json.dumps({"divisions": [
                {"id": lane_id, "name": f"Lane{lane_id}"}
                for lane_id in range(1, 66)
            ]}),
            encoding="utf-8",
        )
        (root / "config/ai-college-task-assignments.json").write_text(
            json.dumps({
                "schema": "dreamco.ai_college_task_assignments.v1",
                "lanes": {
                    str(lane_id): {
                        "tier_1_ai": [],
                        "tier_2_robot": [],
                        "tier_3_swarm_collaboration": [],
                        "tier_4_human_mandatory": [],
                    }
                    for lane_id in range(1, 66)
                },
            }),
            encoding="utf-8",
        )
        return root

    def test_router_loads_all_65_canonical_course_shells(self):
        with tempfile.TemporaryDirectory() as tmp:
            courses = load_ai_college_courses(self._root(Path(tmp)))
            self.assertEqual(len(courses), 65)
            self.assertEqual(sum(row["lane_role"] == "domain_division" for row in courses), 45)
            self.assertEqual(sum(row["lane_role"] == "shared_platform_masterbot" for row in courses), 20)

    def test_masterbot_resource_is_authoring_work_not_claimed_course_completion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(Path(tmp))
            resources = resources_for_masterbot("Lane46", root)
            self.assertEqual(len(resources), 1)
            self.assertIn("map_authorized_onet_tasks", resources[0].methods)
            self.assertIn("complete_three_division_swarm_capstone", resources[0].methods)

    def test_plan_keeps_training_and_mastery_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(Path(tmp))
            plan = plan_next_for_masterbot(
                "Lane1",
                [Capability(name="occupational task mapping", category="ai_college_course_authoring")],
                root,
            )
            self.assertIsNotNone(plan)
            self.assertEqual(plan["completion_status"], "queued_for_course_authoring")
            self.assertFalse(plan["mastery_awarded"])
            self.assertFalse(plan["model_weight_training_authorized"])
            self.assertFalse(plan["paid_compute_authorized"])
            self.assertEqual(plan["required_authoring_methods"], list(AUTHORING_METHODS))
            self.assertEqual(plan["course_status"], "TASK_MAPPING_PENDING")
            self.assertFalse(plan["onet_task_index"]["available"])
            self.assertFalse(plan["onet_task_index"]["training_eligible"] if "training_eligible" in plan["onet_task_index"] else False)

    def test_complete_onet_index_is_visible_but_not_auto_assigned(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(Path(tmp))
            index = root / "data/onet/onet-task-index.json"
            index.parent.mkdir(parents=True)
            index.write_text(json.dumps({
                "source": {"version": "31.0", "source_file_sha256": "a" * 64},
                "inventory": {"complete": True},
                "tasks": [{"task_id": "1"}, {"task_id": "2"}],
            }), encoding="utf-8")
            plan = plan_next_for_masterbot(
                "Lane1",
                [Capability(name="task mapping", category="ai_college_course_authoring")],
                root,
            )
            self.assertTrue(plan["onet_task_index"]["available"])
            self.assertTrue(plan["onet_task_index"]["complete"])
            self.assertEqual(plan["onet_task_index"]["task_count"], 2)
            self.assertFalse(plan["onet_task_index"]["lane_assignments_approved"])
            self.assertFalse(plan["onet_task_index"]["execution_tier_assignments_approved"])
            self.assertFalse(plan["onet_task_index"]["training_eligible"])

    def test_unknown_masterbot_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                resources_for_masterbot("NotALane", self._root(Path(tmp)))


if __name__ == "__main__":
    unittest.main()
