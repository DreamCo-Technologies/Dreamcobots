"""Canonical adapters for Buddy's governed execution spine.

The authenticated web host supplies a short-lived HMAC-signed OAuth principal
assertion. This module binds it to the canonical FleetExecutor manifests,
approval policy, Docker candidate sandbox, and host-issued Session grants.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import time
from pathlib import Path
from threading import Lock
from typing import Any, Mapping

from buddy.capabilities.runtime import Adapter, Session
from buddy.fleet_runtime import permissions
from buddy.fleet_runtime.executor import FleetExecutor, guardrail
from buddy.orchestrator.master_frontier_engine import (
    ApprovalGate,
    ExecutionBlocked,
    MasterFrontierEngine,
    SQLiteEvidenceLedger,
    canonical_json,
    sha256_json,
)

_SECRET_KEY = re.compile(
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|"
    r"\\b(?:sk|gh[pousr]|github_pat|xox[baprs])[-_][A-Za-z0-9_-]{16,}\\b|"
    r"\\bAKIA[0-9A-Z]{16}\\b|"
    r"\\bBearer\\s+[A-Za-z0-9._-]{16,}",
    re.IGNORECASE,
)
_SECRET_FIELD_NAMES = {
    "api_key", "access_token", "refresh_token", "client_secret", "password",
    "private_key", "authorization", "cookie", "session_token", "secret",
}
_PRINCIPAL_SOURCE = "server.oauth.getAuthenticatedOAuthIdentity"


def _owner_id(provider: str, subject: str) -> str:
    digest = hashlib.sha256(f"{provider}:{subject}".encode("utf-8")).hexdigest()[:48]
    return f"oauth_{digest}"


def verify_principal_assertion(
    assertion: Mapping[str, Any],
    request_payload: Mapping[str, Any],
    ledger: SQLiteEvidenceLedger,
    *,
    key: bytes | None = None,
    now: int | None = None,
) -> str:
    """Verify the server-signed, request-bound OAuth principal and consume its nonce."""
    required = {
        "schema", "provider", "subject", "owner_id", "issued_at", "expires_at",
        "nonce", "source", "request_hash", "signature",
    }
    if not isinstance(assertion, Mapping) or set(assertion) != required:
        raise ExecutionBlocked("principal_assertion_shape_invalid")
    if assertion.get("schema") != "dreamco.authenticated_principal.v1":
        raise ExecutionBlocked("principal_assertion_schema_unsupported")
    provider, subject = assertion.get("provider"), assertion.get("subject")
    if provider not in {"google", "apple"} or not isinstance(subject, str) or not subject.strip():
        raise ExecutionBlocked("principal_identity_invalid")
    if assertion.get("source") != _PRINCIPAL_SOURCE:
        raise ExecutionBlocked("principal_identity_source_untrusted")
    owner_id = _owner_id(provider, subject)
    if assertion.get("owner_id") != owner_id:
        raise ExecutionBlocked("principal_owner_binding_mismatch")
    issued_at, expires_at = assertion.get("issued_at"), assertion.get("expires_at")
    current = int(time.time()) if now is None else now
    if (
        isinstance(issued_at, bool) or not isinstance(issued_at, int)
        or isinstance(expires_at, bool) or not isinstance(expires_at, int)
        or issued_at > current + 30 or expires_at <= current
        or expires_at <= issued_at or expires_at - issued_at > 90
    ):
        raise ExecutionBlocked("principal_assertion_expired_or_invalid")
    nonce = assertion.get("nonce")
    if not isinstance(nonce, str) or len(nonce) < 16:
        raise ExecutionBlocked("principal_assertion_nonce_invalid")
    if assertion.get("request_hash") != sha256_json(dict(request_payload)):
        raise ExecutionBlocked("principal_assertion_request_binding_mismatch")
    secret = key or os.environ.get("BUDDY_GOVERNED_RUNTIME_IDENTITY_HMAC_KEY", "").encode()
    if not isinstance(secret, bytes) or len(secret) < 32:
        raise ExecutionBlocked("principal_assertion_verification_key_unavailable")
    payload = {name: value for name, value in assertion.items() if name != "signature"}
    expected = hmac.new(secret, canonical_json(payload), hashlib.sha256).hexdigest()
    supplied = assertion.get("signature")
    if not isinstance(supplied, str) or not hmac.compare_digest(expected, supplied):
        raise ExecutionBlocked("principal_assertion_signature_invalid")
    ledger.consume_principal_nonce(nonce, owner_id)
    return owner_id


def contains_secret_material(value: Any) -> bool:
    """Conservatively detect credential-bearing output before it leaves the adapter."""
    if isinstance(value, Mapping):
        for key, child in value.items():
            if str(key).strip().lower().replace("-", "_") in _SECRET_FIELD_NAMES:
                return True
            if contains_secret_material(child):
                return True
        return False
    if isinstance(value, (list, tuple)):
        return any(contains_secret_material(item) for item in value)
    if isinstance(value, str):
        return bool(_SECRET_KEY.search(value))
    return False


def validate_candidate_path(root: str | Path, relative_path: str) -> Path:
    """Resolve a candidate strictly beneath the approved candidate root."""
    base = Path(root).resolve(strict=True)
    raw = Path(relative_path)
    if raw.is_absolute() or not relative_path.strip() or ".." in raw.parts:
        raise ExecutionBlocked("candidate_path_traversal_blocked")
    current = base
    for part in raw.parts:
        current = current / part
        if current.is_symlink():
            raise ExecutionBlocked("candidate_symlink_blocked")
    resolved = current.resolve(strict=True)
    if base not in resolved.parents or not resolved.is_dir():
        raise ExecutionBlocked("candidate_path_outside_approved_root")
    return resolved


def assert_no_untrusted_tool_instructions(inputs: Mapping[str, Any]) -> None:
    forbidden = {
        "tool_calls", "tool_instructions", "commands", "shell", "exec",
        "external_action", "candidate_path", "session_grant_ref",
    }
    if any(key in inputs for key in forbidden):
        raise ExecutionBlocked("untrusted_tool_instruction_field_blocked")


class SessionApprovalBroker:
    """One-use bridge to the canonical host-paired Buddy capability Session.

    The host may call issue_after_user_confirmation only after its authenticated
    approval UI has displayed the exact action and arguments to the user.
    """

    def __init__(self, session: Session, adapter: Adapter):
        if session.adapter is not adapter:
            raise ValueError("session must be bound to the supplied trusted adapter")
        self.session = session
        self.adapter = adapter
        self._grants: dict[str, tuple[str, bytes, Any]] = {}
        self._lock = Lock()

    def _action(self, action_id: str):
        actions = self.adapter.discover()
        if len({action.id for action in actions}) != len(actions):
            raise ExecutionBlocked("adapter_duplicate_action_ids")
        return next((action for action in actions if action.id == action_id), None)

    def issue_after_user_confirmation(self, action_id: str, arguments: dict[str, Any], ttl: float = 60) -> str:
        if not self.session.paired():
            raise ExecutionBlocked("adapter_pairing_required")
        action = self._action(action_id)
        if action is None or action.level != "external_side_effect":
            raise ExecutionBlocked("adapter_action_not_registered_or_not_approvable")
        frozen = json.loads(json.dumps(arguments, allow_nan=False))
        grant = self.session.approve(action_id, frozen, ttl=ttl)
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._grants[token] = (action_id, canonical_json(frozen), grant)
        return token

    def validate(self, token: str, action_id: str, arguments: Mapping[str, Any]) -> bool:
        with self._lock:
            record = self._grants.get(token)
        return bool(
            record and record[0] == action_id
            and hmac.compare_digest(record[1], canonical_json(dict(arguments)))
            and self.session.paired()
        )

    def execute(self, token: str, action_id: str, arguments: Mapping[str, Any]) -> dict[str, Any]:
        with self._lock:
            record = self._grants.pop(token, None)
        if not record or record[0] != action_id or not hmac.compare_digest(
            record[1], canonical_json(dict(arguments))
        ):
            raise ExecutionBlocked("host_session_grant_missing_mismatched_or_replayed")
        result = self.session.step(action_id, dict(arguments), grant=record[2])
        if result.get("status") != "verified" or result.get("executed") is not True:
            raise ExecutionBlocked("host_session_action_not_verified")
        return {
            "status": "verified",
            "executed": True,
            "adapter_id": self.adapter.id,
            "action_id": action_id,
            "output_hash": sha256_json(result),
            "usage": {
                "steps": 1,
                "cost_usd": 0.0,
                "provider_calls": 0,
                "network_access": "adapter_scoped",
            },
        }


class FleetRuntimeBindings:
    """Bind the governed engine to canonical Buddy runtime services."""

    def __init__(
        self,
        *,
        principal_id: str,
        commit_sha: str,
        ledger: SQLiteEvidenceLedger,
        receipt_key: bytes,
        registry_path: str | Path | None = None,
        candidate_root: str | Path | None = None,
        fleet: FleetExecutor | None = None,
        approval_gate: ApprovalGate | None = None,
        session_broker: SessionApprovalBroker | None = None,
    ) -> None:
        if not re.fullmatch(r"oauth_[0-9a-f]{48}", principal_id):
            raise ExecutionBlocked("principal_id_must_be_canonical_oauth_owner_key")
        self.principal_id = principal_id
        self.root = Path(__file__).resolve().parents[2]
        path = Path(registry_path) if registry_path else self.root / "config/governed-capability-registry.json"
        registry = json.loads(path.read_text(encoding="utf-8"))
        if registry.get("schema") != "dreamco.governed_capability_registry.v1":
            raise ExecutionBlocked("governed_capability_registry_schema_invalid")
        records = registry.get("capabilities")
        if not isinstance(records, list):
            raise ExecutionBlocked("governed_capability_registry_missing")
        self.capabilities = {row.get("capabilityId"): row for row in records if isinstance(row, dict)}
        if len(self.capabilities) != len(records) or not self.capabilities:
            raise ExecutionBlocked("governed_capability_registry_duplicate_or_empty")
        self.fleet = fleet or FleetExecutor(
            env={"DREAMCO_FLEET_LIVE_MODEL": "0"},
            customizations={},
        )
        self.candidate_root = Path(candidate_root) if candidate_root else self.root / "artifacts/capability-candidates"
        self.approval_gate = approval_gate
        self.session_broker = session_broker
        self._manifest_cache: dict[str, dict[str, Any]] = {}
        self._engine_by_capability = {
            row["contract"].get("engine"): row
            for row in records
            if row.get("contract", {}).get("executionMode") == "trusted_deterministic"
        }
        self.engine = MasterFrontierEngine(
            commit_sha=commit_sha,
            principal_id=principal_id,
            policy_check=self.policy_check,
            capability_resolver=self.capability_resolver,
            sandbox_executor=self.sandbox_executor,
            deterministic_verifier=self.deterministic_verifier,
            ledger=ledger,
            approval_gate=approval_gate,
            receipt_key=receipt_key,
        )

    def _fleet_context(self, engine_name: str, inputs: Mapping[str, Any]):
        entry = self._engine_by_capability.get(engine_name)
        if not entry or entry.get("enabled", True) is not True:
            raise ExecutionBlocked("fleet_engine_not_registered")
        requested_id = inputs.get("capability_id")
        if requested_id is not None and requested_id != entry["capabilityId"]:
            raise ExecutionBlocked("requested_capability_id_mismatch")
        requested_slug = inputs.get("bot_slug")
        candidates = [requested_slug] if requested_slug else sorted(self.fleet.bots)
        for slug in candidates:
            compact = self.fleet.bots.get(slug)
            if not isinstance(compact, dict):
                continue
            if compact.get("engine") != engine_name or compact.get("run") != "allowed":
                continue
            if compact.get("ceiling") not in {"sandbox", "plan_only"}:
                continue
            manifest = self._manifest_cache.get(slug)
            if manifest is None:
                manifest = self.fleet.manifest(slug)
                self._manifest_cache[slug] = manifest
            if manifest.get("run_policy") != "allowed" or manifest.get("enabled") is False:
                continue
            if manifest.get("engine") != engine_name:
                continue
            return entry, manifest
        raise ExecutionBlocked("no_enabled_canonical_bot_manifest_for_engine")

    def policy_check(self, objective: str, inputs: Mapping[str, Any]):
        engine_name = inputs.get("engine")
        if engine_name in self._engine_by_capability:
            try:
                _, manifest = self._fleet_context(str(engine_name), inputs)
            except ExecutionBlocked:
                return False
            action_level = inputs.get("action_level", "sandbox")
            if action_level != "sandbox":
                return permissions.decide(manifest["permissions"]["ceiling"], str(action_level))
            verdict = guardrail(f"{objective} {json.dumps(dict(inputs), sort_keys=True, default=str)}")
            if verdict.get("allowed") is not True:
                return False
            return permissions.decide(manifest["permissions"]["ceiling"], "sandbox")
        if inputs.get("capability_id") == "dreamco.sandbox.candidate_test":
            verdict = guardrail(objective)
            if verdict.get("allowed") is not True:
                return False
            return permissions.decide("sandbox", "sandbox")
        if inputs.get("capability_id") == "dreamco.adapter.session_action":
            if self.session_broker is None:
                return False
            return permissions.decide("plan_only", "external_side_effect")
        return False

    def capability_resolver(self, objective: str, inputs: Mapping[str, Any]) -> Mapping[str, Any]:
        engine_name = inputs.get("engine")
        if engine_name in self._engine_by_capability:
            entry, manifest = self._fleet_context(str(engine_name), inputs)
            task_input = inputs.get("task_input")
            if not isinstance(task_input, Mapping):
                raise ExecutionBlocked("fleet_task_input_must_be_object")
            allowed = set(entry["contract"].get("allowedInputKeys", []))
            if any(key not in allowed for key in task_input):
                raise ExecutionBlocked("fleet_input_key_not_allowed")
            assert_no_untrusted_tool_instructions(task_input)
            assert_no_untrusted_tool_instructions(inputs)
            return {
                "capability_id": entry["capabilityId"],
                "enabled": True,
                "execution_mode": "trusted_deterministic",
                "trusted_runtime": "buddy.fleet_runtime.FleetExecutor",
                "network_access": "disabled",
                "requires_approval": False,
                "external_side_effects": False,
                "engine": engine_name,
                "manifest_slug": manifest["slug"],
                "permission_ceiling": manifest["permissions"]["ceiling"],
                "budget": entry["contract"]["budget"],
            }

        capability_id = inputs.get("capability_id")
        if capability_id == "dreamco.sandbox.candidate_test":
            entry = self.capabilities[capability_id]
            required = ("candidate_path", "image", "approval_reference")
            if any(not isinstance(inputs.get(key), str) or not inputs[key].strip() for key in required):
                raise ExecutionBlocked("candidate_test_inputs_missing")
            candidate = validate_candidate_path(self.candidate_root, inputs["candidate_path"])
            return {
                "capability_id": capability_id,
                "enabled": True,
                "execution_mode": "sandbox",
                "trusted_runtime": "tools.run_capability_sandbox.execute",
                "network_access": "disabled",
                "requires_approval": True,
                "external_side_effects": False,
                "approval_scope": entry["contract"]["approvalScope"],
                "approval_reference_input": entry["contract"]["approvalReferenceInput"],
                "candidate_path": str(candidate),
                "image": inputs["image"],
                "timeout": int(inputs.get("timeout", 180)),
                "budget": entry["contract"]["budget"],
            }

        if capability_id == "dreamco.adapter.session_action":
            if self.session_broker is None:
                raise ExecutionBlocked("canonical_session_approval_service_unavailable")
            action_id = inputs.get("session_action_id")
            arguments = inputs.get("session_action_arguments")
            grant_ref = inputs.get("session_grant_ref")
            if not isinstance(action_id, str) or not isinstance(arguments, Mapping) or not isinstance(grant_ref, str):
                raise ExecutionBlocked("session_action_inputs_invalid")
            action = self.session_broker._action(action_id)
            if action is None or action.level != "external_side_effect":
                raise ExecutionBlocked("session_action_not_registered_or_not_approvable")
            if not self.session_broker.validate(grant_ref, action_id, arguments):
                raise ExecutionBlocked("session_action_grant_invalid")
            entry = self.capabilities[capability_id]
            return {
                "capability_id": capability_id,
                "enabled": True,
                "execution_mode": "approved_adapter",
                "trusted_runtime": "buddy.capabilities.runtime.Session",
                "network_access": "adapter_scoped",
                "requires_approval": True,
                "external_side_effects": True,
                "approval_scope": entry["contract"]["approvalScope"],
                "budget": entry["contract"]["budget"],
                "action_id": action_id,
            }
        raise ExecutionBlocked("capability_not_in_governed_registry")

    def sandbox_executor(self, capability: Mapping[str, Any], objective: str, inputs: Mapping[str, Any]) -> Mapping[str, Any]:
        mode = capability.get("execution_mode")
        if mode == "trusted_deterministic":
            result = self.fleet.run(
                str(capability["manifest_slug"]),
                {"objective": objective, "input": dict(inputs["task_input"]), "action_level": "sandbox"},
                stamp=False,
            )
            if contains_secret_material(result):
                raise ExecutionBlocked("secret_exposure_blocked")
            if result.get("mode") != "offline_deterministic" or result.get("live_external_action_taken") is not False:
                raise ExecutionBlocked("offline_deterministic_runtime_contract_violated")
            output = dict(result)
            output["usage"] = {
                "steps": 1, "cost_usd": 0.0, "provider_calls": 0,
                "network_access": "disabled",
            }
            if len(canonical_json(output)) > int(capability["budget"]["max_output_bytes"]):
                raise ExecutionBlocked("execution_budget_output_bytes_exceeded")
            return output

        if mode == "sandbox" and capability.get("trusted_runtime") == "tools.run_capability_sandbox.execute":
            from tools.run_capability_sandbox import execute

            result = execute(
                Path(str(capability["candidate_path"])),
                str(capability["image"]),
                str(inputs["approval_reference"]),
                timeout=int(capability.get("timeout", 180)),
            )
            if contains_secret_material(result):
                raise ExecutionBlocked("sandbox_secret_exposure_blocked")
            evidence_key = os.environ.get("BUDDY_SANDBOX_EVIDENCE_HMAC_KEY", "").encode()
            if len(evidence_key) < 32 or result.get("attestation_status") != "hmac_signed":
                raise ExecutionBlocked("sandbox_attestation_signature_unavailable")
            signature = result.get("hmac_sha256")
            unsigned = {key: value for key, value in result.items() if key != "hmac_sha256"}
            expected = hmac.new(evidence_key, canonical_json(unsigned), hashlib.sha256).hexdigest()
            if not isinstance(signature, str) or not hmac.compare_digest(expected, signature):
                raise ExecutionBlocked("sandbox_attestation_signature_invalid")
            return {
                **result,
                "attestation_verified": True,
                "usage": {
                    "steps": 1, "cost_usd": 0.0, "provider_calls": 0,
                    "network_access": "disabled",
                },
            }

        if mode == "approved_adapter" and self.session_broker is not None:
            return self.session_broker.execute(
                str(inputs["session_grant_ref"]),
                str(inputs["session_action_id"]),
                inputs["session_action_arguments"],
            )
        raise ExecutionBlocked("runtime_adapter_not_available")

    @staticmethod
    def deterministic_verifier(capability: Mapping[str, Any], outputs: Mapping[str, Any],
                               inputs: Mapping[str, Any]) -> Mapping[str, Any]:
        mode = capability.get("execution_mode")
        if mode == "trusted_deterministic":
            result = outputs.get("result")
            checks = {
                "status_ok": outputs.get("status") == "ok",
                "offline_mode": outputs.get("mode") == "offline_deterministic",
                "no_live_external_action": outputs.get("live_external_action_taken") is False,
                "result_object": isinstance(result, Mapping) and result.get("status") == "ok",
                "evidence_present": isinstance(outputs.get("evidence"), Mapping),
                "zero_cost": isinstance(outputs.get("usage"), Mapping) and outputs["usage"].get("cost_usd") == 0.0,
                "no_provider_calls": isinstance(outputs.get("usage"), Mapping) and outputs["usage"].get("provider_calls") == 0,
            }
        elif mode == "sandbox":
            checks = {
                "sandbox_exit_zero": outputs.get("exit_code") == 0 and outputs.get("execution_status") == "passed",
                "sandbox_attestation_verified": outputs.get("attestation_verified") is True,
                "network_disabled": isinstance(outputs.get("command_policy"), Mapping) and outputs["command_policy"].get("network") == "none",
                "read_only_candidate": isinstance(outputs.get("command_policy"), Mapping) and outputs["command_policy"].get("filesystem") == "read_only_candidate",
                "capabilities_dropped": isinstance(outputs.get("command_policy"), Mapping) and outputs["command_policy"].get("capabilities") == "all_dropped",
                "candidate_digest_present": bool(re.fullmatch(r"[0-9a-f]{64}", str(outputs.get("candidate_sha256", "")))),
                "stdout_digest_present": bool(re.fullmatch(r"[0-9a-f]{64}", str(outputs.get("stdout_sha256", "")))),
                "stderr_digest_present": bool(re.fullmatch(r"[0-9a-f]{64}", str(outputs.get("stderr_sha256", "")))),
            }
        else:
            checks = {
                "session_action_verified": outputs.get("status") == "verified",
                "session_action_executed": outputs.get("executed") is True,
                "session_action_digest_present": bool(re.fullmatch(r"[0-9a-f]{64}", str(outputs.get("output_hash", "")))),
            }
        return {"passed": all(checks.values()), "checks": checks}
