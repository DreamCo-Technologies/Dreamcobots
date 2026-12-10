"""Provenance-gated training queue — winners are NOT auto-trusted training data."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


class TrainingQueue:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _init(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS arena_training_queue (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    enqueued_at TEXT NOT NULL,
                    challenge_id TEXT NOT NULL,
                    language TEXT NOT NULL,
                    owner_repo TEXT NOT NULL,
                    source_sha256 TEXT NOT NULL,
                    evidence_sha256 TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    reviewer_note TEXT
                )
                """
            )
            conn.commit()

    def enqueue_pending_review(self, record: Dict[str, Any]) -> None:
        payload = json.dumps(record, ensure_ascii=True, sort_keys=True)
        source_sha = record.get("source_sha256") or hashlib.sha256(
            record.get("winning_code", "").encode("utf-8")
        ).hexdigest()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO arena_training_queue (
                    enqueued_at, challenge_id, language, owner_repo,
                    source_sha256, evidence_sha256, run_id, status, payload_json, reviewer_note
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now(timezone.utc).isoformat(),
                    record["challenge_id"],
                    record["winning_language"],
                    record["owner_repo"],
                    source_sha,
                    record.get("evidence_sha256", ""),
                    record.get("run_id", ""),
                    "PENDING_REVIEW",
                    payload,
                    "Auto-enqueued from arena; not trusted for weight training until human review",
                ),
            )
            conn.commit()

    def list_pending(self, limit: int = 50) -> list:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM arena_training_queue WHERE status = 'PENDING_REVIEW' ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
