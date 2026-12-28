import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGE_DIR = ROOT / "stages/05_model_foundry"
sys.path.insert(0, str(STAGE_DIR))

import generate_self_play_rollouts as rollouts


class SelfPlayRolloutValidationTests(unittest.TestCase):
    def test_extracts_exactly_one_python_block(self):
        response = "Answer:\n\n\x60\x60\x60python\nprint('ok')\n\x60\x60\x60"
        self.assertEqual(rollouts.python_block(response), "print('ok')\n")

    def test_rejects_multiple_or_missing_python_blocks(self):
        with self.assertRaisesRegex(ValueError, "exactly one"):
            rollouts.python_block("\x60\x60\x60python\npass\n\x60\x60\x60\n\x60\x60\x60python\npass\n\x60\x60\x60")
        with self.assertRaisesRegex(ValueError, "exactly one"):
            rollouts.python_block("no code block")

    def test_rejects_oversized_candidate(self):
        with self.assertRaisesRegex(ValueError, "128 KB"):
            rollouts.python_block("\x60\x60\x60python\n" + ("x = 1\n" * 27000) + "\x60\x60\x60")

    def test_requires_owner_authored_non_placeholder_pytest_suite(self):
        valid = "from solution import solve\ndef test_solve():\n    assert solve() == 1\n"
        rollouts.validate_tests(valid)
        with self.assertRaisesRegex(ValueError, "placeholder"):
            rollouts.validate_tests("# placeholder\nfrom solution import solve\ndef test_x(): pass")
        with self.assertRaisesRegex(ValueError, "import the generated solution"):
            rollouts.validate_tests("def test_x():\n    assert True\n")


if __name__ == "__main__":
    unittest.main()
