"""Blood lab: the answer keys, the test runner and the speed bench must be right.

These check the lab itself, with no Blood compiler: a wrong answer key or a runner that
calls a failure a pass would blame Blood for our mistake. The full Blood run is
.github/workflows/blood-lab.yml.
"""

import subprocess
import sys
import unittest
from pathlib import Path

LAB = Path(__file__).resolve().parents[1] / "arena" / "blood_lab"


def run(script: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(LAB / script)],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )


class BloodLabTests(unittest.TestCase):
    def test_every_ai_answer_key_is_confirmed_in_python(self):
        done = run("check_answers.py")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("18 of 18 AI answer keys confirmed", done.stdout)

    def test_runner_gives_the_right_verdict_for_every_outcome(self):
        done = run("selftest.py")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("20 of 20 runner checks passed", done.stdout)

    def test_matmul_bench_in_python_gives_the_shared_answer(self):
        done = run("bench/matmul.py")
        self.assertEqual(done.returncode, 0, done.stderr)
        answer, nanoseconds = done.stdout.split()
        self.assertEqual(answer, "24575040")
        self.assertGreater(int(nanoseconds), 0)

    def test_every_test_file_states_what_it_checks(self):
        files = sorted(LAB.glob("tests/*/*.blood"))
        self.assertEqual(len(files), 48)
        for path in files:
            head = path.read_text().splitlines()[:2]
            with self.subTest(test=path.name):
                self.assertTrue(head[0].startswith("// SAYS: "))
                self.assertTrue(head[1].startswith("// CLAIM: "))


if __name__ == "__main__":
    unittest.main()
