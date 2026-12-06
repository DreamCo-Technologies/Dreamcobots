"""Local SQLite telemetry ledger for immutable Buddy execution receipts."""
from __future__ import annotations

from contextlib import closing
from dataclasses import asdict
import json
from pathlib import Path
import sqlite3
from typing import Any

from buddy.runtime.revolutionary_division import verify_receipt_hash


class BuddyEvidenceLedger:
    def __init__(self, db_path: str | Path = "artifacts/telemetry/buddy_evidence.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=15)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS execution_receipts (
                    receipt_sha256 TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL,
                    division_number INTEGER NOT NULL,
                    division_id TEXT NOT NULL,
                    division_name TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('VERIFIED','DEGRADED','BLOCKED','FAILED')),
                    verification_scope TEXT NOT NULL DEFAULT 'STRUCTURAL_ONLY',
                    quality_score REAL NOT NULL CHECK(quality_score >= 0 AND quality_score <= 1),
                    latency_ms REAL NOT NULL CHECK(latency_ms >= 0),
                    target_repo TEXT,
                    dispatch_status TEXT NOT NULL DEFAULT 'NOT_REQUESTED',
                    request_json TEXT NOT NULL DEFAULT '{}',
                    deliverable_json TEXT NOT NULL,
                    critique_json TEXT NOT NULL,
                    timestamp_utc TEXT NOT NULL
                )
            """)
            columns = {row[1] for row in conn.execute("PRAGMA table_info(execution_receipts)")}
            if "verification_scope" not in columns:
                conn.execute("ALTER TABLE execution_receipts ADD COLUMN verification_scope TEXT NOT NULL DEFAULT 'STRUCTURAL_ONLY'")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_receipts_division_quality ON execution_receipts(division_id, quality_score)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_receipts_task ON execution_receipts(task_id)")

    def record_receipt(self, receipt: Any, *, target_repo: str | None = None,
                       dispatch_status: str = "NOT_REQUESTED",
                       request: dict[str, Any] | None = None) -> None:
        data = asdict(receipt) if hasattr(receipt, "__dataclass_fields__") else dict(receipt)
        required = ("receipt_sha256", "task_id", "division_number", "division_id", "division_name",
                    "status", "verification_scope", "quality_score", "latency_ms", "deliverable", "critique_notes", "timestamp_utc")
        missing = [key for key in required if key not in data]
        if missing:
            raise ValueError(f"receipt missing required fields: {missing}")
        if len(str(data["receipt_sha256"])) != 64:
            raise ValueError("receipt_sha256 must be a 64-character SHA-256 digest")
        if not verify_receipt_hash(data):
            raise ValueError("receipt SHA-256 does not match its canonical payload")
        with closing(self._connect()) as conn, conn:
            conn.execute("""
                INSERT INTO execution_receipts (
                    receipt_sha256, task_id, division_number, division_id, division_name,
                    status, verification_scope, quality_score, latency_ms, target_repo, dispatch_status,
                    request_json, deliverable_json, critique_json, timestamp_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data["receipt_sha256"], data["task_id"], data["division_number"], data["division_id"],
                data["division_name"], data["status"], data["verification_scope"], data["quality_score"], data["latency_ms"],
                target_repo, dispatch_status,
                json.dumps(request or {}, sort_keys=True), json.dumps(data["deliverable"], sort_keys=True),
                json.dumps(data["critique_notes"], sort_keys=True), data["timestamp_utc"],
            ))

    def fetch_weak_trajectories(self, min_score: float = 0.90, limit: int = 50) -> list[dict[str, Any]]:
        if not 0 <= min_score <= 1 or limit < 1:
            raise ValueError("min_score must be in [0,1] and limit must be positive")
        with closing(self._connect()) as conn, conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT * FROM execution_receipts
                WHERE quality_score < ? OR status != 'VERIFIED' OR verification_scope != 'DOMAIN_VERIFIED'
                ORDER BY timestamp_utc DESC LIMIT ?
            """, (min_score, limit)).fetchall()
            return [dict(row) for row in rows]
