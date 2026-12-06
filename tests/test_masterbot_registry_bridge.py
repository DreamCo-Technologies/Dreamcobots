"""Offline tests for the canonical MasterBot registry bridge and API."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from buddy.fleet_runtime.masterbot_registry import MasterBotRegistryBridge, verify_masterbot_dispatch_receipt
from buddy_os.server import division_registry_api as api


class EmptyExecutor:
    bots: dict[str, dict] = {}

    def manifest(self, slug: str):
        raise KeyError(slug)


def write_registry(root: Path, count: int = 65) -> None:
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "config" / "masterbot-65-registry.json").write_text(
        json.dumps({
            "canonical_count": count,
            "divisions": [{"id": i, "name": f"MasterBot{i:02d}"} for i in range(1, count + 1)],
        }),
        encoding="utf-8",
    )
    (root / "config" / "masterbot-65-mission-contracts.json").write_text(
        json.dumps({"divisions": [
            {"masterbot_id": i, "masterbot_name": f"MasterBot{i:02d}", "status": "MISSION_DEFINED"}
            for i in range(1, count + 1)
        ]}),
        encoding="utf-8",
    )


def test_real_repository_bridge_assesses_canonical_registry_with_existing_fleet_runtime(tmp_path: Path):
    bridge = MasterBotRegistryBridge(db_path=tmp_path / "repository.sqlite")
    snapshot = bridge.assess()
    assert snapshot["canonical_count"] == 65
    assert snapshot["assessed_count"] == 65
    assert snapshot["production_ready_count"] == 0
    assert len({item["division_name"] for item in snapshot["divisions"]}) == 65
    assert all(item["production_ready"] is False for item in snapshot["divisions"])
    assert all(item["runtime_status"] in {
        "NO_VERIFIED_RUNTIME_MAPPING",
        "ROUTE_REVIEW_OR_RUNTIME_GATE_REQUIRED",
        "SANDBOX_DISPATCH_ELIGIBLE",
    } for item in snapshot["divisions"])


def test_assessment_preserves_all_65_identities_and_never_claims_ready(tmp_path: Path):
    write_registry(tmp_path)
    bridge = MasterBotRegistryBridge(repository_root=tmp_path, db_path=tmp_path / "state.sqlite", executor=EmptyExecutor())
    snapshot = bridge.assess()
    assert snapshot["canonical_count"] == 65
    assert snapshot["assessed_count"] == 65
    assert snapshot["production_ready_count"] == 0
    assert [row["lane"] for row in snapshot["divisions"]] == list(range(1, 66))
    assert all(row["production_ready"] is False for row in snapshot["divisions"])
    assert all(row["runtime_status"] == "NO_VERIFIED_RUNTIME_MAPPING" for row in snapshot["divisions"])


def test_status_read_does_not_create_or_mutate_sqlite_database(tmp_path: Path):
    write_registry(tmp_path)
    db = tmp_path / "read-only.sqlite"
    bridge = MasterBotRegistryBridge(repository_root=tmp_path, db_path=db, executor=EmptyExecutor())
    status = bridge.status()
    assert status["synced_count"] == 0
    assert not db.exists()


def test_sync_upserts_65_rows_without_creating_universal_index(tmp_path: Path):
    write_registry(tmp_path)
    db = tmp_path / "state.sqlite"
    bridge = MasterBotRegistryBridge(repository_root=tmp_path, db_path=db, executor=EmptyExecutor())
    result = bridge.sync()
    assert result["persisted_rows"] == 65
    with sqlite3.connect(db) as connection:
        count = connection.execute("SELECT COUNT(*) FROM masterbot_division_registry").fetchone()[0]
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert count == 65
    assert "universal_index" not in tables
    assert bridge.status()["synced_count"] == 65


def test_status_marks_sqlite_snapshot_stale_when_source_fingerprint_changes(tmp_path: Path):
    write_registry(tmp_path)
    db = tmp_path / "state.sqlite"
    bridge = MasterBotRegistryBridge(repository_root=tmp_path, db_path=db, executor=EmptyExecutor())
    bridge.sync()
    missions_path = tmp_path / "config" / "masterbot-65-mission-contracts.json"
    missions = json.loads(missions_path.read_text(encoding="utf-8"))
    missions["revision_note"] = "source changed after sync"
    missions_path.write_text(json.dumps(missions), encoding="utf-8")
    status = bridge.status()
    assert status["synced_count"] == 0
    assert all(item["sqlite_sync_status"] == "STALE" for item in status["divisions"])


def test_invalid_or_duplicate_registry_fails_closed(tmp_path: Path):
    write_registry(tmp_path, count=64)
    bridge = MasterBotRegistryBridge(repository_root=tmp_path, db_path=tmp_path / "state.sqlite", executor=EmptyExecutor())
    with pytest.raises(ValueError, match="exactly 65"):
        bridge.assess()


def test_mission_contract_identity_mismatch_is_not_attached_to_wrong_masterbot(tmp_path: Path):
    write_registry(tmp_path)
    missions_path = tmp_path / "config" / "masterbot-65-mission-contracts.json"
    missions = json.loads(missions_path.read_text(encoding="utf-8"))
    missions["divisions"][0]["masterbot_name"] = "WrongMasterBot"
    missions_path.write_text(json.dumps(missions), encoding="utf-8")
    bridge = MasterBotRegistryBridge(
        repository_root=tmp_path, db_path=tmp_path / "state.sqlite", executor=EmptyExecutor()
    )
    first = bridge.assess()["divisions"][0]
    assert first["mission_status"] == "MISSION_IDENTITY_MISMATCH"
    assert first["mission"] == ""


def test_dispatch_blocks_unmapped_division(tmp_path: Path):
    write_registry(tmp_path)
    bridge = MasterBotRegistryBridge(repository_root=tmp_path, db_path=tmp_path / "state.sqlite", executor=EmptyExecutor())
    with pytest.raises(PermissionError, match="FAIL_CLOSED"):
        bridge.dispatch(lane=1, task_type="smoke_check", parameters={})



def test_attested_sandbox_dispatch_persists_integrity_receipt(tmp_path: Path, monkeypatch):
    write_registry(tmp_path)
    monkeypatch.delenv("DREAMCO_RECEIPT_HMAC_KEY", raising=False)

    class AttestedExecutor:
        bots = {"retail-bot": {}}

        def manifest(self, slug: str):
            return {"engine": "analysis", "run_policy": "allowed"}

        def run(self, slug: str, task: dict, *, stamp: bool = False):
            assert slug == "retail-bot"
            assert stamp is True
            return {
                "status": "ok",
                "mode": "offline_deterministic",
                "live_external_action_taken": False,
                "evidence": {"run_id": "offline-test"},
                "result": {"status": "ok", "summary": "fixture completed"},
            }

    monkeypatch.setattr(
        "buddy.fleet_runtime.routing.resolve_route",
        lambda manifest: {
            "primary_masterbot_id": 1,
            "owner_approval_required": False,
            "github_identity_attestation_required": False,
            "route_status": "attested_test_route",
        },
    )
    db = tmp_path / "dispatch.sqlite"
    bridge = MasterBotRegistryBridge(repository_root=tmp_path, db_path=db, executor=AttestedExecutor())
    result = bridge.dispatch(lane=1, task_type="offline smoke", parameters={"fixture": "test"})
    assert result["status"] == "ok"
    assert result["live_external_action_taken"] is False
    assert len(result["receipt_sha256"]) == 64
    assert result["receipt_signature_status"] == "UNSIGNED"
    with sqlite3.connect(db) as connection:
        row = connection.execute(
            "SELECT receipt_sha256, signature_status, evidence_json FROM masterbot_dispatch_receipts"
        ).fetchone()
    assert row[:2] == (result["receipt_sha256"], "UNSIGNED")
    unsigned_receipt = json.loads(row[2])
    assert verify_masterbot_dispatch_receipt(unsigned_receipt) is True
    unsigned_receipt["status"] = "TAMPERED"
    assert verify_masterbot_dispatch_receipt(unsigned_receipt) is False
    with sqlite3.connect(db) as connection:
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            connection.execute(
                "UPDATE masterbot_dispatch_receipts SET status='TAMPERED' WHERE receipt_sha256=?",
                (result["receipt_sha256"],),
            )
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            connection.execute(
                "DELETE FROM masterbot_dispatch_receipts WHERE receipt_sha256=?",
                (result["receipt_sha256"],),
            )

def test_signed_sandbox_dispatch_receipt_uses_hmac_key(tmp_path: Path, monkeypatch):
    write_registry(tmp_path)
    monkeypatch.setenv("DREAMCO_RECEIPT_HMAC_KEY", "test-only-hmac-key")

    class AttestedExecutor:
        bots = {"retail-bot": {}}

        def manifest(self, slug: str):
            return {"engine": "analysis", "run_policy": "allowed"}

        def run(self, slug: str, task: dict, *, stamp: bool = False):
            return {
                "status": "ok",
                "mode": "offline_deterministic",
                "live_external_action_taken": False,
                "evidence": {"run_id": "signed-offline-test"},
                "result": {"status": "ok"},
            }

    monkeypatch.setattr(
        "buddy.fleet_runtime.routing.resolve_route",
        lambda manifest: {
            "primary_masterbot_id": 1,
            "owner_approval_required": False,
            "github_identity_attestation_required": False,
            "route_status": "attested_test_route",
        },
    )
    db = tmp_path / "signed-dispatch.sqlite"
    bridge = MasterBotRegistryBridge(repository_root=tmp_path, db_path=db, executor=AttestedExecutor())
    result = bridge.dispatch(lane=1, task_type="signed offline smoke", parameters={})
    with sqlite3.connect(db) as connection:
        stored = connection.execute(
            "SELECT evidence_json, signature_status FROM masterbot_dispatch_receipts"
        ).fetchone()
    receipt = json.loads(stored[0])
    assert stored[1] == "SIGNED"
    assert result["receipt_signature_status"] == "SIGNED"
    assert verify_masterbot_dispatch_receipt(receipt, "test-only-hmac-key") is True
    receipt["status"] = "TAMPERED"
    assert verify_masterbot_dispatch_receipt(receipt, "test-only-hmac-key") is False


def test_api_sync_status_and_fail_closed_dispatch(tmp_path: Path, monkeypatch):
    write_registry(tmp_path)
    bridge = MasterBotRegistryBridge(repository_root=tmp_path, db_path=tmp_path / "api.sqlite", executor=EmptyExecutor())
    api.set_division_bridge_for_tests(bridge)
    monkeypatch.setenv("DREAMCO_DIVISION_API_TOKEN", "test-token")
    headers = {"X-Buddy-Token": "test-token"}
    app = FastAPI()
    app.include_router(api.division_router)
    client = TestClient(app)

    unauthorized = client.post("/api/buddy/divisions/sync")
    assert unauthorized.status_code == 401

    synced = client.post("/api/buddy/divisions/sync", headers=headers)
    assert synced.status_code == 200
    assert synced.json()["persisted_rows"] == 65
    unauthorized_status = client.get("/api/buddy/divisions/status")
    assert unauthorized_status.status_code == 401
    status = client.get("/api/buddy/divisions/status", headers=headers)
    assert status.status_code == 200
    assert status.json()["assessed_count"] == 65
    assert status.json()["synced_count"] == 65

    blocked = client.post("/api/buddy/divisions/dispatch", headers=headers, json={
        "lane": 1, "task_type": "smoke_check", "parameters": {},
    })
    assert blocked.status_code == 403
    assert "FAIL_CLOSED" in blocked.json()["detail"]

    invalid = client.post("/api/buddy/divisions/dispatch", headers=headers, json={
        "lane": 1, "division_id": "DIV-01", "task_type": "smoke_check",
    })
    assert invalid.status_code == 400
    api.set_division_bridge_for_tests(None)
