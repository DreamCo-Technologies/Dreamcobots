"""Run VC-INDEX-001 against pinned Python, C, Rust, and Swift submissions."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from scripts.language_arena_competition import LanguageArenaEngine
from scripts.run_re_arena_demo import load_challenge_submissions, load_specialist_commits

PROMPT = (
    "Build a deterministic local cosine-similarity top-k indexer for three-dimensional "
    "vectors. Sort descending by similarity and break ties by ascending ID."
)
TEST_INPUT = """3 4
1 0 0
alpha 1 0 0
beta 0 1 0
gamma 0.6 0.8 0
delta -1 0 0
zero 0 0 0
"""
EXPECTED = [
    {"id": "alpha", "score": 1.0},
    {"id": "gamma", "score": 0.6},
    {"id": "beta", "score": 0.0},
    {"id": "zero", "score": 0.0},
]


def validate_vector_json(output: str) -> bool:
    value = json.loads(output.strip())
    if not isinstance(value, list) or len(value) != len(EXPECTED):
        return False
    for actual, expected in zip(value, EXPECTED):
        if actual.get("id") != expected["id"]:
            return False
        if abs(float(actual.get("score")) - expected["score"]) > 1e-6:
            return False
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--submission-root", type=Path, required=True)
    args = parser.parse_args()
    submissions = load_challenge_submissions(args.submission_root, "VC-INDEX-001", EXPECTED)
    commits = load_specialist_commits(args.submission_root)
    results = LanguageArenaEngine().run_competition(
        "VC-INDEX-001", "vibe_coding", PROMPT, submissions,
        TEST_INPUT, validate_vector_json, commits,
    )
    for rank, result in enumerate(results, 1):
        status = "PASS" if result.passed_tests else ("SKIP" if not result.toolchain_available else "FAIL")
        print(f"#{rank} {result.language.upper():6} {status:4} score={result.score:6.3f} "
              f"exec={result.exec_ms:8.3f}ms rss={result.peak_rss_bytes}B "
              f"repo={result.owner_repo}")
    if not all(item.passed_tests for item in results):
        sys.exit(1)
