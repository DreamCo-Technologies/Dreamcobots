"""Run VC-INDEX-001 against pinned Python, C, Rust, and Swift submissions."""
from __future__ import annotations

import argparse
import json
import math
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


def build_large_case(count: int = 50_000) -> tuple[str, list[dict[str, float | str]]]:
    """Generate a deterministic 50k-node workload and its independent oracle."""
    query = (0.3, 0.4, 0.5)
    qnorm = math.sqrt(sum(value * value for value in query))
    lines = ["3 10", "0.300000 0.400000 0.500000"]
    scored: list[tuple[str, float]] = []
    for index in range(count):
        identifier = f"node-{index:05d}"
        vector = (
            round(((index * 37) % 2001 - 1000) / 1000.0, 6),
            round(((index * 101 + 7) % 1999 - 999) / 1000.0, 6),
            round(((index * 73 + 13) % 1997 - 998) / 1000.0, 6),
        )
        lines.append(f"{identifier} {vector[0]:.6f} {vector[1]:.6f} {vector[2]:.6f}")
        norm = math.sqrt(sum(value * value for value in vector))
        dot = sum(a * b for a, b in zip(query, vector))
        score = 0.0 if norm == 0.0 else dot / (qnorm * norm)
        scored.append((identifier, score))
    scored.sort(key=lambda item: (-item[1], item[0]))
    expected = [{"id": identifier, "score": round(score, 6)} for identifier, score in scored[:10]]
    return "\n".join(lines) + "\n", expected


def validate_vector_json(
    output: str, expected_rows: list[dict[str, float | str]] = EXPECTED
) -> bool:
    value = json.loads(output.strip())
    if not isinstance(value, list) or len(value) != len(expected_rows):
        return False
    for actual, expected in zip(value, expected_rows):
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
    engine = LanguageArenaEngine()
    small_results = engine.run_competition(
        "VC-INDEX-001", "vibe_coding", PROMPT, submissions,
        TEST_INPUT, lambda output: validate_vector_json(output, EXPECTED), commits,
        sandbox_required=False,
    )
    large_input, large_expected = build_large_case()
    results = engine.run_competition(
        "VC-INDEX-001", "vibe_coding", PROMPT + " Scale profile: 50,000 nodes.",
        submissions, large_input,
        lambda output: validate_vector_json(output, large_expected), commits,
        sandbox_required=False,
    )
    for rank, result in enumerate(results, 1):
        status = "PASS" if result.passed_tests else ("SKIP" if not result.toolchain_available else "FAIL")
        print(f"50K #{rank} {result.language.upper():6} {status:4} score={result.score:6.3f} "
              f"exec={result.exec_ms:8.3f}ms rss={result.peak_rss_bytes}B "
              f"repo={result.owner_repo}")
    if not all(item.passed_tests for item in small_results + results):
        sys.exit(1)
