"""First-Model Race: every language's model must reach the reference answer.

Runs the quick contenders whose toolchain is on this machine, and checks the judge's
helpers and the recorded scoreboard. Slow contenders (Blood, Swift) run in
.github/workflows/first-model-race.yml instead.
"""

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACE = Path(__file__).resolve().parents[1] / "arena" / "first_model_race"
REFERENCE_LOSS = 1.82997914  # Python reference, 2026-12-31


def load_race():
    spec = importlib.util.spec_from_file_location("first_model_race", RACE / "race.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def last_json(text: str) -> dict:
    return json.loads(text.strip().splitlines()[-1])


class FirstModelRaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.race = load_race()

    def test_every_contender_has_a_model_file(self):
        for name, (_, rel, _, _) in self.race.CONTENDERS.items():
            with self.subTest(language=name):
                self.assertTrue((RACE / "contenders" / rel).is_file())

    def test_corpus_is_32_symbols(self):
        data = (RACE / "data" / "corpus.bin").read_bytes()
        self.assertEqual(len(data), 150_000)
        self.assertLess(max(data), 32)

    def test_lines_of_code_skips_comments_and_blank_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "m.c"
            src.write_text("// note\n\nint x;\n/* a */\nint y;\n")
            self.assertEqual(self.race.lines_of_code(src), 2)

    def test_recorded_scoreboard_has_one_correct_answer(self):
        board = json.loads(
            (RACE / "results-2026-12-31-linux" / "scoreboard.json").read_text()
        )
        ran = [r for r in board["contenders"] if r.get("status") == "ran"]
        self.assertGreaterEqual(len(ran), 6)
        for row in ran:
            with self.subTest(language=row["language"]):
                self.assertTrue(row["correct"])
                self.assertAlmostEqual(row["holdout_loss"], REFERENCE_LOSS, places=6)

    def test_routing_keeps_every_language(self):
        routing = json.loads(
            (RACE / "results-2026-12-31-linux" / "buddy_routing.json").read_text()
        )
        ranked = set(routing["ranked"]["speed"]) | set(routing["not_yet_measured"])
        self.assertEqual(ranked, set(self.race.CONTENDERS))

    def run_contender(self, build, run):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "model"
            if build:
                subprocess.run(
                    [str(a).format(out=out) for a in build],
                    check=True,
                    capture_output=True,
                    timeout=300,
                )
            done = subprocess.run(
                [str(a).format(out=out) for a in run],
                check=True,
                capture_output=True,
                text=True,
                timeout=300,
            )
            return last_json(done.stdout)

    def test_c_model_matches_the_reference(self):
        if shutil.which("gcc") is None:
            return
        src = RACE / "contenders" / "c" / "model.c"
        result = self.run_contender(
            ["gcc", "-O2", "-o", "{out}", src, "-lm"],
            ["{out}", RACE / "data" / "corpus.bin"],
        )
        self.assertAlmostEqual(result["holdout_loss"], REFERENCE_LOSS, places=6)
        self.assertEqual(result["steps"], 8436)

    def test_python_model_matches_the_reference(self):
        if importlib.util.find_spec("numpy") is None:
            return
        result = self.run_contender(
            None,
            [
                sys.executable,
                RACE / "contenders" / "python" / "model.py",
                RACE / "data" / "corpus.bin",
            ],
        )
        self.assertAlmostEqual(result["holdout_loss"], REFERENCE_LOSS, places=6)

    def test_javascript_model_matches_the_reference(self):
        if shutil.which("node") is None:
            return
        result = self.run_contender(
            None,
            [
                "node",
                RACE / "contenders" / "javascript" / "model.mjs",
                RACE / "data" / "corpus.bin",
            ],
        )
        self.assertAlmostEqual(result["holdout_loss"], REFERENCE_LOSS, places=6)


if __name__ == "__main__":
    unittest.main()
