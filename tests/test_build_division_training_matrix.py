"""Regression tests for invoking the division training planner from a clean checkout."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
import unittest


class TrainingMatrixEntryPointTests(unittest.TestCase):
    def test_help_runs_without_private_data_or_training_side_effects(self) -> None:
        root = Path(__file__).resolve().parents[1]
        script = root / "tools" / "build_division_training_matrix.py"
        result = subprocess.run(
            [sys.executable, str(script), "--help"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertIn("--manifest", result.stdout)
        self.assertIn("--data-root", result.stdout)
        self.assertIn("--registry", result.stdout)
        self.assertIn("--out", result.stdout)


if __name__ == "__main__":
    unittest.main()
