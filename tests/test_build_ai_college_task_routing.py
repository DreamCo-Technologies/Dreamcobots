from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.build_ai_college_task_routing import (
    build_manifest,
    generate,
    load_registry,
    load_domain_crosswalk,
    DEFAULT_DOMAIN_CROSSWALK,
    validate_task,
)


def example_lane():
    return {"id": 1, "name": "ExampleDivision", "role": "domain_division"}


def example_source():
    return {
        "system": "O*NET",
        "version": "31.0",
        "record_id": "TASK-EXAMPLE-001",
        "occupation_code": "15-1252.00",
        "source_url": "https://www.onetonline.org/",
        "rights_review_status": "approved",
    }


class AITaskRoutingTests(unittest.TestCase):
    def test_empty_course_is_pending_not_graduated(self):
        manifest = build_manifest(example_lane(), {"lanes": {}})
        self.assertEqual(manifest["course_status"], "TASK_MAPPING_PENDING")
        self.assertEqual(manifest["graduation_gate"]["status"], "blocked_pending_task_mapping")
        for tier in manifest["task_pipeline"].values():
            self.assertEqual(tier["status"], "pending")
            self.assertEqual(tier["tasks"], [])

    def test_tier_order_and_three_division_capstone_are_explicit(self):
        manifest = build_manifest(example_lane(), {"lanes": {}})
        self.assertEqual(
            list(manifest["task_pipeline"]),
            ["tier_1_ai", "tier_2_robot", "tier_3_swarm_collaboration", "tier_4_human_mandatory"],
        )
        self.assertEqual(manifest["cross_division_capstone"]["minimum_external_divisions"], 3)
        self.assertEqual(manifest["lane_role"], "domain_division")
        self.assertEqual(manifest["domain_mapping"]["mapping_status"], "unresolved")
        self.assertTrue(manifest["domain_mapping"]["owner_review_required"])

    def test_proposed_domain_mapping_is_not_auto_approved(self):
        mapping = {
            1: {
                "domain_id": "example",
                "domain_name": "ExampleDivision",
                "masterbot_name": "ExampleDivision",
                "mapping_status": "proposed_exact_name_match",
                "review_required": True,
                "owner_approval": None,
            }
        }
        manifest = build_manifest(example_lane(), {"lanes": {}}, mapping)
        self.assertEqual(manifest["domain_mapping"]["mapping_status"], "proposed_exact_name_match")
        self.assertIsNone(manifest["domain_mapping"]["owner_approval"])
        self.assertTrue(manifest["domain_mapping"]["owner_review_required"])

    def test_shared_platform_lane_is_not_mislabeled_as_domain(self):
        lane = {"id": 46, "name": "DreamResearch"}
        manifest = build_manifest(lane, {"lanes": {}})
        self.assertEqual(manifest["lane_role"], "shared_platform_masterbot")
        self.assertEqual(
            manifest["domain_mapping"]["mapping_status"],
            "shared_platform_lane_no_primary_domain",
        )

    def test_human_mandatory_task_cannot_be_automated(self):
        task = {
            "task_id": "T1",
            "title": "Professional sign-off",
            "source": example_source(),
            "execution_controls": {
                "automation_prohibited": False,
                "qualified_human_role": "licensed professional",
            },
        }
        errors = validate_task(task, "tier_4_human_mandatory")
        self.assertTrue(any("automation_prohibited=true" in error for error in errors))

    def test_robot_task_requires_physical_safety_controls(self):
        task = {
            "task_id": "T2",
            "title": "Operate physical equipment",
            "source": example_source(),
            "execution_controls": {"hardware_scope": "test rig"},
        }
        errors = validate_task(task, "tier_2_robot")
        self.assertTrue(any("hazard_assessment" in error for error in errors))
        self.assertTrue(any("emergency_stop_plan" in error for error in errors))

    def test_ai_task_requires_digital_scope_and_side_effect_bounds(self):
        task = {
            "task_id": "T3",
            "title": "Analyze a dataset",
            "source": example_source(),
            "execution_controls": {
                "execution_mode": "digital",
                "external_side_effects": True,
            },
        }
        errors = validate_task(task, "tier_1_ai")
        self.assertTrue(any("bound external side effects" in error for error in errors))

    def test_unreviewed_source_is_not_eligible(self):
        task = {
            "task_id": "T4",
            "title": "Source task",
            "source": {**example_source(), "rights_review_status": "pending"},
            "execution_controls": {
                "execution_mode": "digital",
                "external_side_effects": False,
            },
        }
        errors = validate_task(task, "tier_1_ai")
        self.assertTrue(any("rights review is not approved" in error for error in errors))

    def test_generator_creates_65_pending_manifests_from_canonical_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            registry_path = root / "registry.json"
            output = root / "out"
            registry_path.write_text(
                json.dumps({"divisions": [
                    {"id": lane_id, "name": f"Lane{lane_id}", "role": "canonical_masterbot_lane"}
                    for lane_id in range(1, 66)
                ]}),
                encoding="utf-8",
            )
            report = generate(registry_path, root / "missing-assignments.json", output, root / "missing-crosswalk.json")
            self.assertEqual(report["generated_manifest_count"], 65)
            self.assertEqual(report["domain_division_lane_count"], 45)
            self.assertEqual(report["shared_platform_lane_count"], 20)
            self.assertFalse(report["graduation_claimed"])
            self.assertEqual(len(list(output.glob("*.json"))), 66)

    def test_approved_crosswalk_keeps_45_primary_and_10_collaborator_domains_independent(self):
        primary = load_domain_crosswalk(DEFAULT_DOMAIN_CROSSWALK)
        self.assertEqual(len(primary), 45)
        from pathlib import Path
        crosswalk = json.loads(DEFAULT_DOMAIN_CROSSWALK.read_text(encoding="utf-8"))
        self.assertEqual(len(crosswalk["domains"]), 55)
        self.assertEqual(sum(row["mapping_status"] == "approved_collaborator_mapping" for row in crosswalk["domains"]), 10)
        self.assertEqual(sum(row["mapping_status"] == "approved_exact_name_match" for row in crosswalk["domains"]), 45)
        self.assertEqual(sum(row["mapping_status"] == "unresolved" for row in crosswalk["domains"]), 0)
        self.assertEqual(crosswalk["counts"]["approved_shared_platform_services"], 20)

    def test_registry_rejects_missing_canonical_lane(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registry.json"
            path.write_text(json.dumps({"divisions": []}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_registry(path)


if __name__ == "__main__":
    unittest.main()
