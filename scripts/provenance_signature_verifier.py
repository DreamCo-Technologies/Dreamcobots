"""Cryptographically verify a dataset manifest against an externally pinned Ed25519 key.

Self-reported signature_status and receipt strings are never accepted as proof.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
from collections.abc import Mapping
from typing import Any


class ProvenanceVerificationError(ValueError):
    """Raised when provenance cannot be bound to a trusted signing key."""


def canonical_payload(manifest: Mapping[str, Any]) -> bytes:
    """Canonical bytes covered by the provenance signature."""
    excluded = {
        "provenance_signature_base64",
        "provenance_public_key_pem",
        "signature_status",
    }
    payload = {key: value for key, value in manifest.items() if key not in excluded}
    try:
        return json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ProvenanceVerificationError(
            "manifest is not canonical JSON data"
        ) from exc


def verify_provenance_signature(
    manifest: Mapping[str, Any],
    *,
    expected_key_fingerprint: str | None = None,
) -> dict[str, str]:
    """Verify an Ed25519 signature with a key fingerprint pinned outside the manifest."""
    expected = expected_key_fingerprint or os.environ.get(
        "BUDDY_TRAINING_DATASET_PUBLIC_KEY_SHA256", ""
    )
    if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ProvenanceVerificationError(
            "trusted dataset public-key SHA-256 fingerprint must be provisioned outside the manifest"
        )
    if not isinstance(manifest, Mapping):
        raise ProvenanceVerificationError("dataset manifest must be an object")
    receipt = manifest.get("signed_provenance_receipt")
    public_pem = manifest.get("provenance_public_key_pem")
    encoded_signature = manifest.get("provenance_signature_base64")
    if not isinstance(receipt, str) or not receipt.strip():
        raise ProvenanceVerificationError(
            "signed provenance receipt reference is missing"
        )
    if not isinstance(public_pem, str) or not public_pem.strip():
        raise ProvenanceVerificationError("provenance public key is missing")
    if not isinstance(encoded_signature, str) or not encoded_signature.strip():
        raise ProvenanceVerificationError("provenance signature is missing")

    public_bytes = public_pem.encode("utf-8")
    fingerprint = hashlib.sha256(public_bytes).hexdigest()
    if fingerprint != expected:
        raise ProvenanceVerificationError(
            "provenance public key does not match the externally pinned fingerprint"
        )

    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        from cryptography.hazmat.primitives.serialization import load_pem_public_key
    except ImportError as exc:
        raise ProvenanceVerificationError(
            "cryptography is required for provenance verification"
        ) from exc

    try:
        key = load_pem_public_key(public_bytes)
        if not isinstance(key, Ed25519PublicKey):
            raise ProvenanceVerificationError("provenance signing key must be Ed25519")
        signature = base64.b64decode(encoded_signature, validate=True)
        payload = canonical_payload(manifest)
        key.verify(signature, payload)
    except ProvenanceVerificationError:
        raise
    except Exception as exc:
        raise ProvenanceVerificationError(
            "Ed25519 provenance signature verification failed"
        ) from exc

    return {
        "manifest_sha256": hashlib.sha256(payload).hexdigest(),
        "trusted_key_fingerprint_sha256": fingerprint,
        "verification_method": "ed25519_signature_with_external_key_fingerprint",
    }
