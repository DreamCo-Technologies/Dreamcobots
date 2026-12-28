"""Append-only, tenant-scoped Buddy GPS event ledger.

Receipts are hash-chained per tenant. This is tamper-evident application telemetry,
not a substitute for a signed external audit log or financial ledger.
"""
from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class BuddyGPSLedger:
    def __init__(self, db_path: str | Path = "data/buddy_gps.sqlite") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS gps_hustle_events (
                    event_id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    timestamp_utc TEXT NOT NULL,
                    hustle_domain TEXT NOT NULL,
                    deal_id TEXT NOT NULL,
                    market_region TEXT,
                    stage TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    upfront_cash_required REAL NOT NULL DEFAULT 0,
                    projected_profit REAL NOT NULL DEFAULT 0,
                    realized_profit REAL NOT NULL DEFAULT 0,
                    approval_status TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    previous_receipt_hash TEXT NOT NULL,
                    receipt_hash TEXT NOT NULL,
                    UNIQUE (tenant_id, receipt_hash)
                )
            """)
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_gps_tenant_user "
                "ON gps_hustle_events (tenant_id, user_id, timestamp_utc)"
            )

    @staticmethod
    def _number(value: float, field: str) -> float:
        number = float(value)
        if not math.isfinite(number):
            raise ValueError(f"{field} must be a finite number")
        return number

    def log_event(
        self,
        *,
        tenant_id: str,
        user_id: str,
        hustle_domain: str,
        deal_id: str,
        stage: str,
        actor: str,
        upfront_cash_required: float = 0.0,
        projected_profit: float = 0.0,
        realized_profit: float = 0.0,
        market_region: str = "",
        approval_status: str = "AUTO_LOGGED",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        required = {
            "tenant_id": tenant_id, "user_id": user_id, "hustle_domain": hustle_domain,
            "deal_id": deal_id, "stage": stage, "actor": actor, "approval_status": approval_status,
        }
        if any(not isinstance(value, str) or not value.strip() for value in required.values()):
            raise ValueError("tenant, user, domain, deal, stage, actor and approval status are required")
        cash = self._number(upfront_cash_required, "upfront_cash_required")
        projected = self._number(projected_profit, "projected_profit")
        realized = self._number(realized_profit, "realized_profit")
        if cash < 0:
            raise ValueError("upfront_cash_required cannot be negative")
        safe_metadata = metadata or {}
        metadata_json = json.dumps(safe_metadata, sort_keys=True, separators=(",", ":"), allow_nan=False)
        timestamp = datetime.now(timezone.utc).isoformat()
        event_id = str(uuid.uuid4())

        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            previous = conn.execute(
                "SELECT receipt_hash FROM gps_hustle_events "
                "WHERE tenant_id = ? ORDER BY rowid DESC LIMIT 1",
                (tenant_id,),
            ).fetchone()
            previous_hash = previous["receipt_hash"] if previous else "GENESIS"
            payload = {
                "event_id": event_id, "tenant_id": tenant_id, "user_id": user_id,
                "timestamp_utc": timestamp, "hustle_domain": hustle_domain, "deal_id": deal_id,
                "market_region": market_region, "stage": stage, "actor": actor,
                "upfront_cash_required": cash, "projected_profit": projected,
                "realized_profit": realized, "approval_status": approval_status,
                "metadata_json": metadata_json, "previous_receipt_hash": previous_hash,
            }
            canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
            receipt_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            conn.execute("""
                INSERT INTO gps_hustle_events (
                    event_id, tenant_id, user_id, timestamp_utc, hustle_domain, deal_id,
                    market_region, stage, actor, upfront_cash_required, projected_profit,
                    realized_profit, approval_status, metadata_json, previous_receipt_hash, receipt_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                event_id, tenant_id, user_id, timestamp, hustle_domain, deal_id, market_region,
                stage, actor, cash, projected, realized, approval_status, metadata_json,
                previous_hash, receipt_hash,
            ))
            conn.commit()

        return {"event_id": event_id, "timestamp_utc": timestamp, "receipt_hash": receipt_hash,
                "previous_receipt_hash": previous_hash, "stage": stage, "deal_id": deal_id}

    def get_summary(self, *, tenant_id: str, user_id: str) -> dict[str, Any]:
        with self._connect() as conn:
            rows = conn.execute("""
                WITH latest AS (
                    SELECT *, ROW_NUMBER() OVER (
                        PARTITION BY tenant_id, user_id, hustle_domain, deal_id
                        ORDER BY timestamp_utc DESC, rowid DESC
                    ) AS position
                    FROM gps_hustle_events
                    WHERE tenant_id = ? AND user_id = ?
                )
                SELECT hustle_domain, COUNT(*) AS tracked_deals,
                       SUM(projected_profit) AS projected_pipeline_usd,
                       SUM(realized_profit) AS realized_profit_usd
                FROM latest WHERE position = 1 GROUP BY hustle_domain ORDER BY hustle_domain
            """, (tenant_id, user_id)).fetchall()
        return {
            "tenant_id": tenant_id,
            "user_id": user_id,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "domains": [{
                "domain": row["hustle_domain"],
                "tracked_deals": row["tracked_deals"],
                "projected_pipeline_usd": round(row["projected_pipeline_usd"] or 0.0, 2),
                "realized_profit_usd": round(row["realized_profit_usd"] or 0.0, 2),
            } for row in rows],
        }
