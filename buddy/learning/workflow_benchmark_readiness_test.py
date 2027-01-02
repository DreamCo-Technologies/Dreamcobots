import json
import shlex
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from workflow_benchmark_readiness import build_events, inventory


class WorkflowBenchmarkReadinessTest(unittest.TestCase):
    def test_learning_workflow_executes_every_focused_regression_file(self) -> None:
        workflow = (
            Path(__file__).resolve().parents[2]
            / ".github/workflows/continuous-learning-runner.yml"
        ).read_text(encoding="utf-8")
        step = workflow.split(
            "      - name: Execute all focused learning regression tests\n", 1
        )
        self.assertEqual(len(step), 2, "Missing focused regression execution step")
        block = step[1].split("      - name:", 1)[0].split("run: |", 1)[1]
        tokens = shlex.split(block.replace("\\\n", " "))
        self.assertEqual(tokens[:4], ["python", "-m", "pytest", "-q"])
        expected = {
            "buddy/learning/continuous_learning_controller_test.py",
            "buddy/learning/registered_runner_test.py",
            "buddy/learning/daily_distillation_measurements_test.py",
            "buddy/learning/workflow_benchmark_readiness_test.py",
            "buddy/bootcamp/live_learning_bridge_test.py",
            "tests/test_dreamco_portfolio_scan.py",
            "tests/test_dreamco_portfolio_source_scan.py",
            "tests/test_buddy_portfolio_repair_intake.py",
            "tests/test_buddy_daily_package_builder.py",
            "tests/test_buddy_daily_learning_cycle.py",
            "tests/test_render_buddy_training_readiness.py",
        }
        self.assertCountEqual(tokens[4:], expected)

    def test_files_and_events_cover_the_repository_without_claiming_execution(
        self,
    ) -> None:
        found = inventory()
        self.assertEqual(found["missing"], [])
        self.assertGreaterEqual(len(found["workflows"]), 80)
        self.assertGreaterEqual(len(found["benchmarks"]), 10)
        events = build_events(found)
        self.assertEqual(
            len(events["events"]), len(found["workflows"]) + len(found["benchmarks"])
        )
        self.assertTrue(
            all(
                item["event_type"] in {"tool_outcome", "benchmark"}
                for item in events["events"]
            )
        )
        self.assertTrue(
            all(item["event_status"] == "inventory_only" for item in events["events"])
        )
        self.assertTrue(all(item["success"] is False for item in events["events"]))
        self.assertTrue(all(item["verified"] is False for item in events["events"]))
        self.assertTrue(
            all(item["regression_passed"] is False for item in events["events"])
        )
        self.assertTrue(
            all(item["safety_passed"] is False for item in events["events"])
        )
        self.assertTrue(all(item["evidence_refs"] == [] for item in events["events"]))
        encoded = json.dumps(events)
        self.assertIn("benchmarks/america_gov/sandbox.py", encoded)
        self.assertIn("benchmark_inventory", encoded)
        self.assertNotIn('"promote": true', encoded)


if __name__ == "__main__":
    unittest.main()
