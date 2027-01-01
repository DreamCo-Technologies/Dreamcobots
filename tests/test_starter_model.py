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
        for course_id in ids:
            self.assertIn(f"          - {course_id}\n", workflow)
        health = next(c for c in courses if c["id"] == "domain-dreamhealth")
        self.assertTrue(health["limit"].startswith("Research and simulation only"))


if __name__ == "__main__":
    unittest.main()
