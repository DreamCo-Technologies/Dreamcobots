from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "buddy-learning-proof.yml"


class BuddyLearningWorkflowContractTests(unittest.TestCase):
    def test_learning_regressions_are_required_not_best_effort(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertNotIn("continue-on-error", workflow)
        self.assertIn("Run required Buddy learning regression suite", workflow)
        self.assertIn("python3 -m pytest -q", workflow)

    def test_workflow_runs_the_full_learning_regression_set(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        for test_path in (
            "tests/test_buddy_learning_evidence.py",
            "tests/test_benchmark_learning_progress.py",
            "tests/test_learning_history.py",
            "tests/test_mastery_decision.py",
        ):
            with self.subTest(test_path=test_path):
                self.assertIn(test_path, workflow)


if __name__ == "__main__":
    unittest.main()
