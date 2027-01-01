"""The example arena submission beginners copy must run and give the right answer."""

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "contributions" / "arena" / "_example-submission" / "main.py"


class ExampleSubmissionTests(unittest.TestCase):
    def run_example(self, text: str) -> str:
        result = subprocess.run(
            [sys.executable, str(EXAMPLE)],
            input=text,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def test_counts_lines(self):
        self.assertEqual(self.run_example("a\nb\nc\n"), "3")

    def test_empty_input_counts_zero(self):
        self.assertEqual(self.run_example(""), "0")


if __name__ == "__main__":
    unittest.main()
