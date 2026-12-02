from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.build_bootcamp_coverage_scorecard import build_scorecard


class BootcampCoverageScorecardTests(unittest.TestCase):
    def test_missing_events_are_not_measured_not_zero_percent(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            scorecard = build_scorecard(Path(temp) / "missing.jsonl")
        self.assertIsNone(scorecard["overall"]["coverage_percent"])
        self.assertEqual(scorecard["overall"]["measurement_status"], "not_measured")
        self.assertEqual(set(scorecard["categories"]), {"software", "ai", "human", "robot"})

    def test_verified_complete_evidence_is_counted_without_inflating_other_categories(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "events.jsonl"
            event = {
                "category": "robot",
                "task_id": "robot-navigation",
                "evidence_types": ["playbook", "capability_contract", "sandbox", "target_benchmark", "holdout_benchmark", "regression_benchmark", "rights_evidence"],
                "rights_approved": True,
                "verified": True,
                "source_revision": "dreamcity-adapter-v0",
                "evidence_ref": "evidence/robot-navigation.json",
            }
            path.write_text(json.dumps(event) + "\\n", encoding="utf-8")
            scorecard = build_scorecard(path)
        self.assertEqual(scorecard["categories"]["robot"]["coverage_percent"], 100.0)
        self.assertEqual(scorecard["categories"]["robot"]["measurement_status"], "measured")
        self.assertIsNone(scorecard["categories"]["human"]["coverage_percent"])

    def test_unverified_evidence_does_not_count_as_coverage(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "events.jsonl"
            event = {
                "category": "human",
                "task_id": "onet-task-1",
                "evidence_types": ["playbook", "capability_contract", "sandbox", "target_benchmark", "holdout_benchmark", "regression_benchmark", "rights_evidence"],
                "rights_approved": True,
                "verified": False,
                "source_revision": "onet-release",
                "evidence_ref": "evidence/task.json",
            }
            path.write_text(json.dumps(event) + "\\n", encoding="utf-8")
            scorecard = build_scorecard(path)
        self.assertEqual(scorecard["categories"]["human"]["task_count"], 0)
        self.assertIsNone(scorecard["categories"]["human"]["coverage_percent"])


if __name__ == "__main__":
    unittest.main()
