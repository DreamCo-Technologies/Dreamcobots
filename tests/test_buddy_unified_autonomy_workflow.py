import re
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
        self.assertEqual(workflow.count("tests.test_buddy_unified_autonomy_runtime"), 1)
        triggers = workflow.split("\njobs:", 1)[0]
        path_blocks = re.findall(r"    paths:\n((?:      - .+\n)+)", triggers)
        self.assertEqual(len(path_blocks), 2)
        for block in path_blocks:
            paths = block.splitlines()
            self.assertEqual(len(paths), len(set(paths)), "duplicate trigger path")
