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
import math
import os
import re
import sqlite3
import time
import uuid
from contextlib import closing
from datetime import datetime, timedelta, timezone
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
                CREATE TABLE IF NOT EXISTS governed_execution_receipts (
                    run_id TEXT PRIMARY KEY,
                    commit_sha TEXT NOT NULL,
                    capability_id TEXT NOT NULL,
                    inputs_hash TEXT NOT NULL,
                    outputs_hash TEXT NOT NULL,
                    verification_hash TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('VERIFIED','BLOCKED','FAILED')),
                    latency_ms REAL NOT NULL CHECK(latency_ms >= 0),
                    exit_status INTEGER NOT NULL,
                    receipt_sha256 TEXT NOT NULL UNIQUE,
                    receipt_signature TEXT NOT NULL,
                    receipt_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS governed_approval_nonces (
                    nonce TEXT PRIMARY KEY,
                    approval_id TEXT NOT NULL UNIQUE,
                    consumed_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS governed_principal_nonces (
                    nonce TEXT PRIMARY KEY,
                    principal_id TEXT NOT NULL,
                    consumed_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS governed_execution_state (
                    run_id TEXT PRIMARY KEY REFERENCES governed_execution_receipts(run_id),
                    capability_id TEXT NOT NULL,
                    state_sha256 TEXT NOT NULL,
                    state_json TEXT NOT NULL,
                    committed_at TEXT NOT NULL
                );
            )")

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

    def consume_principal_nonce(self, nonce: str, principal_id: str) -> None:
        if not nonce or not principal_id:
            raise ExecutionBlocked("principal_nonce_or_id_missing")
        try:
            with closing(self._connect()) as conn:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    "INSERT INTO governed_principal_nonces(nonce, principal_id, consumed_at) VALUES(?,?,?)",
                    (nonce, principal_id, datetime.now(timezone.utc).isoformat()),
                )
                conn.commit()
        except sqlite3.IntegrityError as exc:
            raise ExecutionBlocked("principal_assertion_replay_detected") from exc

    def commit(self, receipt: Mapping[str, Any], state: Mapping[str, Any] | None = None) -> None:
        """Persist receipt first and successful state atomically in one transaction."""
        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("""
                INSERT INTO governed_execution_receipts (
                    run_id, commit_sha, capability_id, inputs_hash, outputs_hash, verification_hash,
                    status, latency_ms, exit_status, receipt_sha256, receipt_signature, receipt_json, created_at
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                receipt["run_id"], receipt["commit_sha"], receipt["capability_id"],
                receipt["inputs_hash"], receipt["outputs_hash"], receipt["verification_hash"],
                receipt["status"], receipt["latency_ms"], receipt["exit_status"],
                receipt["receipt_sha256"], receipt["receipt_signature"],
                json.dumps(receipt, sort_keys=True), receipt["created_at"],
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

    def list_receipts(self, commit_sha: str, principal_id: str | None = None) -> list[dict[str, Any]]:
        """Read receipts with their independently hashed committed verification state."""
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT r.receipt_json, s.state_json, s.state_sha256
                FROM governed_execution_receipts AS r
                LEFT JOIN governed_execution_state AS s ON s.run_id = r.run_id
                WHERE r.commit_sha = ?
                ORDER BY r.created_at DESC
                """,
                (commit_sha,),
            ).fetchall()
        results: list[dict[str, Any]] = []
        for receipt_json, state_json, state_sha256 in rows:
            receipt = json.loads(receipt_json)
            if principal_id is not None and receipt.get("principal_id") != principal_id:
                continue
            state = json.loads(state_json) if state_json else None
            results.append({"receipt": receipt, "state": state, "state_sha256": state_sha256})
        return results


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


def budget_number_from_usage(usage: Mapping[str, Any], name: str, default: float, *, integer: bool = False) -> float:
    value = usage.get(name, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ExecutionBlocked("execution_usage_attestation_invalid")
    number = float(value)
    if not math.isfinite(number) or number < 0 or (integer and not number.is_integer()):
        raise ExecutionBlocked("execution_usage_attestation_invalid")
    return number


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
                 receipt_key: bytes | None = None,
                 receipt_ttl_seconds: int = 86400) -> None:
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
        if isinstance(receipt_ttl_seconds, bool) or not isinstance(receipt_ttl_seconds, int) or not 60 <= receipt_ttl_seconds <= 604800:
            raise ValueError("receipt_ttl_seconds must be between 60 and 604800")
        self.receipt_key = key
        self.receipt_ttl_seconds = receipt_ttl_seconds

    def _receipt(self, *, run_id: str, capability_id: str, inputs_hash: str,
                 outputs_hash: str, verification_hash: str, status: str, latency_ms: float,
                 exit_status: int, failure_code: str | None) -> dict[str, Any]:
        created_at = datetime.now(timezone.utc)
        expires_at = created_at + timedelta(seconds=self.receipt_ttl_seconds)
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
            "created_at": created_at.isoformat(),
            "expires_at": expires_at.isoformat(),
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
            policy_result = self.policy_check(objective, inputs)
            policy_allowed = policy_result is True or (
                isinstance(policy_result, Mapping) and policy_result.get("allowed") is True
            )
            policy_requires_approval = (
                isinstance(policy_result, Mapping)
                and (policy_result.get("decision") == "approval_required" or policy_result.get("reason") == "approval_required")
            )
            if not policy_allowed and not policy_requires_approval:
                raise ExecutionBlocked("intent_policy_denied")

            capability = self.capability_resolver(objective, inputs)
            if not isinstance(capability, Mapping):
                raise ExecutionBlocked("capability_resolution_invalid")
            capability_id = str(capability.get("capability_id", ""))
            if not re.fullmatch(r"dreamco(?:\\.[a-z0-9_-]+)+", capability_id) or capability.get("enabled") is not True:
                raise ExecutionBlocked("capability_not_registered_or_enabled")

            execution_mode = capability.get("execution_mode")
            network_access = capability.get("network_access")
            requires_approval = capability.get("requires_approval") is True or capability.get("external_side_effects") is True
            trusted_runtime = capability.get("trusted_runtime")
            if execution_mode == "sandbox":
                if network_access != "disabled":
                    raise ExecutionBlocked("capability_sandbox_network_must_be_disabled")
            elif execution_mode == "trusted_deterministic":
                if (
                    trusted_runtime != "buddy.fleet_runtime.FleetExecutor"
                    or network_access != "disabled"
                    or capability.get("external_side_effects") is not False
                    or requires_approval
                ):
                    raise ExecutionBlocked("trusted_deterministic_runtime_contract_invalid")
            elif execution_mode == "approved_adapter":
                if (
                    trusted_runtime != "buddy.capabilities.runtime.Session"
                    or network_access != "adapter_scoped"
                    or capability.get("external_side_effects") is not True
                    or not requires_approval
                    or self.approval_gate is None
                ):
                    raise ExecutionBlocked("approved_adapter_runtime_contract_invalid")
            else:
                raise ExecutionBlocked("capability_execution_mode_unsupported")

            if policy_requires_approval and not requires_approval:
                raise ExecutionBlocked("policy_requires_approval_but_capability_is_not_approvable")

            budget = capability.get("budget", {})
            if not isinstance(budget, Mapping):
                raise ExecutionBlocked("execution_budget_invalid")

            def budget_number(name: str, default: float, *, integer: bool = False) -> float:
                value = budget.get(name, default)
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise ExecutionBlocked("execution_budget_invalid")
                number = float(value)
                if not math.isfinite(number) or number < 0 or (integer and not number.is_integer()):
                    raise ExecutionBlocked("execution_budget_invalid")
                return number

            max_input_bytes = int(budget_number("max_input_bytes", 65536, integer=True))
            max_output_bytes = int(budget_number("max_output_bytes", 65536, integer=True))
            max_latency_ms = budget_number("max_latency_ms", 5000)
            max_steps = int(budget_number("max_steps", 1, integer=True))
            max_cost_usd = budget_number("max_cost_usd", 0.0)
            max_provider_calls = int(budget_number("max_provider_calls", 0, integer=True))
            if len(canonical_json(input_payload)) > max_input_bytes:
                raise ExecutionBlocked("execution_budget_input_bytes_exceeded")

            if requires_approval:
                if self.approval_gate is None or approval_record is None:
                    raise ExecutionBlocked("explicit_signed_approval_required")
                self.approval_gate.verify_and_consume(
                    approval_record, principal_id=self.principal_id, capability_id=capability_id,
                    inputs_hash=inputs_hash, commit_sha=self.commit_sha,
                    required_scope=str(capability.get("approval_scope", "external:write")),
                )
                reference_field = capability.get("approval_reference_input")
                if reference_field and inputs.get(str(reference_field)) != approval_record.get("approval_id"):
                    raise ExecutionBlocked("sandbox_approval_reference_mismatch")

            outputs = self.sandbox_executor(capability, objective, inputs)
            if not isinstance(outputs, Mapping):
                raise RuntimeError("sandbox_output_invalid")
            output_bytes = len(canonical_json(dict(outputs)))
            if output_bytes > max_output_bytes:
                raise ExecutionBlocked("execution_budget_output_bytes_exceeded")

            usage = outputs.get("usage")
            if execution_mode in {"trusted_deterministic", "approved_adapter"}:
                if not isinstance(usage, Mapping):
                    raise ExecutionBlocked("execution_usage_attestation_missing")
                steps = budget_number_from_usage(usage, "steps", 1, integer=True)
                cost_usd = budget_number_from_usage(usage, "cost_usd", 0.0)
                provider_calls = budget_number_from_usage(usage, "provider_calls", 0, integer=True)
                if steps > max_steps:
                    raise ExecutionBlocked("execution_budget_steps_exceeded")
                if cost_usd > max_cost_usd:
                    raise ExecutionBlocked("execution_budget_cost_exceeded")
                if provider_calls > max_provider_calls:
                    raise ExecutionBlocked("execution_budget_provider_calls_exceeded")
                if usage.get("network_access") != network_access:
                    raise ExecutionBlocked("execution_network_attestation_mismatch")

            elapsed_ms = (time.perf_counter() - started) * 1000
            if elapsed_ms > max_latency_ms:
                raise ExecutionBlocked("execution_budget_latency_exceeded")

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
