"""Evidence-aware view and SQLite sync for the canonical 65 MasterBots.

This module never imports arbitrary division files and never promotes a registry
identity to a verified runtime. It reuses the canonical registry, mission
contracts, fleet manifests, and routing resolver.
"""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import hashlib
import hmac
import os
import json
from pathlib import Path
import sqlite3
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = ROOT / "config" / "masterbot-65-registry.json"
MISSIONS_PATH = ROOT / "config" / "masterbot-65-mission-contracts.json"
DEFAULT_DB_PATH = ROOT / "artifacts" / "telemetry" / "buddy_evidence.db"


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} must contain a JSON object")
    return value


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _canonical_digest(value: dict[str, Any]) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _safe_relative_path(value: Any) -> Path | None:
    if not isinstance(value, str) or not value.strip():
        return None
    path = Path(value)
    if path.is_absolute() or ".." in path.parts:
        return None
    return path


def _has_symlink_component(path: Path, root: Path) -> bool:
    current = path
    while current != root and current != current.parent:
        if current.is_symlink():
            return True
        current = current.parent
    return False


def verify_masterbot_dispatch_receipt(
    receipt: dict[str, Any], signing_key: str | bytes | None = None
) -> bool:
    """Verify receipt integrity and HMAC authenticity when the receipt is signed."""
    body = dict(receipt)
    digest = body.pop("receipt_sha256", None)
    signature = body.pop("signature", None)
    body["signature"] = None
    if not isinstance(digest, str):
        return False
    expected_digest = hashlib.sha256(json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str,
    ).encode("utf-8")).hexdigest()
    if not hmac.compare_digest(expected_digest, digest):
        return False
    status = body.get("signature_status")
    if status == "UNSIGNED":
        return signature is None
    if status != "SIGNED":
        return False
    key = signing_key or os.getenv("DREAMCO_RECEIPT_HMAC_KEY")
    if not key:
        return False
    key_bytes = key.encode("utf-8") if isinstance(key, str) else key
    expected_signature = hmac.new(key_bytes, digest.encode("ascii"), hashlib.sha256).hexdigest()
    return isinstance(signature, str) and hmac.compare_digest(expected_signature, signature)


class MasterBotRegistryBridge:
    """Build a truthful 65-entry readiness snapshot and persist it locally."""

    def __init__(
        self,
        *,
        repository_root: Path | None = None,
        db_path: Path | None = None,
        executor: Any | None = None,
    ) -> None:
        self.root = (repository_root or ROOT).resolve()
        self.registry_path = self.root / "config" / "masterbot-65-registry.json"
        self.missions_path = self.root / "config" / "masterbot-65-mission-contracts.json"
        self.db_path = Path(db_path) if db_path is not None else self.root / "artifacts" / "telemetry" / "buddy_evidence.db"
        self._executor = executor

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.db_path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=15000")
        return connection

    def _initialize_db(self) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS masterbot_division_registry (
                    division_id INTEGER PRIMARY KEY CHECK(division_id BETWEEN 1 AND 65),
                    division_name TEXT NOT NULL UNIQUE,
                    mission_status TEXT NOT NULL,
                    runtime_status TEXT NOT NULL,
                    runtime_candidates_json TEXT NOT NULL,
                    evidence_json TEXT NOT NULL,
                    synced_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_masterbot_registry_runtime_status "
                "ON masterbot_division_registry(runtime_status)"
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS masterbot_dispatch_receipts (
                    receipt_sha256 TEXT PRIMARY KEY,
                    division_id TEXT NOT NULL,
                    runtime_slug TEXT NOT NULL,
                    task_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    input_sha256 TEXT NOT NULL,
                    output_sha256 TEXT NOT NULL,
                    evidence_json TEXT NOT NULL,
                    signature_status TEXT NOT NULL CHECK(signature_status IN ('SIGNED', 'UNSIGNED')),
                    created_at TEXT NOT NULL
                )
                """
            )
            connection.executescript(
                """
                CREATE TRIGGER IF NOT EXISTS masterbot_dispatch_receipts_no_update
                BEFORE UPDATE ON masterbot_dispatch_receipts
                BEGIN
                    SELECT RAISE(ABORT, 'dispatch receipts are append-only');
                END;
                CREATE TRIGGER IF NOT EXISTS masterbot_dispatch_receipts_no_delete
                BEFORE DELETE ON masterbot_dispatch_receipts
                BEGIN
                    SELECT RAISE(ABORT, 'dispatch receipts are append-only');
                END;
                """
            )

    def _verify_package_manifest(
        self,
        mission: dict[str, Any],
        division_id: int,
        division_name: str,
        mission_digest: str,
        runtime_candidates: list[dict[str, Any]],
    ) -> tuple[str, dict[str, Any] | None]:
        """Verify a separately signed implementation package before dispatch eligibility."""
        package = mission.get("package")
        if not isinstance(package, dict):
            return "PACKAGE_SPEC_MISSING", None
        package_dir = _safe_relative_path(package.get("path"))
        entrypoint = _safe_relative_path(package.get("entrypoint"))
        if package_dir is None or entrypoint is None:
            return "PACKAGE_MANIFEST_PATH_INVALID", None
        manifest_candidate = self.root / package_dir / entrypoint
        if _has_symlink_component(manifest_candidate, self.root):
            return "PACKAGE_MANIFEST_PATH_INVALID", None
        manifest_path = manifest_candidate.resolve()
        try:
            manifest_path.relative_to(self.root)
        except ValueError:
            return "PACKAGE_MANIFEST_PATH_INVALID", None
        if not manifest_path.is_file():
            return "PACKAGE_MANIFEST_MISSING", None
        try:
            manifest = _read_json(manifest_path)
        except (OSError, ValueError, json.JSONDecodeError):
            return "PACKAGE_MANIFEST_INVALID", None

        expected_identity = {
            "schema": "dreamco.masterbot.package_manifest.v1",
            "masterbot_id": division_id,
            "masterbot_name": division_name,
            "slug": mission.get("slug"),
            "mission_contract_sha256": mission_digest,
        }
        if any(manifest.get(key) != value for key, value in expected_identity.items()):
            return "PACKAGE_MISSION_CONTRACT_MISMATCH", None

        fleet_manifest_path = self.root / "config" / "bots" / "bot-manifests.generated.json"
        if not fleet_manifest_path.is_file():
            return "FLEET_MANIFEST_MISSING", None
        fleet_digest = _sha256(fleet_manifest_path)
        if manifest.get("fleet_manifest_sha256") != fleet_digest:
            return "PACKAGE_FLEET_MANIFEST_DIGEST_MISMATCH", None

        runtime_slugs = manifest.get("runtime_slugs")
        if (not isinstance(runtime_slugs, list) or not runtime_slugs
                or any(not isinstance(slug, str) or not slug.strip() for slug in runtime_slugs)
                or len(runtime_slugs) != len(set(runtime_slugs))):
            return "PACKAGE_RUNTIME_BINDING_INVALID", None
        candidate_slugs = {item.get("slug") for item in runtime_candidates}
        if len(runtime_candidates) != 1 or not candidate_slugs.issubset(set(runtime_slugs)):
            return "PACKAGE_RUNTIME_NOT_UNIQUELY_BOUND", None

        package_status = manifest.get("package_status")
        if package_status not in {"SANDBOX_VERIFIED", "PRODUCTION_VERIFIED"}:
            return "PACKAGE_NOT_SANDBOX_VERIFIED", None
        evidence = manifest.get("evidence")
        if not isinstance(evidence, dict):
            return "PACKAGE_EVIDENCE_MISSING", None
        required_evidence = ("repository_test_run", "sandbox_test_run", "verified_at", "attestation_sha256")
        if any(not isinstance(evidence.get(key), str) or not evidence[key].strip() for key in required_evidence):
            return "PACKAGE_EVIDENCE_INCOMPLETE", None
        attestation_digest = evidence["attestation_sha256"]
        if len(attestation_digest) != 64 or any(ch not in "0123456789abcdef" for ch in attestation_digest.lower()):
            return "PACKAGE_ATTESTATION_DIGEST_INVALID", None

        signing_key = os.getenv("DREAMCO_PACKAGE_ATTESTATION_KEY")
        if not signing_key:
            return "PACKAGE_ATTESTATION_KEY_MISSING", None
        signature = manifest.get("signature")
        unsigned = dict(manifest)
        unsigned.pop("signature", None)
        expected_signature = hmac.new(
            signing_key.encode("utf-8"),
            json.dumps(unsigned, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        if not isinstance(signature, str) or not hmac.compare_digest(expected_signature, signature):
            return "PACKAGE_SIGNATURE_INVALID", None
        return package_status, manifest

    def _load_executor(self) -> Any:
        if self._executor is None:
            from buddy.fleet_runtime.executor import FleetExecutor
            self._executor = FleetExecutor(env={})
        return self._executor

    def assess(self) -> dict[str, Any]:
        registry = _read_json(self.registry_path)
        rows = registry.get("divisions")
        if registry.get("canonical_count") != 65 or not isinstance(rows, list) or len(rows) != 65:
            raise ValueError("Canonical MasterBot registry must declare exactly 65 divisions")
        normalized: dict[int, str] = {}
        for row in rows:
            if not isinstance(row, dict) or isinstance(row.get("id"), bool):
                raise ValueError("Every canonical division requires an integer ID and name")
            division_id = row.get("id")
            name = row.get("name")
            if not isinstance(division_id, int) or not 1 <= division_id <= 65:
                raise ValueError("Canonical division IDs must be integers from 1 through 65")
            if not isinstance(name, str) or not name.strip():
                raise ValueError(f"Division {division_id} has an invalid name")
            if division_id in normalized:
                raise ValueError(f"Duplicate canonical division ID: {division_id}")
            normalized[division_id] = name.strip()
        if set(normalized) != set(range(1, 66)) or len(set(normalized.values())) != 65:
            raise ValueError("Canonical registry must contain unique IDs 1..65 and unique names")

        if not self.missions_path.is_file():
            raise ValueError("Canonical 65 MasterBot mission contracts are required for runtime assessment")
        mission_doc = _read_json(self.missions_path)
        mission_rows = mission_doc.get("divisions", [])
        if (mission_doc.get("schema") != "dreamco.masterbot_65_mission_contracts.v1"
                or mission_doc.get("canonical_count") != 65
                or not isinstance(mission_rows, list) or len(mission_rows) != 65):
            raise ValueError("Mission contracts must use the canonical v1 schema and contain exactly 65 divisions")
        missions: dict[int, dict[str, Any]] = {}
        for mission in mission_rows:
            if not isinstance(mission, dict):
                raise ValueError("Every mission contract must be a JSON object")
            raw_id = mission.get("masterbot_id")
            if isinstance(raw_id, bool) or not isinstance(raw_id, int) or not 1 <= raw_id <= 65:
                raise ValueError("Every mission contract requires a canonical integer MasterBot ID")
            if raw_id in missions:
                raise ValueError(f"Duplicate mission contract for MasterBot {raw_id}")
            missions[raw_id] = mission
        if set(missions) != set(range(1, 66)):
            raise ValueError("Mission contracts must cover every canonical MasterBot ID from 1 through 65")

        executor = self._load_executor()
        from buddy.fleet_runtime.routing import resolve_route

        runtime_by_division: dict[int, list[dict[str, Any]]] = {key: [] for key in normalized}
        for slug in sorted(executor.bots):
            try:
                manifest = executor.manifest(slug)
                route = resolve_route(manifest)
            except Exception:
                continue
            route_id = route.get("primary_masterbot_id")
            if isinstance(route_id, int) and not isinstance(route_id, bool) and route_id in runtime_by_division:
                runtime_by_division[route_id].append({
                    "slug": slug,
                    "engine": manifest.get("engine"),
                    "run_policy": manifest.get("run_policy"),
                    "route_status": route.get("route_status"),
                    "owner_approval_required": route.get("owner_approval_required", True),
                    "github_identity_attestation_required": route.get("github_identity_attestation_required", True),
                })

        results = []
        for division_id, name in sorted(normalized.items()):
            candidates = runtime_by_division[division_id]
            if not candidates:
                runtime_status = "NO_VERIFIED_RUNTIME_MAPPING"
            elif any(
                item["engine"] != "unmapped"
                and item["run_policy"] == "allowed"
                and not item["owner_approval_required"]
                and not item["github_identity_attestation_required"]
                for item in candidates
            ):
                runtime_status = "SANDBOX_DISPATCH_ELIGIBLE"
            else:
                runtime_status = "ROUTE_REVIEW_OR_RUNTIME_GATE_REQUIRED"

            mission = missions.get(division_id, {})
            mission_name = str(mission.get("masterbot_name", "")).strip()
            mission_matches_identity = mission_name == name
            required_text = ("mission", "outcome", "authority_boundary")
            mission_fields_valid = (
                all(isinstance(mission.get(key), str) and len(mission[key].strip()) >= 20 for key in required_text)
                and isinstance(mission.get("serves"), list) and bool(mission["serves"])
                and isinstance(mission.get("focus_areas"), list) and bool(mission["focus_areas"])
                and mission.get("routing", {}).get("primary_masterbot_id") == division_id
                and mission.get("package", {}).get("status") == "SPEC_ONLY"
            )
            if not mission_matches_identity:
                mission_status = "MISSION_IDENTITY_MISMATCH"
            elif not mission_fields_valid:
                mission_status = "MISSION_CONTRACT_INVALID"
            else:
                mission_status = str(mission.get("status", "MISSION_CONTRACT_STATUS_MISSING"))

            mission_digest = _canonical_digest(mission) if mission_matches_identity and mission_fields_valid else None
            package_attestation_status = "MISSION_CONTRACT_INVALID"
            package_manifest: dict[str, Any] | None = None
            if mission_digest:
                package_attestation_status, package_manifest = self._verify_package_manifest(
                    mission, division_id, name, mission_digest, candidates,
                )
            package_status = (
                package_manifest.get("package_status")
                if package_manifest else package_attestation_status
            )
            package_runtime_slugs = package_manifest.get("runtime_slugs", []) if package_manifest else []
            package_evidence = package_manifest.get("evidence", {}) if package_manifest else {}
            if mission_status in {"MISSION_IDENTITY_MISMATCH", "MISSION_CONTRACT_INVALID"}:
                dispatch_status = "BLOCKED_MISSION_CONTRACT"
                dispatch_block_reason = "A complete, identity-matched mission contract is required."
            elif package_attestation_status not in {"SANDBOX_VERIFIED", "PRODUCTION_VERIFIED"}:
                dispatch_status = "BLOCKED_PACKAGE_ATTESTATION"
                dispatch_block_reason = f"Implementation package attestation is {package_attestation_status}."
            elif runtime_status != "SANDBOX_DISPATCH_ELIGIBLE":
                dispatch_status = "BLOCKED_RUNTIME_GATE"
                dispatch_block_reason = f"Runtime route is {runtime_status}."
            elif len(candidates) != 1:
                dispatch_status = "BLOCKED_AMBIGUOUS_RUNTIME"
                dispatch_block_reason = "Exactly one attested runtime candidate is required."
            else:
                dispatch_status = "SANDBOX_DISPATCH_ELIGIBLE"
                dispatch_block_reason = None
            dispatch_eligible = dispatch_status == "SANDBOX_DISPATCH_ELIGIBLE"

            results.append({
                "division_id": f"DIV-{division_id:02d}",
                "lane": division_id,
                "division_name": name,
                "mission_status": mission_status,
                "mission": mission.get("mission", "") if mission_matches_identity else "",
                "outcome": mission.get("outcome", "") if mission_matches_identity else "",
                "authority_boundary": mission.get("authority_boundary", "") if mission_matches_identity else "",
                "serves": mission.get("serves", []) if mission_matches_identity else [],
                "focus_areas": mission.get("focus_areas", []) if mission_matches_identity else [],
                "priority": mission.get("priority") if mission_matches_identity else None,
                "routing_contract": mission.get("routing", {}) if mission_matches_identity else {},
                "training_requirements": mission.get("training", {}) if mission_matches_identity else {},
                "evidence_requirements": mission.get("evidence", {}) if mission_matches_identity else {},
                "package_spec_status": mission.get("package", {}).get("status") if mission_matches_identity else None,
                "mission_contract_sha256": mission_digest,
                "package_manifest_status": package_attestation_status,
                "package_status": package_status,
                "package_fleet_manifest_sha256": package_manifest.get("fleet_manifest_sha256") if package_manifest else None,
                "package_runtime_slugs": package_runtime_slugs,
                "package_evidence": package_evidence,
                "runtime_status": runtime_status,
                "runtime_candidates": candidates,
                "dispatch_status": dispatch_status,
                "dispatch_block_reason": dispatch_block_reason,
                "dispatch_eligible": dispatch_eligible,
                "production_ready": False,
            })

        return {
            "schema": "dreamco.masterbot_runtime_readiness.v1",
            "canonical_count": 65,
            "assessed_count": len(results),
            "dispatch_eligible_count": sum(item["dispatch_eligible"] for item in results),
            "production_ready_count": 0,
            "source_sha256": {
                "masterbot_registry": _sha256(self.registry_path),
                "mission_contracts": _sha256(self.missions_path) if self.missions_path.exists() else None,
                "fleet_manifests": _sha256(self.root / "config" / "bots" / "bot-manifests.generated.json")
                    if (self.root / "config" / "bots" / "bot-manifests.generated.json").exists() else None,
                "fleet_routing": _sha256(self.root / "buddy" / "fleet_runtime" / "routing.py")
                    if (self.root / "buddy" / "fleet_runtime" / "routing.py").exists() else None,
                "domain_crosswalk": _sha256(self.root / "config" / "generated" / "masterbot-55-domain-crosswalk.json")
                    if (self.root / "config" / "generated" / "masterbot-55-domain-crosswalk.json").exists() else None,
                "core_crosswalk": _sha256(self.root / "config" / "generated" / "masterbot-45-domain-crosswalk.json")
                    if (self.root / "config" / "generated" / "masterbot-45-domain-crosswalk.json").exists() else None,
            },
            "assessed_at": datetime.now(timezone.utc).isoformat(),
            "truth_boundary": (
                "Canonical identity and mission presence are not runtime verification. "
                "Dispatch additionally requires a signed package attestation bound to the exact mission contract "
                "and a uniquely attested executable sandbox route. Missing package manifests or attestation keys fail closed. "
                "This registry sync never certifies production readiness."
            ),
            "divisions": results,
        }

    def sync(self) -> dict[str, Any]:
        snapshot = self.assess()
        self._initialize_db()
        synced_at = snapshot["assessed_at"]
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            for item in snapshot["divisions"]:
                connection.execute(
                    """
                    INSERT INTO masterbot_division_registry
                    (division_id, division_name, mission_status, runtime_status,
                     runtime_candidates_json, evidence_json, synced_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(division_id) DO UPDATE SET
                        division_name=excluded.division_name,
                        mission_status=excluded.mission_status,
                        runtime_status=excluded.runtime_status,
                        runtime_candidates_json=excluded.runtime_candidates_json,
                        evidence_json=excluded.evidence_json,
                        synced_at=excluded.synced_at
                    """,
                    (
                        item["lane"], item["division_name"], item["mission_status"],
                        item["runtime_status"],
                        json.dumps(item["runtime_candidates"], sort_keys=True),
                        json.dumps({
                            "division_id": item["division_id"],
                            "source_sha256": snapshot["source_sha256"],
                            "mission_contract_sha256": item["mission_contract_sha256"],
                            "package_manifest_status": item["package_manifest_status"],
                            "package_status": item["package_status"],
                            "dispatch_status": item["dispatch_status"],
                            "dispatch_block_reason": item["dispatch_block_reason"],
                            "authority_boundary": item["authority_boundary"],
                            "evidence_requirements": item["evidence_requirements"],
                            "assessed_at": synced_at,
                            "production_ready": False,
                        }, sort_keys=True),
                        synced_at,
                    ),
                )
        snapshot["persisted_rows"] = len(snapshot["divisions"])
        snapshot["database"] = str(self.db_path)
        return snapshot

    def status(self) -> dict[str, Any]:
        snapshot = self.assess()
        rows = []
        if self.db_path.exists():
            with closing(self._connect()) as connection, connection:
                table_exists = connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='masterbot_division_registry'"
                ).fetchone()
                if table_exists:
                    rows = connection.execute(
                        "SELECT division_id, division_name, mission_status, runtime_status, "
                        "runtime_candidates_json, evidence_json, synced_at FROM masterbot_division_registry "
                        "ORDER BY division_id"
                    ).fetchall()
        persisted = {row["division_id"]: row for row in rows}
        for item in snapshot["divisions"]:
            stored = persisted.get(item["lane"])
            stored_evidence = json.loads(stored["evidence_json"]) if stored else {}
            is_current = bool(
                stored
                and stored["division_name"] == item["division_name"]
                and stored["mission_status"] == item["mission_status"]
                and stored["runtime_status"] == item["runtime_status"]
                and stored_evidence.get("source_sha256") == snapshot["source_sha256"]
                and stored_evidence.get("mission_contract_sha256") == item["mission_contract_sha256"]
                and stored_evidence.get("package_manifest_status") == item["package_manifest_status"]
                and stored_evidence.get("dispatch_status") == item["dispatch_status"]
            )
            item["sqlite_sync_status"] = "SYNCED" if is_current else ("STALE" if stored else "NOT_SYNCED")
            item["last_synced_at"] = stored["synced_at"] if stored else None
        snapshot["synced_count"] = sum(item["sqlite_sync_status"] == "SYNCED" for item in snapshot["divisions"])
        return snapshot

    def dispatch(self, *, lane: int | None = None, division_id: str | None = None,
                 objective: str | None = None, task_type: str, parameters: dict[str, Any],
                 action_level: str = "sandbox") -> dict[str, Any]:
        if action_level not in {"read_only", "sandbox"}:
            raise PermissionError("Only read_only or sandbox dispatch is permitted by this local bridge")
        supplied = sum(value is not None for value in (lane, division_id, objective))
        if supplied != 1:
            raise ValueError("Provide exactly one of lane, division_id, or objective")
        if division_id is not None:
            match = division_id.strip().upper()
            if not match.startswith("DIV-") or not match[4:].isdigit():
                raise ValueError("division_id must use DIV-01 through DIV-65")
            lane = int(match[4:])
        if objective is not None:
            from buddy.fleet_runtime.semantic_router import route_candidates
            routed = route_candidates(objective, top_k=10)
            matches = [
                item for item in routed["candidates"]
                if item["source_kind"] == "masterbot_mission_contract"
                and item["bot_id"].startswith("MASTERBOT_")
            ]
            if not matches:
                raise LookupError("No canonical MasterBot candidate matched the objective")
            if len(matches) > 1 and matches[0]["match_score"] == matches[1]["match_score"]:
                raise LookupError("Ambiguous MasterBot match; specify a division ID")
            lane = int(matches[0]["bot_id"].split("_", 1)[1])
        if isinstance(lane, bool) or not isinstance(lane, int) or not 1 <= lane <= 65:
            raise ValueError("lane must be an integer from 1 through 65")

        snapshot = self.assess()
        target = snapshot["divisions"][lane - 1]
        if not target["dispatch_eligible"]:
            raise PermissionError(
                f"FAIL_CLOSED: {target['division_id']} is {target['dispatch_status']} "
                f"({target['dispatch_block_reason']}); no execution was started."
            )
        # The only eligible path is a uniquely attested sandbox route.
        candidates = target["runtime_candidates"]
        if len(candidates) != 1:
            raise PermissionError("FAIL_CLOSED: dispatch requires exactly one attested runtime mapping")
        executor = self._load_executor()
        result = executor.run(
            candidates[0]["slug"],
            {"objective": task_type, "input": parameters, "action_level": action_level},
            stamp=True,
        )
        if result.get("status") not in {"ok", "needs_input"} or result.get("live_external_action_taken") is not False:
            raise RuntimeError("Sandbox execution did not return an accepted no-live-side-effect result")
        safe_output = {
            "division_id": target["division_id"],
            "division_name": target["division_name"],
            "runtime": candidates[0]["slug"],
            "status": result["status"],
            "mode": result.get("mode"),
            "live_external_action_taken": False,
            "runtime_evidence": result.get("evidence"),
        }
        input_digest = hashlib.sha256(json.dumps(
            {"task_type": task_type, "parameters": parameters},
            sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str,
        ).encode("utf-8")).hexdigest()
        output_digest = hashlib.sha256(json.dumps(
            safe_output, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str,
        ).encode("utf-8")).hexdigest()
        signing_key = os.getenv("DREAMCO_RECEIPT_HMAC_KEY")
        receipt_body = {
            **safe_output,
            "task_type": task_type,
            "input_sha256": input_digest,
            "output_sha256": output_digest,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "signature_status": "SIGNED" if signing_key else "UNSIGNED",
            "signature": None,
        }
        canonical_receipt = json.dumps(
            receipt_body, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str,
        ).encode("utf-8")
        receipt_hash = hashlib.sha256(canonical_receipt).hexdigest()
        signature = (
            hmac.new(signing_key.encode("utf-8"), receipt_hash.encode("ascii"), hashlib.sha256).hexdigest()
            if signing_key else None
        )
        receipt_body["receipt_sha256"] = receipt_hash
        receipt_body["signature"] = signature
        self._initialize_db()
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """
                INSERT INTO masterbot_dispatch_receipts
                (receipt_sha256, division_id, runtime_slug, task_type, status,
                 input_sha256, output_sha256, evidence_json, signature_status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    receipt_hash, target["division_id"], candidates[0]["slug"], task_type,
                    result["status"], input_digest, output_digest,
                    json.dumps(receipt_body, sort_keys=True, default=str),
                    receipt_body["signature_status"],
                    receipt_body["created_at"],
                ),
            )
        return {
            **safe_output,
            "receipt_sha256": receipt_hash,
            "receipt_signature_status": receipt_body["signature_status"],
            "receipt_signature": signature,
            "evidence": result.get("evidence"),
            "result": result.get("result"),
        }
