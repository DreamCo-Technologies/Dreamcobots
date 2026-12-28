"""Build a privacy-safe Command Center projection from arena SQLite evidence."""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any


def build_leaderboard(db_path: Path) -> dict[str, Any]:
    if not db_path.is_file():
        return {
            "schema": "dreamco.language_arena_leaderboard.v1",
            "status": "not_available",
            "message": "No arena evidence database has been generated yet.",
            "summary": {"challenge_count": 0, "passing_submissions": 0},
            "challenges": [],
        }
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        tables = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "language_arena_runs" not in tables:
            raise ValueError("Evidence database is missing language_arena_runs")
        elo_available = "language_arena_elo" in tables
        query = """
            SELECT r.*,
                   ROW_NUMBER() OVER (
                     PARTITION BY r.challenge_id, r.environment, r.language
                     ORDER BY r.recorded_at DESC, r.id DESC
                   ) AS row_rank
            FROM language_arena_runs AS r
        """
        rows = [dict(row) for row in conn.execute(f"SELECT * FROM ({query}) WHERE row_rank=1")]
        ratings = {}
        if elo_available:
            for row in conn.execute(
                "SELECT challenge_id, environment, language, rating, games FROM language_arena_elo"
            ):
                ratings[(row["challenge_id"], row["environment"], row["language"])] = {
                    "rating": row["rating"], "games": row["games"]
                }

    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault((row["challenge_id"], row["environment"]), []).append(row)
    challenges = []
    passing = 0
    for (challenge_id, environment), contenders in sorted(groups.items()):
        entries = []
        for row in contenders:
            legacy = row["environment"] == "legacy_unverified" or not row.get("source_sha256")
            if legacy:
                status = "legacy_unverified"
            elif row["passed_tests"]:
                status = "pass"
                passing += 1
            elif not row["toolchain_available"]:
                status = "skip"
            else:
                status = "fail"
            rating = ratings.get((challenge_id, environment, row["language"]))
            entries.append({
                "language": row["language"],
                "owner_repo": row["owner_repo"],
                "status": status,
                "score": None if legacy else row["score"],
                "elo_rating": rating["rating"] if rating else None,
                "elo_games": rating["games"] if rating else 0,
                "compile_ms": row["compile_ms"],
                "exec_ms": row["exec_ms"],
                "peak_rss_bytes": row.get("peak_rss_bytes_value"),
                "peak_rss_status": row.get("peak_rss_status", "UNAVAILABLE"),
                "artifact_bytes": row["artifact_bytes"],
                "source_sha256": row["source_sha256"],
                "test_input_sha256": row["test_input_sha256"],
                "source_commit": row.get("source_commit", ""),
                "recorded_at": row["recorded_at"],
                "error": row["error"],
            })
        entries.sort(key=lambda item: (item["status"] == "pass", item["elo_rating"] or 0, item["score"]), reverse=True)
        challenges.append({
            "challenge_id": challenge_id,
            "environment": environment,
            "comparison_scope": "same challenge and same environment only",
            "contenders": entries,
        })
    return {
        "schema": "dreamco.language_arena_leaderboard.v1",
        "status": "evidence_available" if challenges else "not_available",
        "message": "Latest recorded results only; compare ratings within the same challenge and environment.",
        "summary": {
            "challenge_count": len(challenges),
            "passing_submissions": passing,
            "contender_records": sum(len(item["contenders"]) for item in challenges),
        },
        "challenges": challenges,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("artifacts/telemetry/buddy_evidence.db"))
    parser.add_argument("--output", type=Path, default=Path("website/data/language-arena-leaderboard.json"))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    payload = build_leaderboard(args.db)
    if not args.check:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "summary": payload["summary"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
