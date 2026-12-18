import unittest
from pathlib import Path


class BuddyUnifiedAutonomyWorkflowTests(unittest.TestCase):
    def test_python_setup_uses_supported_inputs_and_unique_targets(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (
            root / ".github" / "workflows" / "buddy-unified-autonomy-runtime.yml"
        ).read_text(encoding="utf-8")
        self.assertIn("uses: actions/setup-python@v7", workflow)
        self.assertNotIn("cache: false", workflow)
        self.assertEqual(workflow.count("buddy/runtime/proactive_scheduler.py"), 1)
        self.assertEqual(workflow.count("tests.test_buddy_autonomy_runtime"), 1)
