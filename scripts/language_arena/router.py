"""Route coding tasks to best-performing specialist language from verified evidence."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from scripts.language_arena.engine import LANGUAGE_OWNERS


@dataclass
class RouteDecision:
    track: str
    recommended_language: Optional[str]
    owner_repo: Optional[str]
    evidence_basis: str
    avg_score: float
    pass_rate: float
    sample_size: int
    isolation_note: str


def recommend_language(
    db_path: Path,
    track: str,
    *,
    min_samples: int = 3,
) -> RouteDecision:
    """Prefer languages with highest pass rate then score among non-skip runs."""
    if not db_path.is_file():
        return RouteDecision(
            track=track,
            recommended_language=None,
            owner_repo=None,
            evidence_basis="no_evidence_db",
            avg_score=0.0,
            pass_rate=0.0,
            sample_size=0,
            isolation_note="missing database",
        )

    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT language,
                   COUNT(*) AS n,
                   AVG(CASE WHEN passed_tests = 1 THEN 1.0 ELSE 0.0 END) AS pass_rate,
                   AVG(score) AS avg_score
            FROM language_arena_runs
            WHERE track = ?
              AND (error IS NULL OR error NOT LIKE 'TOOLCHAIN_UNAVAILABLE%')
            GROUP BY language
            """,
            (track,),
        ).fetchall()

    if not rows:
        return RouteDecision(
            track=track,
            recommended_language=None,
            owner_repo=None,
            evidence_basis="no_rows_for_track",
            avg_score=0.0,
            pass_rate=0.0,
            sample_size=0,
            isolation_note="insufficient evidence",
        )

    ranked = sorted(
        rows,
        key=lambda r: (float(r["pass_rate"]), float(r["avg_score"]), int(r["n"])),
        reverse=True,
    )
    best = ranked[0]
    if int(best["n"]) < min_samples:
        return RouteDecision(
            track=track,
            recommended_language=None,
            owner_repo=None,
            evidence_basis=f"insufficient_samples need>={min_samples} got={best['n']}",
            avg_score=float(best["avg_score"] or 0),
            pass_rate=float(best["pass_rate"] or 0),
            sample_size=int(best["n"]),
            isolation_note="awaiting more verified runs",
        )

    lang = str(best["language"])
    return RouteDecision(
        track=track,
        recommended_language=lang,
        owner_repo=LANGUAGE_OWNERS.get(lang),
        evidence_basis="sqlite language_arena_runs aggregate",
        avg_score=float(best["avg_score"] or 0),
        pass_rate=float(best["pass_rate"] or 0),
        sample_size=int(best["n"]),
        isolation_note="see per-run isolation_level column when present",
    )
