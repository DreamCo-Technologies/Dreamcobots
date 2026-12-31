#!/usr/bin/env python3
"""Verify an owner-signed, immutable model-weight lockfile without network access.

This deliberately implements verification only. Downloading arbitrary model
repositories is disabled until a reviewed model registry, exact revisions,
license evidence, and owner-signed lockfile are available.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import sys
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

_HEX_40_64 = re.compile(r"^[0-9a-f]{40,64}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_REPO_ID = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


class LockVerificationError(RuntimeError):
    pass


def canonical_payload(document: dict) -> bytes:
    unsigned = {key: value for key, value in document.items() if key != "signature"}
    return json.dumps(
        unsigned, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def load_public_key() -> Ed25519PublicKey:
    pem = (
        os.getenv("DREAMCO_WEIGHTS_LOCK_PUBLIC_KEY_PEM", "")
        .replace("\\n", "\n")
        .strip()
    )
    if not pem:
        raise LockVerificationError(
            "DREAMCO_WEIGHTS_LOCK_PUBLIC_KEY_PEM is required to verify a signed weights lock."
        )
    try:
        key = serialization.load_pem_public_key(pem.encode("utf-8"))
    except (TypeError, ValueError) as exc:
        raise LockVerificationError(
            "Weights-lock public key is not valid PEM."
        ) from exc
    if not isinstance(key, Ed25519PublicKey):
        raise LockVerificationError(
            "Weights-lock signature must use an Ed25519 public key."
        )
    return key


def _safe_file(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise LockVerificationError(
            "Each locked file path must be a non-empty relative POSIX path."
        )
    candidate = Path(relative)
    if candidate.is_absolute() or any(
        part in ("", ".", "..") for part in candidate.parts
    ):
        raise LockVerificationError(f"Unsafe locked file path: {relative!r}")
    try:
        resolved = (root / candidate).resolve(strict=True)
    except (OSError, RuntimeError, ValueError) as exc:
        raise LockVerificationError(
            f"Locked file is missing or invalid: {relative!r}"
        ) from exc
    if not resolved.is_relative_to(root.resolve()):
        raise LockVerificationError(
            f"Locked file escapes the model directory: {relative!r}"
        )
    if not resolved.is_file():
        raise LockVerificationError(f"Locked path is not a regular file: {relative!r}")
    return resolved


def verify_lock(lock_path: Path) -> dict:
    try:
        if lock_path.stat().st_size > 16 * 1024 * 1024:
            raise LockVerificationError(
                "Weights lockfile exceeds the 16 MiB safety limit."
            )
        document = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LockVerificationError(
            f"Cannot read valid JSON lockfile: {lock_path}"
        ) from exc
    if (
        not isinstance(document, dict)
        or isinstance(document.get("schema_version"), bool)
        or document.get("schema_version") != 1
    ):
        raise LockVerificationError(
            "Unsupported or missing weights-lock schema_version (expected integer 1)."
        )

    signature = document.get("signature")
    if not isinstance(signature, dict) or signature.get("algorithm") != "Ed25519":
        raise LockVerificationError("An Ed25519 lockfile signature is required.")
    key_id = document.get("signing_key_id")
    signature_value = signature.get("value")
    if (
        not isinstance(key_id, str)
        or not key_id.strip()
        or not isinstance(signature_value, str)
    ):
        raise LockVerificationError(
            "Top-level signing_key_id and signature.value are required."
        )
    try:
        signature_bytes = base64.b64decode(signature_value, validate=True)
    except (ValueError, base64.binascii.Error) as exc:
        raise LockVerificationError("Lockfile signature is not valid base64.") from exc
    public_key = load_public_key()
    try:
        public_key.verify(signature_bytes, canonical_payload(document))
    except InvalidSignature as exc:
        raise LockVerificationError(
            "Weights lock signature verification failed."
        ) from exc

    models = document.get("models")
    if not isinstance(models, list) or not models:
        raise LockVerificationError(
            "The signed lockfile must contain at least one model."
        )
    if len(models) > 1000:
        raise LockVerificationError("The lockfile exceeds the maximum model count.")

    root = lock_path.resolve().parent
    seen_repos = set()
    file_count = 0
    commercial_approved = 0
    for model in models:
        if not isinstance(model, dict):
            raise LockVerificationError("Each model entry must be an object.")
        repo_id = model.get("repo_id")
        revision = model.get("revision")
        if not isinstance(repo_id, str) or not _REPO_ID.fullmatch(repo_id):
            raise LockVerificationError(
                "Every model needs a valid owner/repository identifier."
            )
        if repo_id in seen_repos:
            raise LockVerificationError(f"Duplicate model repository entry: {repo_id}")
        seen_repos.add(repo_id)
        if not isinstance(revision, str) or not _HEX_40_64.fullmatch(revision):
            raise LockVerificationError(
                f"{repo_id} must pin an immutable 40–64 character commit revision."
            )

        review = model.get("license_review")
        if not isinstance(review, dict):
            raise LockVerificationError(
                f"{repo_id} is missing its signed license_review record."
            )
        for field in ("reviewed_by", "reviewed_at", "license_identifier", "source_url"):
            if not isinstance(review.get(field), str) or not review[field].strip():
                raise LockVerificationError(
                    f"{repo_id} license_review.{field} is required."
                )
        if not review["source_url"].startswith("https://"):
            raise LockVerificationError(
                f"{repo_id} license evidence must use an HTTPS source URL."
            )
        if not isinstance(review.get("commercial_use_approved"), bool):
            raise LockVerificationError(
                f"{repo_id} commercial_use_approved must be an explicit boolean."
            )
        commercial_approved += int(review["commercial_use_approved"])

        files = model.get("files")
        if not isinstance(files, list) or not files:
            raise LockVerificationError(
                f"{repo_id} must lock at least one checkpoint/config file."
            )
        if len(files) > 100_000:
            raise LockVerificationError(
                f"{repo_id} exceeds the maximum locked file count."
            )
        seen_paths = set()
        for item in files:
            if not isinstance(item, dict):
                raise LockVerificationError(
                    f"{repo_id} contains an invalid file record."
                )
            relative = item.get("path")
            digest = item.get("sha256")
            size = item.get("size_bytes")
            if not isinstance(relative, str):
                raise LockVerificationError(
                    f"{repo_id} contains a non-string file path."
                )
            if relative in seen_paths:
                raise LockVerificationError(
                    f"{repo_id} has a duplicate locked file path."
                )
            seen_paths.add(relative)
            if not isinstance(digest, str) or not _SHA256.fullmatch(digest):
                raise LockVerificationError(
                    f"{repo_id}:{relative} has an invalid SHA-256 digest."
                )
            if not isinstance(size, int) or isinstance(size, bool) or size < 0:
                raise LockVerificationError(
                    f"{repo_id}:{relative} has an invalid size_bytes value."
                )
            path = _safe_file(root, relative)
            if path.stat().st_size != size:
                raise LockVerificationError(
                    f"Locked file size mismatch: {repo_id}:{relative}"
                )
            hasher = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    hasher.update(chunk)
            actual = hasher.hexdigest()
            if actual != digest:
                raise LockVerificationError(
                    f"Locked file SHA-256 mismatch: {repo_id}:{relative}"
                )
            file_count += 1
            if file_count > 200_000:
                raise LockVerificationError(
                    "The lockfile exceeds the maximum total file count."
                )

    return {
        "status": "VERIFIED",
        "schema_version": 1,
        "model_count": len(models),
        "file_count": file_count,
        "commercial_use_approved_count": commercial_approved,
        "signature_algorithm": "Ed25519",
        "signing_key_id": key_id,
        "lockfile": str(lock_path),
        "network_access": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument(
        "--lockfile", type=Path, default=Path("models/weights_lock.json")
    )
    args = parser.parse_args()
    if not args.verify_only:
        parser.error(
            "Downloads are disabled. Use --verify-only with an owner-signed lockfile."
        )
    try:
        result = verify_lock(args.lockfile)
    except LockVerificationError as exc:
        print(json.dumps({"status": "FAILED", "reason": str(exc)}), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
