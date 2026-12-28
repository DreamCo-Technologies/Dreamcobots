"""Focused tests for BuddyEvidenceLedger persistence and schema migration."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from buddy.runtime.revolutionary_division import MissionRequest, RevolutionaryDivisionBase
from buddy.telemetry.evidence_ledger import BuddyEvidenceLedger


class LedgerFixtureDivision(RevolutionaryDivisionBase):
    division_number = 1
    division_id = "1_dream_finance"
    division_name = "DreamFinance"

    def synthesize_deliverable(self, req, plan):
        return {
            "artifacts": [{"kind": "fixture", "task_id": req.task_id}],
            "verification_checks": {"fixture_schema_valid": True},
        }


def test_evidence_ledger_persists_structural_only_scope(tmp_path: Path):
    receipt = LedgerFixtureDivision().run_mission(
        MissionRequest(
            "ledger-scope-001",
            "Create a deterministic fixture",
            granted_permissions=("read:workspace", "execute:sandbox"),
        )
    )
    db = tmp_path / "evidence.db"
    ledger = BuddyEvidenceLedger(db)
    ledger.record_receipt(receipt)
    with sqlite3.connect(db) as connection:
        row = connection.execute(
            "SELECT status, verification_scope FROM execution_receipts WHERE task_id = ?",
            ("ledger-scope-001",),
        ).fetchone()
    assert row == ("VERIFIED", "STRUCTURAL_ONLY")
    weak = ledger.fetch_weak_trajectories()
    assert len(weak) == 1
    assert weak[0]["verification_scope"] == "STRUCTURAL_ONLY"


def test_evidence_ledger_migrates_legacy_schema_fail_closed(tmp_path: Path):
    db = tmp_path / "legacy.db"
    with sqlite3.connect(db) as connection:
        connection.execute("""
            CREATE TABLE execution_receipts (
                receipt_sha256 TEXT PRIMARY KEY,
                task_id TEXT NOT NULL,
                division_number INTEGER NOT NULL,
                division_id TEXT NOT NULL,
                division_name TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('VERIFIED','DEGRADED','BLOCKED','FAILED')),
                quality_score REAL NOT NULL,
                latency_ms REAL NOT NULL,
                target_repo TEXT,
                dispatch_status TEXT NOT NULL DEFAULT 'NOT_REQUESTED',
                request_json TEXT NOT NULL DEFAULT '{}',
                deliverable_json TEXT NOT NULL,
                critique_json TEXT NOT NULL,
                timestamp_utc TEXT NOT NULL
            )
        """)
    BuddyEvidenceLedger(db)
    with sqlite3.connect(db) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(execution_receipts)")}
    assert "verification_scope" in columns
