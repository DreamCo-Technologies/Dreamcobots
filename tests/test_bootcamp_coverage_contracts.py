from __future__ import annotations

import json
import unittest
from pathlib import Path

from buddy.learning.course_track_registry import _rows

ROOT = Path(__file__).resolve().parents[1]


def load_json(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


class BootcampCoverageContractTests(unittest.TestCase):
    def test_scorecard_requires_four_distinct_categories(self) -> None:
        schema = load_json("config/buddy-bootcamp-coverage-scorecard.schema.json")
        category_schema = schema["properties"]["categories"]
        self.assertEqual(
            set(category_schema["required"]),
            {"software", "ai", "human", "robot"},
        )
        summary = schema["$defs"]["summary"]
        self.assertIn("coverage_percent", summary["required"])
        self.assertIn("measurement_status", summary["properties"])
        self.assertIn("null", summary["properties"]["coverage_percent"]["type"])

    def test_robotics_track_is_simulation_first_and_fail_closed(self) -> None:
        track = load_json("config/buddy-robotics-track.json")
        self.assertEqual(track["status"], "curriculum_contract_defined_simulator_integration_pending")
        self.assertTrue(track["execution_policy"]["simulation_first"])
        self.assertEqual(track["execution_policy"]["physical_actuation_default"], "disabled")
        self.assertEqual(len(track["capabilities"]), 8)
        self.assertTrue(track["benchmark_requirements"]["pure_language_model_score_is_not_sufficient"])
        for capability in track["capabilities"]:
            self.assertTrue(capability["benchmark"])
            self.assertTrue(capability["sandbox"])

    def test_occupational_playbook_requires_real_tool_evidence_and_approval(self) -> None:
        schema = load_json("config/buddy-occupational-playbook.schema.json")
        required = set(schema["required"])
        self.assertIn("tools", required)
        self.assertIn("human_approval_points", required)
        self.assertIn("rights_evidence", required)
        self.assertIn("benchmarks", required)
        self.assertEqual(
            set(schema["properties"]["benchmarks"]["required"]),
            {"target", "holdout", "regression"},
        )

    def test_robotics_track_is_registered_in_shared_buddy_course_runtime(self) -> None:
        registry = load_json("config/buddy-course-track-registry.json")
        track = next(row for row in registry["tracks"] if row["id"] == "robotics-embodied")
        source = load_json(track["source"])
        lessons = _rows(track, source, ROOT)
        self.assertEqual(len(lessons), 8)
        self.assertTrue(all(row["content_status"] == "authoring_backlog" for row in lessons))
        self.assertTrue(all(row["learner_visible"] is False for row in lessons))
        self.assertTrue(all(row["review_status"] == "review_required" for row in lessons))

    def test_bootcamp_registry_references_new_contracts(self) -> None:
        text = (ROOT / "buddy/bootcamp/buddy_bootcamp.yaml").read_text(encoding="utf-8")
        for required in (
            "robotics_embodied_systems",
            "config/buddy-bootcamp-coverage-scorecard.schema.json",
            "config/buddy-occupational-playbook.schema.json",
            "config/buddy-robotics-track.json",
            "simulator_integration_status: pending_asset_inventory_and_adapter_verification",
            "physical_actuation_default: disabled",
        ):
            self.assertIn(required, text)


if __name__ == "__main__":
    unittest.main()
