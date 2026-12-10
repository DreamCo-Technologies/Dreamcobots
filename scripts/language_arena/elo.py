"""Elo ratings from arena head-to-head outcomes (correctness-first)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple


@dataclass
class EloState:
    ratings: Dict[str, float]

    def __init__(self, languages: Iterable[str], initial: float = 1500.0) -> None:
        self.ratings = {lang: initial for lang in languages}


def expected_score(rating_a: float, rating_b: float) -> float:
    return 1.0 / (1.0 + 10 ** ((rating_b - rating_a) / 400.0))


def update_pair(state: EloState, winner: str, loser: str, k: float = 24.0) -> None:
    if winner not in state.ratings or loser not in state.ratings:
        return
    ra, rb = state.ratings[winner], state.ratings[loser]
    ea, eb = expected_score(ra, rb), expected_score(rb, ra)
    state.ratings[winner] = ra + k * (1.0 - ea)
    state.ratings[loser] = rb + k * (0.0 - eb)


def apply_leaderboard(state: EloState, ordered_langs: List[str], passed: Dict[str, bool]) -> None:
    """Pairwise updates: every passer beats every non-passer; among passers, higher rank wins."""
    for i, a in enumerate(ordered_langs):
        for b in ordered_langs[i + 1 :]:
            a_pass, b_pass = passed.get(a, False), passed.get(b, False)
            if a_pass and not b_pass:
                update_pair(state, a, b)
            elif b_pass and not a_pass:
                update_pair(state, b, a)
            elif a_pass and b_pass:
                # ordered_langs is best-first among results
                update_pair(state, a, b)
