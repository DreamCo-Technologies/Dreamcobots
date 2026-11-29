"""Fail-closed Ed25519 run-ticket verification shared by Model Foundry entrypoints."""
from __future__ import annotations

import base64
import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any


MAX_TICKET_TTL_SECONDS = 12 * 60 * 60


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def verify_run_ticket(
    ticket_path: Path,
    signature_path: Path,
    public_key_path: Path,
    manifest_path: Path,
    teacher_policy_path: Path,
    *,
    expected_run_mode: str,
    expected_model_id: str | None = None,
    expected_division_id: str | None = None,
    expected_backbone_id: str | None = None,
    expected_backbone_revision: str | None = None,
    expected_commit_sha: str | None = None,
    max_token_budget: int | None = None,
    now: int | None = None,
) -> dict[str, Any]:
    """Verify ticket signature, expiry, source bindings and default-deny teacher policy.

    The ticket must be signed by the same trusted Ed25519 key that the caller
    uses for the authorization flow. Callers must supply the exact expected
    run mode; optional model/division/backbone/commit constraints narrow it.
    """
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        from cryptography.hazmat.primitives.serialization import load_pem_public_key
    except ImportError as exc:
        raise RuntimeError("Install cryptography to verify Foundry run tickets") from exc

    payload = json.loads(ticket_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise PermissionError("run ticket must be a JSON object")
    key = load_pem_public_key(public_key_path.read_bytes())
    if not isinstance(key, Ed25519PublicKey):
        raise PermissionError("run ticket trust key must be Ed25519")
    signature = base64.b64decode(
        signature_path.read_text(encoding="ascii").strip(), validate=True
    )
    key.verify(signature, canonical_json(payload))

    if payload.get("schema") != "dreamco.foundry.run_ticket.v1":
        raise PermissionError("unsupported run-ticket schema")
    current = int(time.time()) if now is None else int(now)
    issued = payload.get("issued_at")
    expires = payload.get("expires_at")
    if not isinstance(issued, int) or not isinstance(expires, int):
        raise PermissionError("run ticket requires integer issued_at and expires_at")
    if issued > current + 60 or expires <= current or expires <= issued:
        raise PermissionError("run ticket is expired or has an invalid issue time")
    if expires - issued > MAX_TICKET_TTL_SECONDS:
        raise PermissionError("run ticket exceeds the 12-hour maximum lifetime")

    commit = payload.get("git_commit_sha")
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise PermissionError("run ticket requires an exact 40-character source commit")
    if expected_commit_sha and commit != expected_commit_sha:
        raise PermissionError("run ticket source commit does not match this checkout")
    if payload.get("manifest_sha256") != sha256_file(manifest_path):
        raise PermissionError("run ticket dataset-manifest binding mismatch")
    if payload.get("teacher_policy_sha256") != sha256_file(teacher_policy_path):
        raise PermissionError("run ticket teacher-policy binding mismatch")
    if payload.get("run_mode") != expected_run_mode:
        raise PermissionError("run ticket does not authorize this run mode")

    bindings = {
        "target_model_id": expected_model_id,
        "division_id": expected_division_id,
        "backbone_id": expected_backbone_id,
        "backbone_revision": expected_backbone_revision,
    }
    for field, expected in bindings.items():
        if expected is not None and payload.get(field) != expected:
            raise PermissionError(f"run ticket {field} binding mismatch")

    budget = payload.get("max_token_budget")
    if not isinstance(budget, int) or budget <= 0:
        raise PermissionError("run ticket requires a positive integer token budget")
    if max_token_budget is not None and budget > max_token_budget:
        raise PermissionError("run ticket token budget exceeds the caller's limit")
    if not isinstance(payload.get("approval_reference"), str) or not payload["approval_reference"].strip():
        raise PermissionError("run ticket requires an approval reference")

    teacher_ids = payload.get("approved_teacher_ids")
    if not isinstance(teacher_ids, list) or any(not isinstance(item, str) or not item.strip() for item in teacher_ids):
        raise PermissionError("run ticket approved_teacher_ids must be a list of non-empty IDs")
    policy = json.loads(teacher_policy_path.read_text(encoding="utf-8"))
    if policy.get("schema") != "dreamco.buddy_teacher_permissions.v1" or policy.get("default") != "DENY":
        raise PermissionError("teacher permission ledger must use the default-deny schema")
    approved = policy.get("approved_teachers")
    if not isinstance(approved, list):
        raise PermissionError("teacher permission ledger is malformed")
    allowed_ids = {
        item.get("teacher_id") for item in approved
        if isinstance(item, dict)
        and item.get("commercial_training") is True
        and item.get("distillation") is True
    }
    if any(teacher_id not in allowed_ids for teacher_id in teacher_ids):
        raise PermissionError("run ticket contains an unapproved teacher")
    return {
        "verified": True,
        "run_mode": expected_run_mode,
        "source_commit": commit,
        "manifest_sha256": payload["manifest_sha256"],
        "teacher_policy_sha256": payload["teacher_policy_sha256"],
        "max_token_budget": budget,
        "approved_teacher_ids": teacher_ids,
        "expires_at": expires,
    }
