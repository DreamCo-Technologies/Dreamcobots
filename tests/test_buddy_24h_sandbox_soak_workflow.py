import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class Buddy24hSandboxSoakWorkflowTests(unittest.TestCase):
    def test_sandbox_soak_uses_cache_without_api_run_listing(self):
        workflow_path = ROOT / ".github/workflows/buddy-24h-sandbox-soak.yml"
        workflow = workflow_path.read_text(encoding="utf-8")
        self.assertIn("actions/cache/restore@v4", workflow)
        self.assertIn("actions/cache/save@v4", workflow)
        self.assertIn("buddy-24h-soak-${{ github.run_id }}", workflow)
        self.assertNotIn(
            "gh run list --workflow buddy-24h-sandbox-soak.yml", workflow
        )
        self.assertIn("cancel-in-progress: false", workflow)
