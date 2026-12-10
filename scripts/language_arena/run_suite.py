#!/usr/bin/env python3
"""Run full 10-challenge arena suite with Elo, regressions, training queue, leaderboard."""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts.language_arena.challenges import build_challenges
from scripts.language_arena.elo import EloState, apply_leaderboard
from scripts.language_arena.engine import LanguageArenaEngine
from scripts.language_arena.leaderboard import write_leaderboard
from scripts.language_arena.repair import try_repair
from scripts.language_arena.router import recommend_language
from scripts.language_arena.submissions_loader import load_submissions
from scripts.language_arena.training_queue import TrainingQueue


def main() -> int:
    parser = argparse.ArgumentParser(description="DreamCo 4-language arena suite")
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--challenge", action="append", default=None)
    parser.add_argument("--db", default="artifacts/telemetry/buddy_evidence.db")
    parser.add_argument("--out", default="artifacts/telemetry/language_arena_leaderboard.json")
    parser.add_argument("--repair-attempts", type=int, default=1)
    args = parser.parse_args()

    engine = LanguageArenaEngine(db_path=args.db)
    queue = TrainingQueue(Path(args.db))
    elo = EloState(["python", "c", "rust", "swift"])
    challenges = build_challenges()
    if args.challenge:
        want = set(args.challenge)
        challenges = [c for c in challenges if c.challenge_id in want]

    suite_run_id = str(uuid.uuid4())
    all_results = []
    exit_code = 0

    for ch in challenges:
        loaded = load_submissions(ch.challenge_id, ch.reference, _ROOT)
        submissions = {lang: ls.source_code for lang, ls in loaded.items()}
        origins = {lang: ls.origin for lang, ls in loaded.items()}

        results = []
        for lang, code in submissions.items():
            res = engine.evaluate_submission(
                ch.challenge_id,
                ch.track,
                lang,
                code,
                ch.test_input,
                ch.validator,
                submission_origin=origins[lang],
                repetitions=args.repetitions,
                run_id=suite_run_id,
            )
            if not res.passed_tests and not (res.error or "").startswith("TOOLCHAIN_UNAVAILABLE"):
                for attempt in range(args.repair_attempts):
                    repaired = try_repair(lang, code, res.error or "")
                    if not repaired:
                        break
                    code = repaired
                    res = engine.evaluate_submission(
                        ch.challenge_id,
                        ch.track,
                        lang,
                        code,
                        ch.test_input,
                        ch.validator,
                        submission_origin=f"repair_attempt_{attempt+1}",
                        repetitions=args.repetitions,
                        run_id=suite_run_id,
                    )
                    if res.passed_tests:
                        break
            reg = engine.detect_regressions(ch.challenge_id, lang, res.passed_tests)
            if reg:
                print(reg)
                exit_code = 1
            results.append(res)

        ranked = engine.rank_results(results)
        apply_leaderboard(
            elo,
            [r.language for r in ranked],
            {r.language: r.passed_tests for r in ranked},
        )
        all_results.extend(ranked)

        print(f"\n=== {ch.challenge_id} ({ch.track}) ===")
        for i, r in enumerate(ranked, 1):
            flag = "PASS" if r.passed_tests else ("SKIP" if (r.error or "").startswith("TOOLCHAIN") else "FAIL")
            print(
                f"  #{i} {r.language:<7} {flag:<4} score={r.score:<6} "
                f"mean={r.exec_ms_mean}ms isol={r.isolation_level} origin={r.submission_origin}"
            )

        winner = next((r for r in ranked if r.passed_tests), None)
        if winner:
            queue.enqueue_pending_review(
                {
                    "challenge_id": ch.challenge_id,
                    "track": ch.track,
                    "winning_language": winner.language,
                    "owner_repo": winner.owner_repo,
                    "score": winner.score,
                    "evidence_sha256": winner.evidence_sha256,
                    "source_sha256": winner.source_sha256,
                    "run_id": suite_run_id,
                    "winning_code": submissions[winner.language],
                    "training_status": "PENDING_REVIEW_NOT_TRUSTED",
                }
            )

    write_leaderboard(Path(args.out), all_results, elo.ratings, suite_run_id)
    print("\nElo:", json.dumps({k: round(v, 1) for k, v in elo.ratings.items()}))
    for track in ("vibe_coding", "reverse_engineering"):
        d = recommend_language(Path(args.db), track, min_samples=1)
        print(
            f"Route[{track}]: lang={d.recommended_language} repo={d.owner_repo} "
            f"pass_rate={d.pass_rate:.2f} n={d.sample_size} basis={d.evidence_basis}"
        )

    # Fail only if every attempted (non-skip) result failed for some challenge with attempts
    attempted = [r for r in all_results if not (r.error or "").startswith("TOOLCHAIN_UNAVAILABLE")]
    if attempted and not any(r.passed_tests for r in attempted):
        exit_code = 1
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
