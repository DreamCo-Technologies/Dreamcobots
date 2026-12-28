from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.build_ai_college_task_routing import (
    build_manifest,
    generate,
    load_registry,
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
                "mapping_status": "approved_exact_name_match",
                "review_required": False,
                "owner_approval": {"approval_record_id": "TEST-APPROVAL"},
            }
        }
        manifest = build_manifest(example_lane(), {"lanes": {}}, mapping)
        self.assertEqual(manifest["domain_mapping"]["mapping_status"], "approved_exact_name_match")
        self.assertEqual(manifest["domain_mapping"]["owner_approval"]["approval_record_id"], "TEST-APPROVAL")
        self.assertFalse(manifest["domain_mapping"]["owner_review_required"])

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

    def test_approved_collaborators_are_counted_separately_from_unresolved_domains(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            registry = root / "registry.json"
            crosswalk = root / "crosswalk.json"
            assignments = root / "assignments.json"
            output = root / "out"
            registry.write_text(json.dumps({"divisions": [
                {"id": lane_id, "name": f"Lane{lane_id}"} for lane_id in range(1, 66)
            ]}), encoding="utf-8")
            crosswalk.write_text(json.dumps({"domains": [
                {"domain_id": "primary", "domain_name": "Lane1", "masterbot_id": 1,
                 "masterbot_name": "Lane1", "mapping_status": "approved_exact_name_match",
                 "review_required": False, "owner_approval": {"approval_record_id": "TEST-APPROVAL"}},
                {"domain_id": "collab", "domain_name": "Affiliate", "masterbot_id": None,
                 "mapping_status": "approved_collaborator_mapping"},
                {"domain_id": "pending", "domain_name": "Future", "masterbot_id": None,
                 "mapping_status": "unresolved"},
            ]}), encoding="utf-8")
            assignments.write_text(json.dumps({"schema": "dreamco.ai_college_task_assignments.v1", "lanes": {}}), encoding="utf-8")
            report = generate(registry, assignments, output, crosswalk)
            self.assertEqual(report["approved_primary_domain_mapping_count"], 1)
            self.assertEqual(report["approved_collaborator_domain_count"], 1)
            self.assertEqual(report["unresolved_supplemental_domain_count"], 1)
            self.assertEqual(report["domain_mappings_owner_approved"], 1)

    def test_curriculum_workflow_asserts_approved_collaborator_not_unresolved_count(self):
        workflow = Path(__file__).resolve().parents[1] / ".github/workflows/dreamco-division-curriculum.yml"
        source = workflow.read_text(encoding="utf-8")
        self.assertIn('report["approved_primary_domain_mapping_count"] == 45', source)
        self.assertIn('report["approved_collaborator_domain_count"] == 10', source)
        self.assertIn('report["unresolved_supplemental_domain_count"] == 0', source)

    def test_registry_rejects_missing_canonical_lane(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registry.json"
            path.write_text(json.dumps({"divisions": []}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_registry(path)


if __name__ == "__main__":
    unittest.main()
