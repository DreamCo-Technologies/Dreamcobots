"""Offline-first alert sink. OFFLINE_MODE guarantees no outbound request is attempted."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def record_alert(
    bot_id: str, division: str, operation: str, attempts: int, error: Exception,
    *, dead_letter_path: str | Path = "logs/alerts_offline.jsonl",
) -> dict[str, Any]:
    event = {
        "schema": "dreamco.offline_alert.v1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "bot_id": str(bot_id),
        "division": str(division),
        "operation": str(operation),
        "attempts": int(attempts),
        "error": f"{type(error).__name__}: {error}"[:1000],
        "delivered_remote": False,
        "offline_mode": os.getenv("OFFLINE_MODE", "0").strip().lower() in {"1", "true", "yes", "on"},
    }
    # This module intentionally never sends webhooks. Online delivery belongs to
    # a separately enabled adapter; offline runs must be provably network-free.
    target = Path(dead_letter_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event, sort_keys=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    return event
