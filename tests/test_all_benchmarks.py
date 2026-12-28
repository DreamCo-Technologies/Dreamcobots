import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from buddy.learning import all_benchmarks


class AllBenchmarkLessonsTests(unittest.TestCase):
    def test_live_results_are_reported_without_hard_coding_zero(self):
        with tempfile.TemporaryDirectory() as temp:
            index = Path(temp) / "index.json"
            index.write_text(json.dumps({
                "programs": [
                    {"id": "alpha", "name": "Alpha benchmark", "live_results_completed": 1},
                    {"id": "beta", "name": "Beta benchmark", "live_results_completed": 0,
                     "check_command": "python -m unittest tests.test_beta"}
                ],
                "repositorySuites": [{"id": "repo-suite", "name": "Repository suite",
                                      "live_results_completed": 2}]
            }), encoding="utf-8")
            with patch.object(all_benchmarks, "INDEX", index):
                report = all_benchmarks.learn()
            self.assertEqual(report["benchmarks"], 3)
            self.assertEqual(report["live_results"], 3)
            self.assertIn("live result is on file", report["lessons"][0])
            self.assertIn("Do not record a pass", report["lessons"][1])
            self.assertFalse(report["mastered"])
            self.assertFalse(report["weights_trained"])

    def test_missing_live_results_remain_unknown_not_mastery(self):
        with tempfile.TemporaryDirectory() as temp:
            index = Path(temp) / "index.json"
            index.write_text(json.dumps({
                "programs": [{"id": "alpha", "live_results_completed": 0}],
                "repositorySuites": []
            }), encoding="utf-8")
            with patch.object(all_benchmarks, "INDEX", index):
                report = all_benchmarks.learn()
            self.assertEqual(report["live_results"], 0)
            self.assertIn("Do not record a pass", report["lessons"][0])
            self.assertFalse(report["mastered"])


if __name__ == "__main__":
    unittest.main()
