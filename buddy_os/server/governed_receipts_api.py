"""Read-only API for signed, exact-main governed execution evidence."""
from __future__ import annotations

import json
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Query

from buddy.orchestrator.master_frontier_engine import verify_execution_receipt


governed_receipts_router = APIRouter()
DEFAULT_DB_PATH = Path("artifacts/telemetry/buddy_evidence.db")
REPOSITORY = "DreamCo-Technologies/Dreamcobots"


def _parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def read_governed_receipts(
    db_path: str | Path,
    *,
    expected_main_sha: str,
    receipt_key: bytes,
    limit: int = 25,
    ttl_seconds: int = 900,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Return receipts and a fail-closed health verdict; never infer health from absence."""
    safe_limit = max(1, min(int(limit), 100))
    current_time = now or datetime.now(timezone.utc)
    effective_ttl = ttl_seconds if isinstance(ttl_seconds, int) and 0 <= ttl_seconds <= 86400 else 0
    sha_configured = bool(re.fullmatch(r"[0-9a-f]{40}", expected_main_sha or ""))
    key_configured = isinstance(receipt_key, bytes) and len(receipt_key) >= 32
    db = Path(db_path)
    rows: list[dict[str, Any]] = []
    table_available = False
    if db.is_file():
        try:
            with sqlite3.connect(db) as connection:
                connection.row_factory = sqlite3.Row
                exists = connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='governed_execution_receipts'"
                ).fetchone()
                if exists:
                    table_available = True
                    rows = [dict(row) for row in connection.execute(
                        """SELECT run_id, commit_sha, capability_id, inputs_hash, outputs_hash,
                                  verification_hash, status, latency_ms, exit_status,
                                  receipt_sha256, receipt_signature, receipt_json, created_at
                           FROM governed_execution_receipts
                           ORDER BY created_at DESC LIMIT ?""",
                        (safe_limit,),
                    ).fetchall()]
        except sqlite3.Error:
            table_available = False
            rows = []

    receipts = []
    for row in rows:
        try:
            parsed = json.loads(row["receipt_json"])
            receipt = parsed if isinstance(parsed, dict) else {}
            row_bindings_match = all(receipt.get(field) == row.get(field) for field in (
                "run_id", "commit_sha", "capability_id", "inputs_hash", "outputs_hash",
                "verification_hash", "status", "latency_ms", "exit_status",
                "receipt_sha256", "receipt_signature", "created_at",
            ))
            integrity_valid = (
                isinstance(parsed, dict)
                and row_bindings_match
                and key_configured
                and verify_execution_receipt(receipt, receipt_key)
            )
            created = _parse_timestamp(receipt.get("created_at"))
            age_seconds = (current_time - created).total_seconds() if created else None
            fresh = (
                age_seconds is not None and age_seconds >= 0
                and 0 < effective_ttl <= 86400 and age_seconds <= effective_ttl
            )
            commit_matches = sha_configured and receipt.get("commit_sha") == expected_main_sha
            verified = (
                integrity_valid and fresh and commit_matches
                and receipt.get("status") == "VERIFIED"
                and receipt.get("exit_status") == 0
            )
            receipts.append({
                "run_id": row["run_id"],
                "capability_id": row["capability_id"],
                "commit_sha": row["commit_sha"],
                "status": row["status"],
                "latency_ms": row["latency_ms"],
                "exit_status": row["exit_status"],
                "receipt_sha256": row["receipt_sha256"],
                "signature_valid": bool(integrity_valid),
                "fresh": bool(fresh),
                "current_main_match": bool(commit_matches),
                "certified_for_current_main": bool(verified),
                "age_seconds": round(age_seconds, 3) if age_seconds is not None else None,
            })
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            receipts.append({
                "run_id": row.get("run_id"),
                "capability_id": row.get("capability_id"),
                "commit_sha": row.get("commit_sha"),
                "status": "INVALID",
                "signature_valid": False,
                "fresh": False,
                "current_main_match": False,
                "certified_for_current_main": False,
                "age_seconds": None,
            })

    fresh_verified = any(item["certified_for_current_main"] for item in receipts)
    evidence = [
        {
            "check_name": "governed_execution_receipt",
            "run_id": item["run_id"],
            "commit_sha": item["commit_sha"],
            "conclusion": "success",
            "url": f"https://github.com/{REPOSITORY}/commit/{item['commit_sha']}",
        }
        for item in receipts if item["certified_for_current_main"]
    ]
    if fresh_verified:
        health_status = "HEALTHY"
    elif not rows or not table_available:
        health_status = "UNKNOWN"
    else:
        health_status = "DEGRADED"

    return {
        "schema": "dreamco.repository_health.v1" if sha_configured else "dreamco.governed_receipt_health_unconfigured.v1",
        "repository": REPOSITORY,
        "commit_sha": expected_main_sha if sha_configured else None,
        "generated_at": current_time.isoformat(),
        "status": health_status,
        "checks": {
            "current_main_sha_configured": sha_configured,
            "receipt_hmac_key_configured": key_configured,
            "receipt_table_available": table_available,
            "fresh_verified_receipt_for_current_main": fresh_verified,
        },
        "evidence": evidence,
        "freshness_ttl_seconds": effective_ttl,
        "receipt_count": len(receipts),
        "receipts": receipts,
        "green_badge_allowed": bool(health_status == "HEALTHY" and sha_configured and key_configured),
    }


@governed_receipts_router.get("/api/governed-receipts")
def get_governed_receipts(limit: int = Query(default=25, ge=1, le=100)) -> dict[str, Any]:
    expected_sha = os.getenv("DREAMCO_CURRENT_MAIN_SHA", "")
    key = os.getenv("DREAMCO_EXECUTION_RECEIPT_HMAC_KEY", "").encode()
    try:
        ttl = int(os.getenv("DREAMCO_GOVERNED_RECEIPT_TTL_SECONDS", "900"))
    except ValueError:
        ttl = 0
    db_path = Path(os.getenv("DREAMCO_BUDDY_EVIDENCE_DB", str(DEFAULT_DB_PATH)))
    return read_governed_receipts(
        db_path, expected_main_sha=expected_sha, receipt_key=key,
        limit=limit, ttl_seconds=ttl,
    )
