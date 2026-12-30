import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "universal_model_router.py"


class UniversalModelRouterTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_lists_multiple_families(self):
        result = self.run_cli("--list-families")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = json.loads(result.stdout)
        self.assertGreaterEqual(len(rows), 10)
        self.assertIn("causal_llm", {row["id"] for row in rows})

    def test_existing_causal_runner_is_plan_only(self):
        result = self.run_cli("--family", "causal_llm")
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertEqual(plan["status"], "plan_ready")
        self.assertEqual(plan["execution"], "not_started")
        self.assertFalse(plan["truth_boundary"]["weights_updated"])

    def test_unimplemented_family_fails_closed(self):
        result = self.run_cli("--family", "vision")
        self.assertEqual(result.returncode, 2)
        plan = json.loads(result.stdout)
        self.assertEqual(plan["status"], "blocked")
        self.assertIsNone(plan["training_entrypoint"])
        self.assertFalse(plan["truth_boundary"]["training_started"])

    def test_unknown_family_fails_closed(self):
        result = self.run_cli("--family", "unknown_future_architecture")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["reason"], "unknown_family")


if __name__ == "__main__":
    unittest.main()
