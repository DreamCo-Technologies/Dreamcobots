"""Deterministic Ed25519 dataset manifest signing and verification.

Signing is an explicit approval operation. This module never infers PII scrubbing,
clean-room status, or license rights from file contents or a caller-supplied default.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

COMMERCIAL_LICENSES = {
    "CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "MIT", "Apache-2.0",
    "BSD-2-Clause", "BSD-3-Clause", "ODC-By-1.0", "PUBLIC-DOMAIN",
    "DREAMCO-ORIGINAL",
}


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_private_key(path: Path) -> Ed25519PrivateKey:
    raw = path.read_bytes()
    key = serialization.load_pem_private_key(raw, password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise TypeError("Policy gate requires an Ed25519 private key")
    return key


def load_public_key(path: Path) -> Ed25519PublicKey:
    key = serialization.load_pem_public_key(path.read_bytes())
    if not isinstance(key, Ed25519PublicKey):
        raise TypeError("Policy gate requires an Ed25519 public key")
    return key


def inspect_jsonl(path: Path) -> int:
    count = 0
    with path.open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number}: invalid JSONL record") from exc
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_number}: each JSONL record must be an object")
            count += 1
    if count == 0:
        raise ValueError(f"empty dataset shard: {path}")
    return count


def build_payload(shard_specs: list[dict[str, Any]], *, manifest_id: str,
                  owner_entity: str, reviewer: str, approval_ref: str) -> dict[str, Any]:
    if not all((manifest_id.strip(), owner_entity.strip(), reviewer.strip(), approval_ref.strip())):
        raise ValueError("manifest identity, owner, human reviewer, and approval reference are required")
    shards = []
    for spec in shard_specs:
        path = Path(spec["path"]).resolve()
        if not path.is_file() or path.suffix != ".jsonl":
            raise ValueError(f"approved shard must be an existing .jsonl file: {path}")
        license_id = str(spec.get("license_spdx", ""))
        if license_id not in COMMERCIAL_LICENSES:
            raise PermissionError(f"unapproved commercial SPDX/license tag: {license_id}")
        # Hygiene flags must be explicit attestations; never default them to True.
        if spec.get("pii_scrubbed") is not True or spec.get("clean_room_verified") is not True:
            raise PermissionError(f"explicit PII scrub and clean-room attestations required: {path}")
        records = inspect_jsonl(path)
        if int(spec.get("record_count", -1)) != records:
            raise ValueError(f"record_count mismatch for {path}: expected {records}")
        shards.append({
            "shard_path": str(path),
            "pillar": str(spec["pillar"]),
            "division_id": str(spec["division_id"]),
            "source_id": str(spec["source_id"]),
            "license_spdx": license_id,
            "record_count": records,
            "token_estimate": int(spec["token_estimate"]),
            "sha256": sha256_file(path),
            "pii_scrubbed": True,
            "clean_room_verified": True,
            "hygiene_reviewer": str(spec.get("hygiene_reviewer", "")),
            "hygiene_approval_ref": str(spec.get("hygiene_approval_ref", "")),
        })
        if not shards[-1]["hygiene_reviewer"] or not shards[-1]["hygiene_approval_ref"]:
            raise PermissionError(f"per-shard human hygiene reviewer and approval reference required: {path}")
    return {
        "schema_version": "1.0.0",
        "signature_algorithm": "Ed25519",
        "manifest_id": manifest_id,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "owner_entity": owner_entity,
        "manifest_reviewer": reviewer,
        "manifest_approval_ref": approval_ref,
        "commercial_rights_verified": True,
        "shards": sorted(shards, key=lambda item: item["shard_path"]),
    }


def sign_payload(payload: dict[str, Any], private_key: Ed25519PrivateKey) -> dict[str, Any]:
    body = canonical_bytes(payload)
    return {
        "payload": payload,
        "manifest_sha256": hashlib.sha256(body).hexdigest(),
        "signature": private_key.sign(body).hex(),
    }


def verify_envelope(envelope: dict[str, Any], public_key: Ed25519PublicKey,
                    *, verify_files: bool = True) -> str:
    payload = envelope.get("payload")
    if not isinstance(payload, dict) or payload.get("commercial_rights_verified") is not True:
        raise PermissionError("FAIL-CLOSED: manifest missing commercial-rights approval")
    body = canonical_bytes(payload)
    digest = hashlib.sha256(body).hexdigest()
    if digest != envelope.get("manifest_sha256"):
        raise PermissionError("FAIL-CLOSED: manifest digest mismatch")
    try:
        public_key.verify(bytes.fromhex(envelope["signature"]), body)
    except Exception as exc:
        raise PermissionError("FAIL-CLOSED: invalid dataset manifest signature") from exc
    for shard in payload.get("shards", []):
        if shard.get("license_spdx") not in COMMERCIAL_LICENSES:
            raise PermissionError("FAIL-CLOSED: non-approved license in signed manifest")
        if shard.get("pii_scrubbed") is not True or shard.get("clean_room_verified") is not True:
            raise PermissionError("FAIL-CLOSED: shard hygiene attestation missing")
        if verify_files:
            path = Path(shard["shard_path"])
            if not path.is_file() or sha256_file(path) != shard.get("sha256"):
                raise PermissionError(f"FAIL-CLOSED: shard missing or tampered: {path}")
    return digest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--spec", type=Path, required=True, help="JSON with shard_specs and human approvals")
    parser.add_argument("--private-key", type=Path, default=Path(os.environ.get("DREAMCO_ED25519_PRIVATE_KEY_FILE", "")))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not str(args.private_key) or not args.private_key.is_file():
        raise SystemExit("DREAMCO_ED25519_PRIVATE_KEY_FILE must point to a protected Ed25519 PEM key")
    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    payload = build_payload(spec["shard_specs"], manifest_id=spec["manifest_id"],
                            owner_entity=spec["owner_entity"], reviewer=spec["reviewer"],
                            approval_ref=spec["approval_ref"])
    envelope = sign_payload(payload, load_private_key(args.private_key))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(envelope, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Signed dataset manifest {payload['manifest_id']} ({envelope['manifest_sha256']})")


if __name__ == "__main__":
    main()
