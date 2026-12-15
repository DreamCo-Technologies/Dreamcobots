"""Shared deterministic export helpers for DreamCo Bootcamp authored content."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.build_dreamco_curriculum import SOURCE, build


def compiled() -> dict[str, Any]:
    return build(json.loads(SOURCE.read_text(encoding="utf-8")))


def export(kind: str, rows: list[dict[str, Any]], output: Path) -> None:
    payload = {
        "schema": f"dreamco.bootcamp.{kind}.v1",
        "owner": "DreamCo Technologies",
        "source": "config/dreamco-proprietary-education-curriculum.json",
        "authorship_status": "first_party_candidate_pending_rights_review",
        "summary": {"record_count": len(rows), "approved_for_publication": False, "training_permission_granted": False},
        "items": rows,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
