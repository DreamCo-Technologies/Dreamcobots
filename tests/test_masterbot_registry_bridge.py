"""Offline tests for the canonical MasterBot registry bridge and API."""
from __future__ import annotations

import hashlib
import hmac
import json
import sqlite3
from pathlib import Path

import pytest
from jsonschema import validate as validate_json_schema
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
    missions = []
    for i in range(1, count + 1):
        slug = f"masterbot-{i:02d}"
        missions.append({
            "masterbot_id": i,
            "masterbot_name": f"MasterBot{i:02d}",
            "slug": slug,
            "mission": f"Mission statement for MasterBot{i:02d} with enough detail for a bounded test contract.",
            "outcome": f"Outcome statement for MasterBot{i:02d} describing a measurable user result.",
            "authority_boundary": f"MasterBot{i:02d} cannot bypass consent, approvals, or safety gates.",
            "serves": ["test operators"],
            "focus_areas": ["offline testing", "evidence validation"],
            "priority": None,
            "package": {
                "path": f"masterbots/{slug}",
                "entrypoint": "manifest.json",
                "runtime": "buddy/fleet_runtime",
                "status": "SPEC_ONLY",
            },
            "routing": {
                "orchestrator": "Buddy",
                "command_core": "CommandCore",
                "primary_masterbot_id": i,
                "domain_ownership": "identity_only_until_crosswalk_owner_approval",
            },
            "training": {"requires_authorized_sources": True},
            "evidence": {"benchmark_required": True, "independent_holdout_required": True},
            "status": "MISSION_DEFINED_NOT_IMPLEMENTED_OR_CERTIFIED",
        })
    (root / "config" / "masterbot-65-mission-contracts.json").write_text(
        json.dumps({
            "schema": "dreamco.masterbot_65_mission_contracts.v1",
            "canonical_count": count,
            "divisions": missions,
        }),
        encoding="utf-8",
    )
    (root / "config" / "bots").mkdir(parents=True, exist_ok=True)
    (root / "config" / "bots" / "bot-manifests.generated.json").write_text(
        json.dumps({"bots": [{"slug": "retail-bot"}]}), encoding="utf-8",
    )


def write_sandbox_package(root: Path, division_id: int, runtime_slugs: list[str], signing_key: str) -> None:
    mission_path = root / "config" / "masterbot-65-mission-contracts.json"
    mission_doc = json.loads(mission_path.read_text(encoding="utf-8"))
    mission = mission_doc["divisions"][division_id - 1]
    fleet_manifest_path = root / "config" / "bots" / "bot-manifests.generated.json"
    fleet_manifest_digest = hashlib.sha256(fleet_manifest_path.read_bytes()).hexdigest()
    mission_digest = hashlib.sha256(json.dumps(
        mission, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str,
    ).encode("utf-8")).hexdigest()
    manifest = {
        "schema": "dreamco.masterbot.package_manifest.v1",
        "masterbot_id": division_id,
        "masterbot_name": mission["masterbot_name"],
        "slug": mission["slug"],
        "package_status": "SANDBOX_VERIFIED",
        "mission_contract_sha256": mission_digest,
        "fleet_manifest_sha256": fleet_manifest_digest,
        "runtime_slugs": runtime_slugs,
        "evidence": {
            "repository_test_run": "offline-unit-test-run",
            "sandbox_test_run": "offline-sandbox-attestation",
            "verified_at": "2026-12-06T00:00:00Z",
            "attestation_sha256": hashlib.sha256(b"synthetic-sandbox-attestation").hexdigest(),
        },
    }
    manifest["signature"] = hmac.new(
        signing_key.encode("utf-8"),
        json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    package_dir = root / mission["package"]["path"]
    package_dir.mkdir(parents=True, exist_ok=True)
    (package_dir / mission["package"]["entrypoint"]).write_text(
        json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8",
    )
    schema = json.loads((root / "config" / "schemas" / "masterbot-package-manifest.schema.json").read_text(encoding="utf-8"))
    validate_json_schema(manifest, schema)


def test_real_repository_bridge_assesses_canonical_registry_with_existing_fleet_runtime(tmp_path: Path):
    bridge = MasterBotRegistryBridge(db_path=tmp_path / "repository.sqlite")
    snapshot = bridge.assess()
    assert snapshot["canonical_count"] == 65
    assert snapshot["assessed_count"] == 65
    assert snapshot["production_ready_count"] == 0
    assert snapshot["dispatch_eligible_count"] == 0
    assert len({item["division_name"] for item in snapshot["divisions"]}) == 65
    assert all(item["production_ready"] is False for item in snapshot["divisions"])
    assert all(item["package_manifest_status"] == "PACKAGE_MANIFEST_MISSING" for item in snapshot["divisions"])
    assert all(item["dispatch_status"] == "BLOCKED_PACKAGE_ATTESTATION" for item in snapshot["divisions"])
    assert all(item["authority_boundary"] for item in snapshot["divisions"])
    assert all(item["outcome"] and item["evidence_requirements"] for item in snapshot["divisions"])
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


def test_package_attestation_fails_closed_without_key_or_on_fleet_digest_change(tmp_path: Path, monkeypatch):
    write_registry(tmp_path)
    write_sandbox_package(tmp_path, 1, ["retail-bot"], "test-only-package-key")

    class AttestedExecutor:
        bots = {"retail-bot": {}}

        def manifest(self, slug: str):
            return {"engine": "analysis", "run_policy": "allowed"}

    monkeypatch.setattr(
        "buddy.fleet_runtime.routing.resolve_route",
        lambda manifest: {
            "primary_masterbot_id": 1,
            "owner_approval_required": False,
            "github_identity_attestation_required": False,
            "route_status": "attested_test_route",
        },
    )
    bridge = MasterBotRegistryBridge(repository_root=tmp_path, db_path=tmp_path / "state.sqlite", executor=AttestedExecutor())

    monkeypatch.delenv("DREAMCO_PACKAGE_ATTESTATION_KEY", raising=False)
    missing_key = bridge.assess()["divisions"][0]
    assert missing_key["package_manifest_status"] == "PACKAGE_ATTESTATION_KEY_MISSING"
    assert missing_key["dispatch_eligible"] is False

    monkeypatch.setenv("DREAMCO_PACKAGE_ATTESTATION_KEY", "wrong-key")
    invalid_signature = bridge.assess()["divisions"][0]
    assert invalid_signature["package_manifest_status"] == "PACKAGE_SIGNATURE_INVALID"
    assert invalid_signature["dispatch_eligible"] is False

    monkeypatch.setenv("DREAMCO_PACKAGE_ATTESTATION_KEY", "test-only-package-key")
    fleet_path = tmp_path / "config" / "bots" / "bot-manifests.generated.json"
    fleet_path.write_text(json.dumps({"bots": [{"slug": "retail-bot", "engine": "changed"}]}), encoding="utf-8")
    changed_fleet = bridge.assess()["divisions"][0]
    assert changed_fleet["package_manifest_status"] == "PACKAGE_FLEET_MANIFEST_DIGEST_MISMATCH"
    assert changed_fleet["dispatch_eligible"] is False


def test_dispatch_blocks_unmapped_division(tmp_path: Path):
    write_registry(tmp_path)
    bridge = MasterBotRegistryBridge(repository_root=tmp_path, db_path=tmp_path / "state.sqlite", executor=EmptyExecutor())
    with pytest.raises(PermissionError, match="FAIL_CLOSED"):
        bridge.dispatch(lane=1, task_type="smoke_check", parameters={})



def test_attested_sandbox_dispatch_persists_integrity_receipt(tmp_path: Path, monkeypatch):
    write_registry(tmp_path)
    monkeypatch.delenv("DREAMCO_RECEIPT_HMAC_KEY", raising=False)
    monkeypatch.setenv("DREAMCO_PACKAGE_ATTESTATION_KEY", "test-only-package-key")
    write_sandbox_package(tmp_path, 1, ["retail-bot"], "test-only-package-key")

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
    monkeypatch.setenv("DREAMCO_PACKAGE_ATTESTATION_KEY", "test-only-package-key")
    write_sandbox_package(tmp_path, 1, ["retail-bot"], "test-only-package-key")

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
