"""Refresh only manually reviewed free-resource records.

Provider price/eligibility terms are never inferred from a successful HTTP
response. terms_reviewed_at must be updated by an authorized human reviewer.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path

from services.opportunity_engine.free_resource_scout import (
    evaluate_free_resource,
    resolve_official_endpoint,
    resource_feed_sections,
)

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(
    os.environ.get(
        "MONEY_OS_FREE_RESOURCES_CONFIG",
        ROOT / "money_os/config/free_resources.reviewed.json",
    )
)
DATA_DIR = Path(os.environ.get("MONEY_OS_PERSISTENT_DATA_DIR", ROOT / "money_os/data"))
STORE = DATA_DIR / "free_resources.json"


def refresh(now: datetime | None = None) -> dict:
    current = now or datetime.now(UTC)
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    records = source.get("resources", []) if isinstance(source, dict) else []
    visible, quarantined = [], []
    for record in records:
        if not isinstance(record, dict):
            continue
        resolved = resolve_official_endpoint(record, now=current)
        evaluated = evaluate_free_resource(
            resolved, user_eligibility_tags=record.get("eligibility", []), now=current
        )
        if evaluated.get("visible"):
            visible.append(evaluated)
        else:
            quarantined.append(
                {
                    "resource_id": record.get("resource_id"),
                    "title": record.get("title"),
                    "hide_reasons": evaluated.get("hide_reasons", []),
                    "last_checked_at": evaluated.get("last_checked_at"),
                }
            )
    payload = {
        "schema": "dreamco.money_os.free_resources.v1",
        "refreshed_at": current.isoformat().replace("+00:00", "Z"),
        "resource_count": len(visible),
        "resources": visible,
        "quarantined": quarantined,
        "sections": resource_feed_sections(visible),
    }
    STORE.parent.mkdir(parents=True, exist_ok=True)
    temp = STORE.with_suffix(".json." + str(os.getpid()) + ".tmp")
    temp.write_text(
        json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    os.replace(temp, STORE)
    return {
        "resource_count": len(visible),
        "quarantined_count": len(quarantined),
        "refreshed_at": payload["refreshed_at"],
    }


if __name__ == "__main__":
    print(json.dumps(refresh(), separators=(",", ":")))
