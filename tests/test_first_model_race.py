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
        data = (RACE / "data" / "corpus.symbols").read_bytes()
        self.assertEqual(len(data), 150_000)
        self.assertLess(max(data), 32)

    def test_lines_of_code_skips_comments_and_blank_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "m.c"
            src.write_text("// note\n\nint x;\n/* a */\nint y;\n")
            self.assertEqual(self.race.lines_of_code(src), 2)

    def test_recorded_scoreboard_has_one_correct_answer(self):
        board = json.loads(
            (RACE / "results-2027-01-01-linux" / "scoreboard.json").read_text()
        )
        ran = [r for r in board["contenders"] if r.get("status") == "ran"]
        self.assertGreaterEqual(len(ran), 6)
        for row in ran:
            with self.subTest(language=row["language"]):
                self.assertTrue(row["correct"])
                self.assertAlmostEqual(row["holdout_loss"], REFERENCE_LOSS, places=6)
                for loss in row["holdout_loss_all"]:
                    self.assertAlmostEqual(loss, REFERENCE_LOSS, places=6)
                self.assertEqual(row["memory_method"], "memwrap")

    def test_routing_keeps_every_language(self):
        routing = json.loads(
            (RACE / "results-2027-01-01-linux" / "buddy_routing.json").read_text()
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
            ["{out}", RACE / "data" / "corpus.symbols"],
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
                RACE / "data" / "corpus.symbols",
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
                RACE / "data" / "corpus.symbols",
            ],
        )
        self.assertAlmostEqual(result["holdout_loss"], REFERENCE_LOSS, places=6)


if __name__ == "__main__":
    unittest.main()


FAKE = """
import json, pathlib, sys
if not pathlib.Path(sys.argv[1]).exists():
    sys.exit(2)
count = pathlib.Path(sys.argv[2])
n = int(count.read_text()) if count.exists() else 0
count.write_text(str(n + 1))
MODE = {mode!r}
if MODE == "crash":
    sys.exit(3)
loss = {ref} if (MODE == "good" or n > 0) else 9.9
print(json.dumps({{"holdout_loss": loss, "train_ms": 1.0}}))
"""


class JudgeReviewFixTests(unittest.TestCase):
    """The judge stops hung runs, checks every run, and fails on broken contenders."""

    @classmethod
    def setUpClass(cls):
        cls.race = load_race()

    def run_judge(self, modes, runs):
        race = load_race()
        tmp = Path(tempfile.mkdtemp())
        contenders = {}
        for name, mode in modes.items():
            script = tmp / f"{name}.py"
            script.write_text(FAKE.format(mode=mode, ref=REFERENCE_LOSS))
            contenders[name] = (
                sys.executable,
                f"../../../{script}",
                None,
                [sys.executable, str(script), "{data}", str(tmp / f"{name}.count")],
            )
        race.CONTENDERS = contenders
        race.REFERENCE = "python"
        race.lines_of_code = lambda path: 1
        argv = ["race.py", "--runs", str(runs), "--out", str(tmp / "out")]
        old = sys.argv
        sys.argv = argv
        try:
            with self.assertRaises(SystemExit) as done:
                race.main()
        finally:
            sys.argv = old
        board = json.loads((tmp / "out" / "scoreboard.json").read_text())
        rows = {r["language"]: r for r in board["contenders"]}
        shutil.rmtree(tmp, ignore_errors=True)
        return done.exception.code, rows

    def test_a_hung_run_is_stopped(self):
        import time

        start = time.monotonic()
        rc, _, _, _, _, timed_out = self.race.peak_mb(
            [sys.executable, "-c", "import time; time.sleep(60)"], 0.5
        )
        self.assertTrue(timed_out)
        self.assertIsNone(rc)
        self.assertLess(time.monotonic() - start, 20)

    def test_corpus_text_follows_the_binary(self):
        race = load_race()
        tmp = Path(tempfile.mkdtemp())
        race.DATA, race.TEXT = tmp / "corpus.symbols", tmp / "corpus.txt"
        race.DATA.write_bytes(bytes([1, 2, 3]))
        race.TEXT.write_bytes(b"stale")
        race.refresh_text()
        self.assertEqual(race.TEXT.read_bytes(), b"ABC")
        shutil.rmtree(tmp, ignore_errors=True)

    def test_memory_wrapper_removes_the_judge_floor(self):
        tmp = tempfile.mkdtemp()
        wrap = self.race.build_memwrap(tmp)
        has_cc = any(shutil.which(c) for c in ("cc", "clang", "gcc"))
        if not has_cc:
            # Without a compiler the judge falls back to measuring directly.
            self.assertIsNone(wrap)
            rc, _, _, _, _, _ = self.race.peak_mb([sys.executable, "-c", "pass"], 30)
            self.assertEqual(rc, 0)
        else:
            self.assertIsNotNone(wrap)
            cmd = [sys.executable, "-c", "pass"]
            rc, _, _, _, _, _ = self.race.peak_mb(cmd, 30, wrap)
            self.assertEqual(rc, 0)
            _, _, _, direct, _, _ = self.race.peak_mb(["true"], 30)
            _, _, _, wrapped, _, _ = self.race.peak_mb(["true"], 30, wrap)
            self.assertLess(wrapped, direct)
        shutil.rmtree(tmp, ignore_errors=True)

    def test_every_run_must_match_the_reference(self):
        code, rows = self.run_judge({"python": "good", "flaky": "first_wrong"}, 2)
        self.assertEqual(rows["flaky"]["status"], "wrong answer")
        self.assertEqual(code, 1)

    def test_a_crashing_contender_fails_the_race(self):
        code, rows = self.run_judge({"python": "good", "broken": "crash"}, 1)
        self.assertEqual(rows["broken"]["status"], "crashed")
        self.assertEqual(code, 1)

    def test_one_run_leaves_repeatability_unmeasured(self):
        code, rows = self.run_judge({"python": "good"}, 1)
        self.assertEqual(code, 0)
        self.assertIsNone(rows["python"]["same_answer_every_run"])
        self.assertTrue(rows["python"]["bad_input_handled"])
