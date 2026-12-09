import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.distill_resumable_test_failures import build_distillation, render_markdown


class ResumableFailureDistillationTests(unittest.TestCase):
    def test_cli_runs_from_tools_path_without_external_pythonpath(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [sys.executable, str(root / "tools" / "distill_resumable_test_failures.py"), "--help"],
            cwd=root, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("--artifact-root", result.stdout)

    def write_report(self, root, slot, report):
        folder = root / f"shard-{slot}"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "report.json").write_text(json.dumps(report), encoding="utf-8")

    def test_failure_becomes_unverified_division_routed_candidate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.write_report(root, 4, {
                "slot": 4, "slot_count": 256, "timed_out_or_budget_exhausted": False,
                "failures_this_run": [{"phase": "initial", "path": "tests/test_api.py",
                                       "return_code": 1, "attempt": 2,
                                       "stdout": "do not copy this", "stderr": "secret=do-not-copy"}],
                "pending": []
            })
            report = build_distillation(root)
            self.assertEqual(report["lesson_candidate_count"], 1)
            row = report["lesson_candidates"][0]
            self.assertEqual(row["status"], "observed_unverified")
            self.assertEqual(row["division_owner_masterbot_id"], 63)
            self.assertEqual(row["collaborating_masterbot_ids"], [41])
            self.assertFalse(row["training_eligible"])
            self.assertFalse(row["mastery_claimed"])
            self.assertFalse(row["weights_trained"])
            self.assertNotIn("secret", json.dumps(report))
            self.assertNotIn("do not copy", json.dumps(report))

    def test_timeout_pending_work_is_distilled_without_raw_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.write_report(root, 8, {
                "slot": 8, "timed_out_or_budget_exhausted": True,
                "failures_this_run": [],
                "pending": [{"phase": "initial", "path": "tests/test_slow.py", "sha256": "a" * 64}]
            })
            report = build_distillation(root)
            row = report["lesson_candidates"][0]
            self.assertEqual(row["failure_kind"], "timeout")
            self.assertEqual(row["exit_code"], 124)
            self.assertEqual(row["division_owner_masterbot_id"], 63)

    def test_missing_shards_are_unknown_not_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.write_report(root, 0, {"slot": 0, "timed_out_or_budget_exhausted": False,
                                        "failures_this_run": [], "pending": []})
            (root / "summary-folder").mkdir()
            (root / "summary-folder" / "summary.json").write_text(json.dumps({"reported_slots": 1}), encoding="utf-8")
            report = build_distillation(root)
            self.assertEqual(report["matrix_summary"]["reported_slots"], 1)
            self.assertEqual(len(report["missing_report_slots"]), 255)
            self.assertTrue(report["truth_boundary"]["unknown_or_missing_shards_are_not_passes"])

    def test_malformed_and_traversal_paths_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.write_report(root, 0, {"slot": 0, "timed_out_or_budget_exhausted": False,
                "failures_this_run": [
                    {"phase": "initial", "path": "../../secret.txt", "return_code": 1},
                    {"phase": "other", "path": "tests/test_x.py", "return_code": 1},
                    {"phase": "initial", "path": "tests/test_ok.py", "return_code": 1}
                ], "pending": []})
            report = build_distillation(root)
            self.assertEqual(report["lesson_candidate_count"], 1)
            self.assertEqual(report["lesson_candidates"][0]["test_path"], "tests/test_ok.py")

    def test_markdown_contains_visual_learning_flow_and_truth_boundaries(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.write_report(root, 0, {"slot": 0, "timed_out_or_budget_exhausted": False,
                "failures_this_run": [], "pending": []})
            rendered = render_markdown(build_distillation(root))
            self.assertIn("flowchart TD", rendered)
            self.assertIn("Missing receipts are not test passes.", rendered)
            self.assertIn("Mastery: **not claimed**", rendered)


if __name__ == "__main__":
    unittest.main()
