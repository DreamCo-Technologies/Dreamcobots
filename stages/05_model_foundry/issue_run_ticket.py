"""Issue short-lived signed Foundry run tickets from an externally protected approval key."""
from __future__ import annotations

import argparse
import base64
import json
import re
import time
from pathlib import Path

try:
    from .run_ticket import canonical_json, sha256_file
except ImportError:
    from run_ticket import canonical_json, sha256_file


RUN_MODES = {"tokenizer_build", "token_packing", "weight_training", "repository_pretraining"}


def issue_ticket(
    manifest: Path,
    teacher_policy: Path,
    private_key_path: Path,
    output_ticket: Path,
    output_signature: Path,
    *,
    commit_sha: str,
    model_id: str,
    division_id: str,
    backbone_id: str,
    backbone_revision: str,
    run_mode: str,
    max_token_budget: int,
    approval_reference: str,
    approved_teacher_ids: list[str] | None = None,
    now: int | None = None,
) -> dict:
    """Create a ticket only with an explicitly supplied signing key."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import load_pem_private_key

    if not re.fullmatch(r"[0-9a-f]{40}", commit_sha):
        raise ValueError("commit SHA must be an exact lowercase 40-character hash")
    if not model_id.strip() or not division_id.strip() or not backbone_id.strip():
        raise ValueError("model, division and backbone IDs must be non-empty")
    if not re.fullmatch(r"[0-9a-f]{40}", backbone_revision):
        raise ValueError("backbone revision must be an exact lowercase 40-character hash")
    if run_mode not in RUN_MODES:
        raise ValueError("unsupported Foundry run mode")
    if not isinstance(max_token_budget, int) or max_token_budget <= 0:
        raise ValueError("token budget must be a positive integer")
    if not approval_reference.strip():
        raise ValueError("approval reference must be non-empty")

    policy = json.loads(teacher_policy.read_text(encoding="utf-8"))
    if policy.get("schema") != "dreamco.buddy_teacher_permissions.v1" or policy.get("default") != "DENY":
        raise PermissionError("teacher policy must be the default-deny DreamCo ledger")
    grants = {
        item.get("teacher_id") for item in policy.get("approved_teachers", [])
        if isinstance(item, dict)
        and item.get("commercial_training") is True
        and item.get("distillation") is True
    }
    teachers = approved_teacher_ids or []
    if any(teacher not in grants for teacher in teachers):
        raise PermissionError("requested teacher does not have explicit commercial-training and distillation grants")

    key = load_pem_private_key(private_key_path.read_bytes(), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise PermissionError("run-ticket signing key must be Ed25519")
    issued = int(time.time()) if now is None else int(now)
    payload = {
        "schema": "dreamco.foundry.run_ticket.v1",
        "issued_at": issued,
        "expires_at": issued + 12 * 60 * 60,
        "git_commit_sha": commit_sha,
        "manifest_sha256": sha256_file(manifest),
        "teacher_policy_sha256": sha256_file(teacher_policy),
        "target_model_id": model_id,
        "division_id": division_id,
        "backbone_id": backbone_id,
        "backbone_revision": backbone_revision,
        "run_mode": run_mode,
        "max_token_budget": max_token_budget,
        "approved_teacher_ids": teachers,
        "approval_reference": approval_reference,
    }
    output_ticket.parent.mkdir(parents=True, exist_ok=True)
    output_signature.parent.mkdir(parents=True, exist_ok=True)
    output_ticket.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    output_signature.write_text(
        base64.b64encode(key.sign(canonical_json(payload))).decode("ascii") + "\n",
        encoding="ascii",
    )
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Issue one bounded DreamCo Foundry run ticket")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--teacher-policy", type=Path, default=Path("config/buddy-teacher-permissions.json"))
    parser.add_argument("--private-key", type=Path, required=True)
    parser.add_argument("--output-ticket", type=Path, required=True)
    parser.add_argument("--output-signature", type=Path, required=True)
    parser.add_argument("--commit-sha", required=True)
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--division-id", required=True)
    parser.add_argument("--backbone-id", required=True)
    parser.add_argument("--backbone-revision", required=True)
    parser.add_argument("--run-mode", choices=sorted(RUN_MODES), required=True)
    parser.add_argument("--max-token-budget", type=int, required=True)
    parser.add_argument("--approval-reference", required=True)
    parser.add_argument("--approved-teacher", action="append", default=[])
    args = parser.parse_args()
    payload = issue_ticket(
        args.manifest, args.teacher_policy, args.private_key,
        args.output_ticket, args.output_signature,
        commit_sha=args.commit_sha, model_id=args.model_id,
        division_id=args.division_id, backbone_id=args.backbone_id,
        backbone_revision=args.backbone_revision, run_mode=args.run_mode,
        max_token_budget=args.max_token_budget,
        approval_reference=args.approval_reference,
        approved_teacher_ids=args.approved_teacher,
    )
    print(json.dumps({"issued": True, "run_mode": payload["run_mode"], "expires_at": payload["expires_at"]}))


if __name__ == "__main__":
    main()
