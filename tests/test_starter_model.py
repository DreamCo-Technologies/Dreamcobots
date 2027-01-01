import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools/starter_model"))

import build_corpus
import rights
from train_tester import METHODS, TinyLM, fast_encode, windows

from buddy.learning.byte_bpe_trainer import encode, train_byte_bpe


class StarterModelTests(unittest.TestCase):
    def test_fast_encoder_matches_the_canonical_tokenizer(self):
        text = (
            "aaaa banana. Change a flat tire safely, then check the spare. café".encode()
            * 20
        )
        tokenizer = train_byte_bpe([text], 300)
        ids = {h: i for i, h in enumerate(tokenizer["vocab_hex"])}
        expected = [ids[h] for h in encode(text.decode(), tokenizer)]
        self.assertEqual(fast_encode(text, tokenizer["merges"]).tolist(), expected)

    def test_every_method_learns_and_checkpoints_resume_exactly(self):
        rng = np.random.default_rng(0)
        ids = np.tile(np.arange(20), 400) + (rng.random(8000) < 0.02)
        X, Y = windows(ids.astype(np.int64), 6)
        for method in METHODS:
            with self.subTest(method=method):
                model = TinyLM(32, dim=8, hidden=32, seed=1)
                before = model.loss(X[:500], Y[:500])
                for step in range(150):
                    idx = rng.integers(0, len(Y), 64)
                    model.step(X[idx], Y[idx], method, 1e-2)
                after = model.loss(X[:500], Y[:500])
                self.assertLess(after, before * 0.6)
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "m.npz"
                    model.save(path, {"method": method, "steps_total": 150})
                    copy = TinyLM(32, dim=8, hidden=32, seed=99)
                    self.assertEqual(copy.load(path)["steps_total"], 150)
                    self.assertAlmostEqual(
                        copy.loss(X[:500], Y[:500]), after, places=10
                    )
                    self.assertEqual(copy.t, model.t)

    def test_holdout_split_is_stable_and_separate(self):
        self.assertEqual(
            build_corpus.is_holdout("docs/A.md"), build_corpus.is_holdout("docs/A.md")
        )
        paths = [f"docs/file-{i}.md" for i in range(400)]
        share = sum(build_corpus.is_holdout(p) for p in paths) / len(paths)
        self.assertTrue(0.04 < share < 0.18, share)

    def test_secret_like_text_is_refused(self):
        self.assertTrue(build_corpus.SECRET.search("key = sk_live_abcdef"))
        self.assertTrue(
            build_corpus.SECRET.search("-----BEGIN RSA " + "PRIVATE KEY-----")
        )
        self.assertFalse(build_corpus.SECRET.search("Loosen the lug nuts half a turn."))

    def test_training_waits_for_the_owners_approval(self):
        registry = json.loads((ROOT / "data/training/source_registry.json").read_text())
        source = registry["sources"]["dreamco-first-party-2026-12-31"]
        self.assertIn("docs/**/*.md", source["paths"])
        if source["status"] != "APPROVED_PROPRIETARY":
            with self.assertRaises(rights.RightsError):
                rights.approval()
            with self.assertRaises(rights.RightsError):
                build_corpus.build(1000, Path(tempfile.mkdtemp()))

    def test_every_bot_has_its_own_course_and_run_button(self):
        courses = json.loads((ROOT / "config/bot-training-courses.json").read_text())[
            "courses"
        ]
        ids = [c["id"] for c in courses]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(sum(c["kind"] == "masterbot" for c in courses), 65)
        self.assertGreaterEqual(sum(c["kind"] == "domain" for c in courses), 55)
        workflow = (ROOT / ".github/workflows/bot-course-run.yml").read_text()
        for c in courses:
            if c["kind"] in {"masterbot", "domain"}:
                self.assertIn(f"          - {c['id']}\n", workflow)
            else:
                # The starter and media models train through their own runner, named in the course.
                self.assertTrue((ROOT / c["runner"]).exists(), c["id"])
        health = next(c for c in courses if c["id"] == "domain-dreamhealth")
        self.assertTrue(health["limit"].startswith("Research and simulation only"))


    def test_every_course_has_its_own_benchmark(self):
        courses = json.loads((ROOT / "config/bot-training-courses.json").read_text())["courses"]
        kinds = {c["kind"] for c in courses}
        self.assertTrue({"masterbot", "domain", "media", "starter"} <= kinds)
        for c in courses:
            self.assertTrue(c["benchmark"]["runnable_now"] or c["benchmark"]["planned"], c["id"])
        health = next(c for c in courses if c["id"] == "domain-dreamhealth")
        self.assertEqual(len(health["benchmark"]["specialty_tracks"]), 24)
        for media in (c for c in courses if c["kind"] == "media"):
            self.assertFalse(media["ready_to_run"])
            self.assertIn("Consent gate cannot be bypassed", media["benchmark"]["planned"])

    def test_benchmark_steps_are_never_trained_on(self):
        import courses as course_tool
        jobs = {j["id"]: j for j in json.loads((ROOT / "website/data/division-jobs.json").read_text())["sims"]}
        starter_sources = [p for ps in build_corpus.SOURCES.values() for p in ps]
        self.assertNotIn("website/data/division-jobs.json", starter_sources)
        course = json.loads((ROOT / "config/bot-training-courses.json").read_text())["courses"]
        food = next(c for c in course if c["id"] == "domain-dreamfood")
        job = jobs[food["practice_job"]]
        practice, held = course_tool.job_split(job)
        self.assertTrue(held and practice)
        chunks = []
        for step in practice:
            chunks.append(step["do"])
        for step in held:
            self.assertNotIn(step["do"], chunks)

    def test_choice_scoring_prefers_text_the_model_learned(self):
        import courses as course_tool
        text = ("Wash your hands with soap. " * 60).encode()
        tokenizer = train_byte_bpe([text], 280)
        ids = fast_encode(text, tokenizer["merges"]).astype(np.int64)
        X, Y = windows(ids, 6)
        model = TinyLM(tokenizer["vocab_size"], dim=8, hidden=32, seed=3)
        rng = np.random.default_rng(0)
        for _ in range(300):
            idx = rng.integers(0, len(Y), 64)
            model.step(X[idx], Y[idx], "next_token", 1e-2)
        good = course_tool.sequence_score(model, tokenizer["merges"], "Wash your hands ", "with soap.")
        bad = course_tool.sequence_score(model, tokenizer["merges"], "Wash your hands ", "qzx vvv.")
        self.assertGreater(good, bad)

    def test_every_bot_studies_human_college_subjects(self):
        courses = json.loads((ROOT / "config/bot-training-courses.json").read_text())["courses"]
        for c in (c for c in courses if c["kind"] in {"masterbot", "domain"}):
            ids = [s["id"] for s in c["human_college"]["subjects"]]
            self.assertGreaterEqual(len(ids), 3, c["id"])
            self.assertIn("ethics_and_governance", ids)
        sources = {p["id"]: p["rights"] for p in json.loads((ROOT / "config/human-college-sources.json").read_text())["publishers"]}
        self.assertEqual(sources["mit-ocw"], "study_only")
        self.assertEqual(sources["openstax"], "study_only")
        self.assertEqual(sources["course-platforms"], "blocked")

    def test_fetcher_only_takes_approved_commercial_titles(self):
        import fetch_college_titles as fetcher
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / "book.html"
            book.write_text("<html><body><h1>Supply and demand</h1><p>Prices rise when demand grows.</p><script>x()</script></body></html>")
            out = "data/human_college/_test_book.txt"
            titles = Path(tmp) / "titles.json"
            titles.write_text(json.dumps({"titles": [
                {"id": "ok", "url": book.as_uri(), "license": "CC-BY-4.0", "owner_approved": True, "path": out, "subject": "economics"},
                {"id": "nc", "url": book.as_uri(), "license": "CC-BY-NC-SA-4.0", "owner_approved": True, "path": out, "subject": "economics"},
                {"id": "unapproved", "url": book.as_uri(), "license": "CC-BY-4.0", "owner_approved": False, "path": out, "subject": "economics"},
                {"id": "escape", "url": book.as_uri(), "license": "CC-BY-4.0", "owner_approved": True, "path": "../outside.txt", "subject": "economics"},
                {"id": "wrong-hash", "url": book.as_uri(), "license": "CC-BY-4.0", "owner_approved": True, "path": out, "sha256": "0" * 64, "subject": "economics"},
            ]}))
            try:
                results = {r["id"]: r["result"] for r in fetcher.fetch(titles)}
                saved = (ROOT / out).read_text()
            finally:
                (ROOT / out).unlink(missing_ok=True)
        self.assertEqual(results["ok"], "saved")
        self.assertIn("Prices rise when demand grows.", saved)
        self.assertNotIn("x()", saved)
        self.assertIn("doesn't allow commercial training", results["nc"])
        self.assertIn("not approved", results["unapproved"])
        self.assertIn("refused", results["escape"])
        self.assertIn("sha256", results["wrong-hash"])


    def test_college_titles_need_their_own_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            titles = Path(tmp) / "t.json"
            titles.write_text(json.dumps({"titles": [{"path": "data/human_college/x.txt", "owner_approved": True, "license": "CC-BY-NC-SA-4.0"}]}))
            with self.assertRaises(rights.RightsError):
                rights.approved_college_titles(["data/human_college/x.txt"], titles)
            with self.assertRaises(rights.RightsError):
                rights.approved_college_titles(["data/human_college/unlisted.txt"], titles)
            self.assertEqual(rights.approved_college_titles([], titles), [])


if __name__ == "__main__":
    unittest.main()
