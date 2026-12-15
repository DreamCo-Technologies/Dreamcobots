"""Standalone HTTP host for Buddy's governed runtime.

The web host must sign every request-bound OAuth principal assertion. This
service never accepts a caller-supplied principal_id or commit SHA.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from buddy.orchestrator.master_frontier_engine import (
    ApprovalGate,
    ExecutionBlocked,
    SQLiteEvidenceLedger,
    sha256_json,
    verify_execution_receipt,
)
from buddy.orchestrator.runtime_adapters import FleetRuntimeBindings, verify_principal_assertion

app = FastAPI(title="Buddy Governed Runtime", version="1.0.0")


class RuntimeEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    principal_assertion: dict[str, Any]
    request: dict[str, Any]


def _commit_sha() -> str:
    value = os.environ.get("BUDDY_RUNTIME_COMMIT_SHA", "")
    if not re.fullmatch(r"[0-9a-f]{40}", value):
        raise HTTPException(status_code=503, detail="runtime_commit_sha_not_configured")
    return value


def _ledger() -> SQLiteEvidenceLedger:
    path = os.environ.get("BUDDY_EVIDENCE_DB", "artifacts/telemetry/buddy_evidence.db")
    return SQLiteEvidenceLedger(path)


def _receipt_key() -> bytes:
    key = os.environ.get("DREAMCO_EXECUTION_RECEIPT_HMAC_KEY", "").encode()
    if len(key) < 32:
        raise HTTPException(status_code=503, detail="execution_receipt_signing_key_not_configured")
    return key


def _approval_gate(ledger: SQLiteEvidenceLedger) -> ApprovalGate | None:
    raw = os.environ.get("BUDDY_APPROVAL_TRUSTED_KEYS_JSON", "")
    if not raw:
        return None
    try:
        data = json.loads(raw)
        trusted = {
            key_id: (str(value["path"]), str(value["fingerprint_sha256"]))
            for key_id, value in data.items()
        }
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=503, detail="approval_trust_configuration_invalid") from exc
    return ApprovalGate(ledger, trusted) if trusted else None


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "service": "buddy-governed-runtime", "commit_sha": _commit_sha()}


@app.post("/v1/execute")
def execute(envelope: RuntimeEnvelope) -> dict[str, Any]:
    commit_sha = _commit_sha()
    ledger = _ledger()
    request_payload = envelope.request
    try:
        principal_id = verify_principal_assertion(
            envelope.principal_assertion, request_payload, ledger
        )
        if set(request_payload) - {"objective", "inputs", "approval_record"}:
            raise ExecutionBlocked("runtime_request_has_unrecognized_fields")
        objective = request_payload.get("objective")
        inputs = request_payload.get("inputs")
        if not isinstance(objective, str) or not isinstance(inputs, dict):
            raise ExecutionBlocked("runtime_request_shape_invalid")
        bindings = FleetRuntimeBindings(
            principal_id=principal_id,
            commit_sha=commit_sha,
            ledger=ledger,
            receipt_key=_receipt_key(),
            approval_gate=_approval_gate(ledger),
        )
        result = bindings.engine.run(
            objective,
            inputs,
            approval_record=request_payload.get("approval_record"),
        )
        return result
    except ExecutionBlocked as exc:
        raise HTTPException(status_code=403, detail={"status": "BLOCKED", "reason": str(exc)}) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail="governed_runtime_unavailable") from exc


@app.post("/v1/evidence")
def evidence(envelope: RuntimeEnvelope) -> dict[str, Any]:
    current_sha = _commit_sha()
    ledger = _ledger()
    try:
        principal_id = verify_principal_assertion(
            envelope.principal_assertion, envelope.request, ledger
        )
        if set(envelope.request) != {"commit_sha"} or envelope.request.get("commit_sha") != current_sha:
            raise ExecutionBlocked("evidence_request_not_bound_to_current_main_sha")
        key = _receipt_key()
        now = datetime.now(timezone.utc)
        valid: list[dict[str, Any]] = []
        for item in ledger.list_receipts(current_sha, principal_id):
            receipt = item["receipt"]
            state = item["state"]
            if not verify_execution_receipt(receipt, key):
                continue
            if receipt.get("status") != "VERIFIED" or receipt.get("exit_status") != 0:
                continue
            if receipt.get("commit_sha") != current_sha or receipt.get("principal_id") != principal_id:
                continue
            try:
                expiry = datetime.fromisoformat(str(receipt["expires_at"]).replace("Z", "+00:00"))
                created = datetime.fromisoformat(str(receipt["created_at"]).replace("Z", "+00:00"))
            except (KeyError, ValueError, TypeError):
                continue
            if expiry.tzinfo is None or created.tzinfo is None or expiry <= now or created > now:
                continue
            if state is None or not isinstance(state, dict):
                continue
            if item.get("state_sha256") != sha256_json(state):
                continue
            if state.get("outputs_hash") != receipt.get("outputs_hash"):
                continue
            verification = state.get("verification")
            if not isinstance(verification, dict) or sha256_json(verification) != receipt.get("verification_hash"):
                continue
            checks = verification.get("checks")
            if verification.get("passed") is not True or not isinstance(checks, dict) or not checks:
                continue
            if any(value is not True for value in checks.values()):
                continue
            valid.append({
                "run_id": receipt["run_id"],
                "capability_id": receipt["capability_id"],
                "commit_sha": receipt["commit_sha"],
                "created_at": receipt["created_at"],
                "expires_at": receipt["expires_at"],
                "latency_ms": receipt["latency_ms"],
                "receipt_sha256": receipt["receipt_sha256"],
                "signature_verified": True,
                "verification_checks": checks,
            })
        return {
            "schema": "dreamco.command_center_execution_evidence.v1",
            "status": "GREEN" if valid else "BLOCKED_NO_VALID_CURRENT_MAIN_EVIDENCE",
            "current_main_sha": current_sha,
            "principal_id": principal_id,
            "checked_at": now.isoformat(),
            "valid_receipt_count": len(valid),
            "evidence": valid,
        }
    except ExecutionBlocked as exc:
        raise HTTPException(status_code=403, detail={"status": "BLOCKED", "reason": str(exc)}) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail="evidence_verification_unavailable") from exc
