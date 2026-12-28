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


    def record_media_provenance_receipt(self, receipt: dict, *, signature_verifier) -> str:
        """Append a KMS-verified media receipt without inventing execution metrics.

        This receipt family is intentionally separate from division execution
        receipts and the four-domain production certification gate.
        """
        import hashlib
        import hmac
        import re

        required = (
            "receipt_id", "tenant_id", "creator_buddy_uid", "media_type", "title",
            "commit_sha", "job_id", "renderer_id", "model_id", "output_sha256",
            "duration_sec", "runtime_metrics", "rights_decision_ids", "moderation_receipt_id",
            "timestamp_utc", "clearances", "kms_key_id", "kms_key_version",
            "signature_algorithm", "signing_context", "provenance_signature",
        )
        if not isinstance(receipt, dict) or any(key not in receipt for key in required):
            raise ValueError("Media provenance receipt is missing required fields.")
        if not re.fullmatch(r"[0-9a-f]{64}", str(receipt["output_sha256"])):
            raise ValueError("Media provenance output SHA-256 is invalid.")
        if not receipt["receipt_id"] or not receipt["creator_buddy_uid"] or not receipt["kms_key_id"]:
            raise ValueError("Media provenance identity and KMS key ID are required.")
        if receipt["media_type"] not in {"movie", "music"} or not isinstance(receipt["duration_sec"], (int, float)) or receipt["duration_sec"] <= 0:
            raise ValueError("Media provenance type or measured duration is invalid.")
        if not isinstance(receipt["timestamp_utc"], str) or not receipt["timestamp_utc"].endswith("+00:00"):
            raise ValueError("Media provenance timestamp must be UTC ISO-8601.")
        if not callable(signature_verifier):
            raise ValueError("A KMS/HSM signature verifier is required.")
        payload = {key: value for key, value in receipt.items()
                   if key not in {"provenance_signature", "evidence_receipt_id"}}
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                               ensure_ascii=False).encode("utf-8")
        digest = hashlib.sha256(canonical).digest()
        if not signature_verifier(digest, str(receipt["provenance_signature"])):
            raise ValueError("Media provenance KMS signature verification failed.")
        receipt_sha256 = hashlib.sha256(
            canonical + str(receipt["provenance_signature"]).encode("ascii")
        ).hexdigest()
        with closing(self._connect()) as conn, conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS media_provenance_receipts (
                    receipt_id TEXT PRIMARY KEY,
                    receipt_sha256 TEXT NOT NULL UNIQUE,
                    kms_key_id TEXT NOT NULL,
                    creator_buddy_uid TEXT NOT NULL,
                    media_type TEXT NOT NULL,
                    output_sha256 TEXT NOT NULL,
                    timestamp_utc TEXT NOT NULL,
                    tenant_id TEXT NOT NULL DEFAULT '',
                    commit_sha TEXT NOT NULL DEFAULT '',
                    job_id TEXT NOT NULL DEFAULT '',
                    renderer_id TEXT NOT NULL DEFAULT '',
                    model_id TEXT NOT NULL DEFAULT '',
                    moderation_receipt_id TEXT NOT NULL DEFAULT '',
                    receipt_json TEXT NOT NULL
                )
            """)
            columns = {row[1] for row in conn.execute("PRAGMA table_info(media_provenance_receipts)")}
            if "timestamp_utc" not in columns:
                conn.execute("ALTER TABLE media_provenance_receipts ADD COLUMN timestamp_utc TEXT NOT NULL DEFAULT ''")
            provenance_columns = {row[1] for row in conn.execute("PRAGMA table_info(media_provenance_receipts)")}
            provenance_migrations = {
                "tenant_id": "TEXT NOT NULL DEFAULT ''",
                "commit_sha": "TEXT NOT NULL DEFAULT ''",
                "job_id": "TEXT NOT NULL DEFAULT ''",
                "renderer_id": "TEXT NOT NULL DEFAULT ''",
                "model_id": "TEXT NOT NULL DEFAULT ''",
                "moderation_receipt_id": "TEXT NOT NULL DEFAULT ''",
            }
            for column, definition in provenance_migrations.items():
                if column not in provenance_columns:
                    conn.execute(f"ALTER TABLE media_provenance_receipts ADD COLUMN {column} {definition}")
            conn.execute("""
                INSERT OR IGNORE INTO media_provenance_receipts
                (receipt_id, receipt_sha256, kms_key_id, creator_buddy_uid,
                 media_type, output_sha256, timestamp_utc, tenant_id, commit_sha,
                 job_id, renderer_id, model_id, moderation_receipt_id, receipt_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                receipt["receipt_id"], receipt_sha256, receipt["kms_key_id"],
                receipt["creator_buddy_uid"], receipt["media_type"], receipt["output_sha256"],
                receipt["timestamp_utc"], receipt["tenant_id"], receipt["commit_sha"],
                receipt["job_id"], receipt["renderer_id"], receipt["model_id"],
                receipt["moderation_receipt_id"], json.dumps(receipt, sort_keys=True),
            ))
            existing = conn.execute(
                "SELECT receipt_sha256 FROM media_provenance_receipts WHERE receipt_id=?",
                (receipt["receipt_id"],),
            ).fetchone()
            if existing is None or existing[0] != receipt_sha256:
                raise ValueError("Media provenance receipt ID was replayed with different content.")
        return receipt_sha256

    def fetch_media_provenance_receipts(self, creator_buddy_uid: str,
                                        limit: int = 100) -> list[dict[str, Any]]:
        """Return only receipts owned by the requested authenticated creator."""
        if not creator_buddy_uid or not 1 <= limit <= 1000:
            raise ValueError("Creator ID and a limit between 1 and 1000 are required.")
        with closing(self._connect()) as conn, conn:
            conn.row_factory = sqlite3.Row
            try:
                rows = conn.execute(
                    """SELECT receipt_id, receipt_sha256, kms_key_id, creator_buddy_uid,
                              media_type, output_sha256, timestamp_utc, tenant_id, commit_sha,
                              job_id, renderer_id, model_id, moderation_receipt_id, receipt_json
                       FROM media_provenance_receipts
                       WHERE creator_buddy_uid=? ORDER BY rowid DESC LIMIT ?""",
                    (creator_buddy_uid, limit),
                ).fetchall()
            except sqlite3.OperationalError:
                return []
            return [dict(row) for row in rows]
