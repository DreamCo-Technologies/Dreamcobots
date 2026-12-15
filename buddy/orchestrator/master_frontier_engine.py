"""Single governed execution spine for Buddy.

The engine is deliberately adapter-driven: callers must provide policy, capability,
sandbox, and deterministic-verification adapters. Missing adapters fail closed.
External-side-effect capabilities require a signed, scoped, unexpired, one-use approval.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import sqlite3
import time
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


class ExecutionBlocked(PermissionError):
    """The request was rejected by a fail-closed governance check."""


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def sha256_json(value: Any) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


class SQLiteEvidenceLedger:
    """Append-only receipt and state ledger in Buddy's canonical evidence database."""

    def __init__(self, db_path: str | Path = "artifacts/telemetry/buddy_evidence.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=15, isolation_level=None)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=FULL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=15000")
        return conn

    def _initialize(self) -> None:
        with closing(self._connect()) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS execution_receipts (
                    receipt_sha256 TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL,
                    division_id TEXT,
                    division_name TEXT,
                    status TEXT NOT NULL,
                    quality_score REAL,
                    latency_ms REAL NOT NULL,
                    target_repo TEXT,
                    timestamp_utc TEXT NOT NULL,
                    receipt_json TEXT NOT NULL,
                    run_id TEXT,
                    commit_sha TEXT,
                    capability_id TEXT,
                    inputs_hash TEXT,
                    outputs_hash TEXT,
                    verification_hash TEXT,
                    exit_status INTEGER,
                    receipt_signature TEXT
                );
                CREATE TABLE IF NOT EXISTS governed_approval_nonces (
                    nonce TEXT PRIMARY KEY,
                    approval_id TEXT NOT NULL UNIQUE,
                    consumed_at TEXT NOT NULL
                );
            """)
            existing = {row[1] for row in conn.execute("PRAGMA table_info(execution_receipts)")}
            required_columns = {
                "run_id": "TEXT",
                "commit_sha": "TEXT",
                "capability_id": "TEXT",
                "inputs_hash": "TEXT",
                "outputs_hash": "TEXT",
                "verification_hash": "TEXT",
                "exit_status": "INTEGER",
                "receipt_signature": "TEXT",
            }
            for column, sql_type in required_columns.items():
                if column not in existing:
                    conn.execute(f"ALTER TABLE execution_receipts ADD COLUMN {column} {sql_type}")
            conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_execution_receipts_run_id "
                "ON execution_receipts(run_id) WHERE run_id IS NOT NULL"
            )
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS governed_execution_state (
                    run_id TEXT PRIMARY KEY,
                    receipt_sha256 TEXT NOT NULL UNIQUE
                        REFERENCES execution_receipts(receipt_sha256),
                    capability_id TEXT NOT NULL,
                    state_sha256 TEXT NOT NULL,
                    state_json TEXT NOT NULL,
                    committed_at TEXT NOT NULL
                );
            """)

    def consume_approval_nonce(self, nonce: str, approval_id: str) -> None:
        if not nonce or not approval_id:
            raise ExecutionBlocked("approval_nonce_or_id_missing")
        try:
            with closing(self._connect()) as conn:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    "INSERT INTO governed_approval_nonces(nonce, approval_id, consumed_at) VALUES(?,?,?)",
                    (nonce, approval_id, datetime.now(timezone.utc).isoformat()),
                )
                conn.commit()
        except sqlite3.IntegrityError as exc:
            raise ExecutionBlocked("approval_replay_detected") from exc

    def commit(self, receipt: Mapping[str, Any], state: Mapping[str, Any] | None = None) -> None:
        """Persist receipt first and successful state atomically in one transaction."""
        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("""
                INSERT INTO execution_receipts (
                    receipt_sha256, task_id, division_id, division_name, status, quality_score,
                    latency_ms, target_repo, timestamp_utc, receipt_json, run_id, commit_sha,
                    capability_id, inputs_hash, outputs_hash, verification_hash, exit_status,
                    receipt_signature
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                receipt["receipt_sha256"], receipt["run_id"], None, None, receipt["status"], None,
                receipt["latency_ms"], "DreamCo-Technologies/Dreamcobots", receipt["created_at"],
                json.dumps(receipt, sort_keys=True), receipt["run_id"], receipt["commit_sha"],
                receipt["capability_id"], receipt["inputs_hash"], receipt["outputs_hash"],
                receipt["verification_hash"], receipt["exit_status"], receipt["receipt_signature"],
            ))
            if state is not None:
                state_json = json.dumps(state, sort_keys=True, allow_nan=False)
                conn.execute("""
                    INSERT INTO governed_execution_state
                    (run_id, capability_id, state_sha256, state_json, committed_at)
                    VALUES (?,?,?,?,?)
                """, (
                    receipt["run_id"], receipt["capability_id"], sha256_json(state),
                    state_json, datetime.now(timezone.utc).isoformat(),
                ))
            conn.commit()


class ApprovalGate:
    """Verifies Ed25519 approval records against externally pinned public-key hashes."""

    def __init__(self, ledger: SQLiteEvidenceLedger,
                 trusted_keys: Mapping[str, tuple[str | Path, str]]) -> None:
        self.ledger = ledger
        self.trusted_keys = dict(trusted_keys)

    def verify_and_consume(self, record: Mapping[str, Any], *, principal_id: str,
                           capability_id: str, inputs_hash: str, commit_sha: str,
                           required_scope: str) -> None:
        required = {
            "schema", "approval_id", "principal_id", "capability_id", "inputs_hash",
            "commit_sha", "scope", "expires_at", "nonce", "key_id", "signature",
        }
        if not isinstance(record, Mapping) or set(record) != required:
            raise ExecutionBlocked("approval_record_incomplete_or_has_unrecognized_fields")
        if record.get("schema") != "dreamco.approval_record.v1":
            raise ExecutionBlocked("approval_schema_unsupported")
        if not str(record.get("approval_id", "")).strip() or len(str(record.get("nonce", ""))) < 16:
            raise ExecutionBlocked("approval_identity_or_nonce_invalid")
        expected = {
            "principal_id": principal_id,
            "capability_id": capability_id,
            "inputs_hash": inputs_hash,
            "commit_sha": commit_sha,
            "scope": required_scope,
        }
        if any(record.get(key) != value for key, value in expected.items()):
            raise ExecutionBlocked("approval_scope_or_binding_mismatch")
        try:
            expiry = datetime.fromisoformat(str(record["expires_at"]).replace("Z", "+00:00"))
            if expiry.tzinfo is None or expiry <= datetime.now(timezone.utc):
                raise ExecutionBlocked("approval_expired_or_timezone_missing")
        except ValueError as exc:
            raise ExecutionBlocked("approval_expiry_invalid") from exc

        key_id = str(record["key_id"])
        trusted = self.trusted_keys.get(key_id)
        if not trusted:
            raise ExecutionBlocked("approval_signing_key_not_trusted")
        key_path, expected_fingerprint = trusted
        key_bytes = Path(key_path).read_bytes()
        actual_fingerprint = hashlib.sha256(key_bytes).hexdigest()
        if not hmac.compare_digest(actual_fingerprint, expected_fingerprint):
            raise ExecutionBlocked("approval_public_key_fingerprint_mismatch")
        try:
            public_key = serialization.load_pem_public_key(key_bytes)
            if not isinstance(public_key, Ed25519PublicKey):
                raise ExecutionBlocked("approval_key_must_be_ed25519")
            signed_payload = {key: value for key, value in record.items() if key != "signature"}
            signature = base64.b64decode(str(record["signature"]), validate=True)
            public_key.verify(signature, canonical_json(signed_payload))
        except ExecutionBlocked:
            raise
        except Exception as exc:
            raise ExecutionBlocked("approval_signature_invalid") from exc
        self.ledger.consume_approval_nonce(str(record["nonce"]), str(record["approval_id"]))


def verify_execution_receipt(receipt: Mapping[str, Any], key: bytes) -> bool:
    """Verify receipt digest and HMAC without trusting caller-supplied digest fields."""
    if not isinstance(key, bytes) or len(key) < 32:
        return False
    if not isinstance(receipt, Mapping):
        return False
    payload = {name: value for name, value in receipt.items()
               if name not in {"receipt_sha256", "receipt_signature", "outputs", "verification"}}
    expected_digest = hashlib.sha256(canonical_json(payload)).hexdigest()
    supplied_digest = receipt.get("receipt_sha256")
    supplied_signature = receipt.get("receipt_signature")
    if not isinstance(supplied_digest, str) or not hmac.compare_digest(expected_digest, supplied_digest):
        return False
    try:
        if "outputs" in receipt and sha256_json(receipt["outputs"]) != payload.get("outputs_hash"):
            return False
        if "verification" in receipt and sha256_json(receipt["verification"]) != payload.get("verification_hash"):
            return False
    except (TypeError, ValueError):
        return False
    expected_signature = hmac.new(
        key, canonical_json({**payload, "receipt_sha256": expected_digest}), hashlib.sha256
    ).hexdigest()
    return isinstance(supplied_signature, str) and hmac.compare_digest(expected_signature, supplied_signature)


class MasterFrontierEngine:
    """Objective → policy → capability → sandbox → verifier → receipt → state commit."""

    def __init__(self, *, commit_sha: str, principal_id: str,
                 policy_check: Callable[[str, Mapping[str, Any]], bool],
                 capability_resolver: Callable[[str, Mapping[str, Any]], Mapping[str, Any]],
                 sandbox_executor: Callable[[Mapping[str, Any], str, Mapping[str, Any]], Mapping[str, Any]],
                 deterministic_verifier: Callable[[Mapping[str, Any], Mapping[str, Any],
                                                    Mapping[str, Any]], Mapping[str, Any]],
                 ledger: SQLiteEvidenceLedger,
                 approval_gate: ApprovalGate | None = None,
                 receipt_key: bytes | None = None) -> None:
        if not re.fullmatch(r"[0-9a-f]{40}", commit_sha):
            raise ValueError("commit_sha must be a full 40-character Git SHA")
        if not principal_id:
            raise ValueError("authenticated principal_id is required")
        key = receipt_key or os.environ.get("DREAMCO_EXECUTION_RECEIPT_HMAC_KEY", "").encode()
        if len(key) < 32:
            raise ValueError("a receipt HMAC key of at least 32 bytes is required")
        if not all(callable(item) for item in
                   (policy_check, capability_resolver, sandbox_executor, deterministic_verifier)):
            raise ValueError("policy, resolver, sandbox, and verifier adapters are mandatory")
        self.commit_sha = commit_sha
        self.principal_id = principal_id
        self.policy_check = policy_check
        self.capability_resolver = capability_resolver
        self.sandbox_executor = sandbox_executor
        self.deterministic_verifier = deterministic_verifier
        self.ledger = ledger
        self.approval_gate = approval_gate
        self.receipt_key = key

    def _receipt(self, *, run_id: str, capability_id: str, inputs_hash: str,
                 outputs_hash: str, verification_hash: str, status: str, latency_ms: float,
                 exit_status: int, failure_code: str | None) -> dict[str, Any]:
        payload = {
            "schema": "dreamco.execution_evidence.v1",
            "run_id": run_id,
            "commit_sha": self.commit_sha,
            "principal_id": self.principal_id,
            "capability_id": capability_id,
            "inputs_hash": inputs_hash,
            "outputs_hash": outputs_hash,
            "verification_hash": verification_hash,
            "latency_ms": latency_ms,
            "exit_status": exit_status,
            "status": status,
            "failure_code": failure_code,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "signature_algorithm": "HMAC-SHA256",
        }
        digest = hashlib.sha256(canonical_json(payload)).hexdigest()
        signature = hmac.new(self.receipt_key, canonical_json({**payload, "receipt_sha256": digest}),
                             hashlib.sha256).hexdigest()
        return {**payload, "receipt_sha256": digest, "receipt_signature": signature}

    def run(self, objective: str, inputs: Mapping[str, Any], *,
            approval_record: Mapping[str, Any] | None = None) -> dict[str, Any]:
        if not isinstance(objective, str) or not objective.strip():
            raise ValueError("objective must be a non-empty string")
        if not isinstance(inputs, Mapping):
            raise ValueError("inputs must be a JSON object")
        input_payload = {"objective": objective, "inputs": dict(inputs)}
        inputs_hash = sha256_json(input_payload)
        run_id = str(uuid.uuid4())
        started = time.perf_counter()
        capability_id = "UNRESOLVED"
        outputs: Mapping[str, Any] = {}
        verification: Mapping[str, Any] = {}
        status, exit_status, failure_code = "FAILED", 1, "execution_failed"
        state = None
        try:
            if self.policy_check(objective, inputs) is not True:
                raise ExecutionBlocked("intent_policy_denied")
            capability = self.capability_resolver(objective, inputs)
            if not isinstance(capability, Mapping):
                raise ExecutionBlocked("capability_resolution_invalid")
            capability_id = str(capability.get("capability_id", ""))
            if not re.fullmatch(r"dreamco\.[a-z0-9_]+", capability_id) or capability.get("enabled") is not True:
                raise ExecutionBlocked("capability_not_registered_or_enabled")
            if capability.get("execution_mode") != "sandbox" or capability.get("network_access") != "disabled":
                raise ExecutionBlocked("capability_sandbox_contract_missing")
            requires_approval = capability.get("requires_approval") is True or capability.get("external_side_effects") is True
            if requires_approval:
                if self.approval_gate is None or approval_record is None:
                    raise ExecutionBlocked("explicit_signed_approval_required")
                self.approval_gate.verify_and_consume(
                    approval_record, principal_id=self.principal_id, capability_id=capability_id,
                    inputs_hash=inputs_hash, commit_sha=self.commit_sha,
                    required_scope=str(capability.get("approval_scope", "external:write")),
                )
            outputs = self.sandbox_executor(capability, objective, inputs)
            if not isinstance(outputs, Mapping):
                raise RuntimeError("sandbox_output_invalid")
            canonical_json(dict(outputs))
            verification = self.deterministic_verifier(capability, outputs, inputs)
            if not isinstance(verification, Mapping) or verification.get("passed") is not True:
                raise RuntimeError("deterministic_verification_failed")
            checks = verification.get("checks")
            if not isinstance(checks, Mapping) or not checks or any(value is not True for value in checks.values()):
                raise RuntimeError("deterministic_verification_check_failed")
            status, exit_status, failure_code = "VERIFIED", 0, None
            state = {"outputs_hash": sha256_json(dict(outputs)),
                     "verification": {"passed": True, "checks": dict(checks)}}
        except ExecutionBlocked as exc:
            status, exit_status, failure_code = "BLOCKED", 1, str(exc)
        except Exception as exc:
            status, exit_status, failure_code = "FAILED", 1, type(exc).__name__

        try:
            outputs_hash = sha256_json(dict(outputs))
        except (TypeError, ValueError):
            outputs = {}
            outputs_hash = sha256_json({})
            status, exit_status, failure_code = "FAILED", 1, "sandbox_output_not_json_serializable"
            state = None
        try:
            verification_hash = sha256_json(dict(verification))
        except (TypeError, ValueError):
            verification = {}
            verification_hash = sha256_json({})
            status, exit_status, failure_code = "FAILED", 1, "verifier_output_not_json_serializable"
            state = None
        latency_ms = round((time.perf_counter() - started) * 1000, 3)
        receipt = self._receipt(
            run_id=run_id, capability_id=capability_id, inputs_hash=inputs_hash,
            outputs_hash=outputs_hash, verification_hash=verification_hash,
            status=status, latency_ms=latency_ms, exit_status=exit_status,
            failure_code=failure_code,
        )
        self.ledger.commit(receipt, state)
        return {**receipt, "outputs": dict(outputs), "verification": dict(verification)}
