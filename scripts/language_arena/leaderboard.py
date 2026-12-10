"""Export arena leaderboard JSON and static HTML panel for Command Center."""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from scripts.language_arena.engine import ArenaResult


def write_leaderboard(
    path: Path,
    results: List[ArenaResult],
    elo: Dict[str, float],
    suite_run_id: str,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    by_challenge: Dict[str, list] = defaultdict(list)
    for r in results:
        by_challenge[r.challenge_id].append(asdict(r))

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "suite_run_id": suite_run_id,
        "lifecycle_stage": "repository-tested",
        "production_ready": False,
        "weight_training": False,
        "elo": {k: round(v, 2) for k, v in elo.items()},
        "challenges": by_challenge,
        "note": "Skipped toolchains are not passes. Isolation host_ulimit is not a full sandbox.",
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    html_path = path.with_suffix(".html")
    rows = []
    for lang, rating in sorted(elo.items(), key=lambda kv: kv[1], reverse=True):
        rows.append(f"<tr><td>{lang}</td><td>{rating:.1f}</td></tr>")
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>DreamCo Language Arena</title>
<style>body{{font-family:system-ui;margin:2rem}}table{{border-collapse:collapse}}td,th{{border:1px solid #ccc;padding:.4rem .8rem}}</style>
</head><body>
<h1>4-Language Arena Leaderboard</h1>
<p>Suite run <code>{suite_run_id}</code> · Not production-certified · Not weight-trained</p>
<table><thead><tr><th>Language</th><th>Elo</th></tr></thead><tbody>
{''.join(rows)}
</tbody></table>
<p>Full JSON: <code>{path.name}</code></p>
</body></html>
"""
    html_path.write_text(html, encoding="utf-8")
