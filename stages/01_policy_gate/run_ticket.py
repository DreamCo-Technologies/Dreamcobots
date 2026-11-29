"""Ed25519 signed, short-lived authorization tickets for one exact training run."""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from manifest_signer import canonical_bytes, load_private_key, load_public_key, verify_envelope


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_teacher_permissions(policy_path: Path, requested: list[str]) -> str:
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    if policy.get("default_action") != "DENY":
        raise PermissionError("FAIL-CLOSED: teacher policy default_action must be DENY")
    approved = {item["teacher_id"]: item for item in policy.get("approved_teachers", [])}
    blocked = policy.get("blocked_teachers", [])
    for teacher_id in requested:
        for rule in blocked:
            if fnmatch.fnmatchcase(teacher_id, rule["teacher_pattern"]):
                raise PermissionError(f"FAIL-CLOSED: teacher {teacher_id} blocked: {rule['reason']}")
        entry = approved.get(teacher_id)
        if not entry or entry.get("commercial_training_allowed") is not True or entry.get("distillation_allowed") is not True:
            raise PermissionError(f"FAIL-CLOSED: teacher {teacher_id} lacks explicit commercial training and distillation permission")
        if entry.get("review_status") not in {"owner_attested", "contract_verified", "legal_reviewed"}:
            raise PermissionError(f"FAIL-CLOSED: teacher {teacher_id} rights review is not completed")
    return sha256_file(policy_path)


def ticket_payload(*, commit: str, target: str, division_id: str, backbone: str,
                   run_mode: str, manifest_id: str, manifest_hash: str,
                   teacher_policy_hash: str, teacher_ids: list[str], max_tokens: int,
                   issued: datetime, expires: datetime, approval_ref: str) -> dict[str, Any]:
    if len(commit) != 40 or any(c not in "0123456789abcdef" for c in commit.lower()):
        raise ValueError("ticket must bind to a full 40-character Git commit SHA")
    if not target or not division_id or not backbone or not approval_ref:
        raise ValueError("target model, division, backbone and human run approval reference are required")
    if run_mode not in {"pretrain", "sft", "dpo", "lora_adapter", "qlora", "distill", "grpo"}:
        raise ValueError("unsupported run_mode")
    if max_tokens <= 0:
        raise ValueError("max_token_budget must be positive")
    if expires <= issued or expires - issued > timedelta(hours=12):
        raise ValueError("ticket TTL must be positive and no longer than 12 hours")
    return {
        "schema_version": "1.0.0",
        "ticket_id": "DRMC-" + uuid.uuid4().hex[:12].upper(),
        "issued_at_utc": issued.isoformat(),
        "expires_at_utc": expires.isoformat(),
        "git_commit_sha": commit.lower(),
        "target_model_id": target,
        "division_id": division_id,
        "backbone_id": backbone,
        "run_mode": run_mode,
        "manifest_id": manifest_id,
        "manifest_sha256": manifest_hash,
        "teacher_policy_sha256": teacher_policy_hash,
        "approved_teacher_ids": sorted(set(teacher_ids)),
        "max_token_budget": max_tokens,
        "run_approval_ref": approval_ref,
        "commercial_sale_cleared": False,
    }


def sign_ticket(payload: dict[str, Any], private_key: Ed25519PrivateKey) -> dict[str, Any]:
    body = canonical_bytes(payload)
    return {"payload": payload, "ticket_sha256": hashlib.sha256(body).hexdigest(),
            "signature": private_key.sign(body).hex(), "signature_algorithm": "Ed25519"}


def verify_ticket(envelope: dict[str, Any], public_key: Ed25519PublicKey, *,
                  expected_commit: str, manifest_hash: str, teacher_policy_hash: str,
                  target_model_id: str, division_id: str, backbone_id: str,
                  run_mode: str, now: datetime | None = None) -> dict[str, Any]:
    payload = envelope.get("payload")
    if not isinstance(payload, dict):
        raise PermissionError("FAIL-CLOSED: missing ticket payload")
    body = canonical_bytes(payload)
    if hashlib.sha256(body).hexdigest() != envelope.get("ticket_sha256"):
        raise PermissionError("FAIL-CLOSED: ticket digest mismatch")
    try:
        public_key.verify(bytes.fromhex(envelope["signature"]), body)
    except Exception as exc:
        raise PermissionError("FAIL-CLOSED: invalid ticket signature") from exc
    current = now or datetime.now(timezone.utc)
    issued = datetime.fromisoformat(payload["issued_at_utc"])
    expires = datetime.fromisoformat(payload["expires_at_utc"])
    if issued.tzinfo is None or expires.tzinfo is None or current < issued or current >= expires:
        raise PermissionError("FAIL-CLOSED: ticket is not currently valid")
    bindings = {
        "git_commit_sha": expected_commit, "manifest_sha256": manifest_hash,
        "teacher_policy_sha256": teacher_policy_hash, "target_model_id": target_model_id,
        "division_id": division_id, "backbone_id": backbone_id, "run_mode": run_mode,
    }
    for key, expected in bindings.items():
        if payload.get(key) != expected:
            raise PermissionError(f"FAIL-CLOSED: run ticket binding mismatch: {key}")
    if payload.get("commercial_sale_cleared") is not False:
        raise PermissionError("FAIL-CLOSED: training ticket must not imply commercial release")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--manifest-public-key", type=Path, required=True)
    parser.add_argument("--teacher-policy", type=Path, default=Path(__file__).with_name("teacher_permissions.json"))
    parser.add_argument("--private-key", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--target-model-id", required=True)
    parser.add_argument("--division-id", required=True)
    parser.add_argument("--backbone-id", required=True)
    parser.add_argument("--run-mode", required=True)
    parser.add_argument("--teacher-id", action="append", default=[])
    parser.add_argument("--max-token-budget", type=int, required=True)
    parser.add_argument("--approval-ref", required=True)
    parser.add_argument("--ttl-hours", type=int, default=2)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.ttl_hours <= 12:
        raise ValueError("ttl-hours must be between 1 and 12")
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    manifest_hash = verify_envelope(manifest, load_public_key(args.manifest_public_key), verify_files=True)
    policy_hash = validate_teacher_permissions(args.teacher_policy, args.teacher_id)
    now = datetime.now(timezone.utc)
    payload = ticket_payload(commit=args.commit, target=args.target_model_id, division_id=args.division_id,
        backbone=args.backbone_id, run_mode=args.run_mode, manifest_id=manifest["payload"]["manifest_id"],
        manifest_hash=manifest_hash, teacher_policy_hash=policy_hash, teacher_ids=args.teacher_id,
        max_tokens=args.max_token_budget, issued=now, expires=now + timedelta(hours=args.ttl_hours),
        approval_ref=args.approval_ref)
    envelope = sign_ticket(payload, load_private_key(args.private_key))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(envelope, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Issued short-lived training ticket {payload['ticket_id']} (commercial release remains false)")


if __name__ == "__main__":
    main()
