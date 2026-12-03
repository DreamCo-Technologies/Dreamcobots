import json, tempfile, unittest
from pathlib import Path
from tools.continue_resumable_test_matrix import decide

class ResumableContinuationTest(unittest.TestCase):
    def test_all_slots_complete_does_not_continue(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for slot in range(256):
                folder = root / f"shard-{slot}"
                folder.mkdir()
                (folder / "report.json").write_text(json.dumps(
                    {"slot": slot, "pending_work": False, "timed_out_or_budget_exhausted": False,
                     "continuation_depth": 0}), encoding="utf-8")
            result = decide(root)
            self.assertFalse(result["should_continue"])
            self.assertEqual(result["reported_slots"], 256)

    def test_timeout_continues_and_increments_depth(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "report.json").write_text(json.dumps(
                {"slot": 0, "pending_work": True, "timed_out_or_budget_exhausted": True,
                 "continuation_depth": 2}), encoding="utf-8")
            result = decide(root)
            self.assertTrue(result["should_continue"])
            self.assertEqual(result["next_depth"], 3)
            self.assertIn(0, result["timeout_slots"])

    def test_persistent_test_failure_stops_blind_automatic_reruns(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for slot in range(256):
                folder = root / f"shard-{slot}"
                folder.mkdir()
                report = {"slot": slot, "pending_work": slot == 0,
                          "timed_out_or_budget_exhausted": False,
                          "continuation_depth": 0}
                if slot == 0:
                    report["failures_this_run"] = [{"path": "tests/test_broken.py"}]
                (folder / "report.json").write_text(json.dumps(report), encoding="utf-8")
            result = decide(root)
            self.assertFalse(result["should_continue"])
            self.assertIn(0, result["failed_slots"])
            self.assertIn("diagnose", result["reason"])

    def test_missing_shard_continues_within_limit(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "report.json").write_text(json.dumps(
                {"slot": 0, "pending_work": False, "timed_out_or_budget_exhausted": False,
                 "continuation_depth": 1}), encoding="utf-8")
            result = decide(root)
            self.assertTrue(result["should_continue"])
            self.assertEqual(len(result["missing_slots"]), 255)

    def test_depth_limit_stops_timeout_continuation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "report.json").write_text(json.dumps(
                {"slot": 0, "pending_work": True, "timed_out_or_budget_exhausted": True,
                 "continuation_depth": 5}), encoding="utf-8")
            result = decide(root)
            self.assertFalse(result["should_continue"])
            self.assertIn("limit reached", result["reason"])

if __name__ == "__main__":
    unittest.main()
