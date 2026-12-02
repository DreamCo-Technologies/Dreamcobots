from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from tools.build_bootcamp_coverage_scorecard import build_scorecard


class BootcampCoverageScorecardTests(unittest.TestCase):
    def _write_event(self, root: Path, category: str, verified: bool = True) -> Path:
        evidence_types = ["playbook", "capability_contract", "sandbox", "target_benchmark", "holdout_benchmark", "regression_benchmark", "rights_evidence"]
        artifact = {
            "category": category,
            "task_id": f"{category}-task-1",
            "evidence_types": evidence_types,
            "rights_approved": True,
            "verified": verified,
            "source_revision": "fixture-v1",
        }
        artifact_path = root / "evidence" / f"{category}.json"
        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(artifact, sort_keys=True).encode("utf-8")
        artifact_path.write_bytes(raw)
        event = dict(artifact)
        event.update({
            "evidence_ref": artifact_path.relative_to(root).as_posix(),
            "evidence_sha256": hashlib.sha256(raw).hexdigest(),
            "reviewer_id": "faculty-reviewer-1",
            "reviewed_at": "2026-12-02T00:00:00Z",
            "approval_ref": "APPROVAL-001",
        })
        events_path = root / "events.jsonl"
        events_path.write_text(json.dumps(event) + "\n", encoding="utf-8")
        return events_path

    def test_missing_events_are_not_measured_not_zero_percent(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            scorecard = build_scorecard(root / "missing.jsonl", root)
        self.assertIsNone(scorecard["overall"]["coverage_percent"])
        self.assertEqual(scorecard["overall"]["measurement_status"], "not_measured")
        self.assertEqual(set(scorecard["categories"]), {"software", "ai", "human", "robot"})

    def test_verified_complete_evidence_is_counted_only_for_its_category(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            events = self._write_event(root, "robot")
            scorecard = build_scorecard(events, root)
        self.assertEqual(scorecard["categories"]["robot"]["coverage_percent"], 100.0)
        self.assertEqual(scorecard["categories"]["robot"]["measurement_status"], "measured")
        self.assertIsNone(scorecard["categories"]["human"]["coverage_percent"])

    def test_unverified_evidence_does_not_count_as_coverage(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            events = self._write_event(root, "human", verified=False)
            scorecard = build_scorecard(events, root)
        self.assertEqual(scorecard["categories"]["human"]["task_count"], 1)
        self.assertEqual(scorecard["categories"]["human"]["coverage_percent"], 0.0)
        self.assertEqual(scorecard["categories"]["human"]["measurement_status"], "partial")

    def test_evidence_tampering_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            events = self._write_event(root, "software")
            artifact = root / "evidence" / "software.json"
            artifact.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                build_scorecard(events, root)


if __name__ == "__main__":
    unittest.main()
