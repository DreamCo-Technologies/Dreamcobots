"""Unit tests for arena ranking, Elo, router, and RE-BIN validator."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.language_arena.challenges import build_challenges
from scripts.language_arena.elo import EloState, apply_leaderboard
from scripts.language_arena.engine import ArenaResult, LanguageArenaEngine
from scripts.language_arena.router import recommend_language
from scripts.language_arena.training_queue import TrainingQueue


class ArenaUnitTests(unittest.TestCase):
    def test_ten_challenges(self):
        ch = build_challenges()
        self.assertEqual(len(ch), 10)
        ids = {c.challenge_id for c in ch}
        self.assertIn("RE-BIN-001", ids)
        self.assertIn("VIBE-SUM-RANGE", ids)

    def test_correctness_ranks_above_speed(self):
        engine = LanguageArenaEngine(db_path=":memory:")
        # rank_results does not need DB
        slow_pass = ArenaResult(
            "x", "vibe_coding", "python", "r", True, True, 0, 500, 0, 0, 60,
            "e", "s", "run", "none", "", "{}", "v1", "ref",
        )
        fast_fail = ArenaResult(
            "x", "vibe_coding", "c", "r", True, False, 0, 1, 0, 0, 10,
            "e", "s", "run", "none", "", "{}", "v1", "ref", error="fail",
        )
        ranked = engine.rank_results([fast_fail, slow_pass])
        self.assertTrue(ranked[0].passed_tests)
        self.assertEqual(ranked[0].language, "python")

    def test_elo_passer_beats_failer(self):
        st = EloState(["python", "c"])
        apply_leaderboard(st, ["python", "c"], {"python": True, "c": False})
        self.assertGreater(st.ratings["python"], st.ratings["c"])

    def test_training_queue_pending(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "e.db"
            q = TrainingQueue(db)
            q.enqueue_pending_review(
                {
                    "challenge_id": "RE-BIN-001",
                    "winning_language": "python",
                    "owner_repo": "DreamCo-Technologies/Dreamcobots",
                    "evidence_sha256": "abc",
                    "run_id": "r1",
                    "winning_code": "print(1)\n",
                }
            )
            pending = q.list_pending()
            self.assertEqual(len(pending), 1)
            self.assertEqual(pending[0]["status"], "PENDING_REVIEW")

    def test_re_bin_python_reference(self):
        ch = next(c for c in build_challenges() if c.challenge_id == "RE-BIN-001")
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "arena.db"
            engine = LanguageArenaEngine(db_path=str(db))
            res = engine.evaluate_submission(
                ch.challenge_id,
                ch.track,
                "python",
                ch.reference["python"],
                ch.test_input,
                ch.validator,
                repetitions=1,
            )
            self.assertTrue(res.passed_tests, res.error)


if __name__ == "__main__":
    unittest.main()
