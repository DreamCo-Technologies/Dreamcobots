"""Tests for the friendly "Help train Buddy" contribution checker."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_contributions as cc


class CheckContributionsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(dir=ROOT / "contributions"))
        self.kind = None

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def check(self, kind, name, content):
        folder = cc.BASE / kind / f"zz-test-{self.tmp.name}"
        folder.mkdir(parents=True, exist_ok=True)
        self.addCleanup(shutil.rmtree, folder, True)
        path = folder / name
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(
                content if isinstance(content, str) else json.dumps(content),
                encoding="utf-8",
            )
        report = cc.Report()
        cc.check_file(report, path)
        return [p for _, p, _ in report.problems], [f for _, _, f in report.problems]

    def example(self, rel):
        return (cc.BASE / rel).read_text(encoding="utf-8")

    # Every example must pass, so beginners can copy them safely.
    def test_examples_pass(self):
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools/check_contributions.py"),
                "--include-examples",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("6 contribution file(s)", result.stdout)

    def test_examples_are_skipped_by_default(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools/check_contributions.py")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_division_list_prints(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools/check_contributions.py"), "--divisions"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(result.stdout.splitlines()), 65)

    def test_good_lesson_copy_passes(self):
        problems, _ = self.check(
            "lessons", "my-lesson.json", self.example("lessons/_example.json")
        )
        self.assertEqual(problems, [])

    def test_lesson_missing_field_gets_plain_fix(self):
        item = json.loads(self.example("lessons/_example.json"))
        del item["assessment"]
        problems, fixes = self.check("lessons", "bad.json", item)
        self.assertTrue(any("assessment" in p for p in problems))
        self.assertTrue(all(f for f in fixes))

    def test_lesson_cannot_switch_training_on(self):
        item = json.loads(self.example("lessons/_example.json"))
        item["rights"]["training_allowed"] = True
        problems, fixes = self.check("lessons", "bad.json", item)
        self.assertTrue(any("training" in p for p in problems))
        self.assertTrue(any("maintainer" in f for f in fixes))

    def test_broken_json_is_explained(self):
        problems, _ = self.check("jobs", "bad.json", '{"job_id": "x",')
        self.assertTrue(problems and "not valid JSON" in problems[0])

    def test_rating_out_of_range(self):
        row = json.loads(self.example("rated-examples/_example.jsonl").splitlines()[0])
        row["rating"] = 9
        problems, _ = self.check("rated-examples", "r.jsonl", json.dumps(row))
        self.assertTrue(any("rating" in p for p in problems))

    def test_rights_must_be_confirmed(self):
        row = json.loads(self.example("rated-examples/_example.jsonl").splitlines()[0])
        row["rights"]["i_have_the_right_to_share"] = False
        problems, _ = self.check("rated-examples", "r.jsonl", json.dumps(row))
        self.assertTrue(any("confirmed" in p for p in problems))

    def test_unknown_license_rejected(self):
        row = json.loads(self.example("rated-examples/_example.jsonl").splitlines()[0])
        row["rights"]["license"] = "copied-from-a-website"
        problems, _ = self.check("rated-examples", "r.jsonl", json.dumps(row))
        self.assertTrue(any("license" in p for p in problems))

    def test_real_person_voice_or_image_flag_rejected(self):
        item = json.loads(self.example("jobs/_example.json"))
        item["rights"]["contains_real_person_voice_or_image"] = True
        problems, fixes = self.check("jobs", "j.json", item)
        self.assertTrue(any("voice or image" in p for p in problems))
        self.assertTrue(any("Buddy account" in f for f in fixes))

    def test_media_files_rejected(self):
        for name in ("voice.wav", "face.jpg", "clip.mp4"):
            problems, fixes = self.check("lessons", name, b"\x00\x01")
            self.assertTrue(problems and "can't be added" in problems[0], name)
            self.assertIn("Buddy account", fixes[0])

    def test_secret_detected(self):
        row = json.loads(self.example("eval-sets/_example.jsonl").splitlines()[0])
        row["prompt"] = "use sk_live_" + "a" * 24
        problems, fixes = self.check("eval-sets", "e.jsonl", json.dumps(row))
        self.assertTrue(any("Stripe key" in p for p in problems))
        self.assertTrue(any("change that key" in f for f in fixes))

    def test_personal_email_detected_but_example_domain_allowed(self):
        row = json.loads(self.example("eval-sets/_example.jsonl").splitlines()[0])
        row["prompt"] = "write to jane.doe@gmail.com"
        problems, _ = self.check("eval-sets", "e.jsonl", json.dumps(row))
        self.assertTrue(any("email" in p for p in problems))
        row["prompt"] = "write to name@example.com"
        problems, _ = self.check("eval-sets", "e2.jsonl", json.dumps(row))
        self.assertEqual(problems, [])

    def test_duplicate_eval_ids(self):
        line = self.example("eval-sets/_example.jsonl").splitlines()[0]
        problems, _ = self.check("eval-sets", "e.jsonl", line + "\n" + line)
        self.assertTrue(any("used twice" in p for p in problems))

    def test_eval_needs_expected_or_criteria(self):
        row = json.loads(self.example("eval-sets/_example.jsonl").splitlines()[0])
        del row["expected"]
        problems, _ = self.check("eval-sets", "e.jsonl", json.dumps(row))
        self.assertTrue(any("expected" in p for p in problems))

    def test_job_needs_steps_and_approval_list(self):
        item = json.loads(self.example("jobs/_example.json"))
        item["steps"] = ["one"]
        del item["needs_approval_for"]
        problems, _ = self.check("jobs", "j.json", item)
        self.assertTrue(any("2 steps" in p for p in problems))
        self.assertTrue(any("needs_approval_for" in p for p in problems))

    def test_arena_entrypoint_must_exist(self):
        item = json.loads(self.example("arena/_example-submission/submission.json"))
        item["entrypoint"] = "missing.py"
        problems, _ = self.check("arena", "submission.json", item)
        self.assertTrue(any("entrypoint" in p for p in problems))

    def test_wrong_folder_and_extension(self):
        problems, _ = self.check("lessons", "notes.txt", "hello")
        self.assertTrue(problems and "doesn't belong" in problems[0])

    def test_big_file_rejected(self):
        problems, _ = self.check("eval-sets", "big.jsonl", "x" * (cc.MAX_BYTES + 1))
        self.assertTrue(problems and "512 KB" in problems[0])


if __name__ == "__main__":
    unittest.main()


class NoSecretEchoTest(unittest.TestCase):
    def test_a_found_key_is_never_printed(self):
        fake = "sk_" + "live_" + "A1b2C3d4E5f6G7h8I9j0"
        folder = ROOT / "contributions" / "lessons"
        path = folder / "zz-no-echo-test.json"
        try:
            path.write_text(json.dumps({"note": fake}), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(ROOT / "tools/check_contributions.py"), str(path)],
                capture_output=True,
                text=True,
                check=False,
            )
        finally:
            path.unlink(missing_ok=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Stripe key", result.stdout)
        self.assertNotIn(fake, result.stdout + result.stderr)
