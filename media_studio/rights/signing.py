"""KMS-backed signing primitives for Buddy rights and provenance records.

Production deployments must inject a managed KMS/HSM client. The local HMAC
implementation is intentionally named and documented as test-only; it is not
an automatic production fallback and cannot be mistaken for KMS evidence.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
from typing import Protocol, runtime_checkable


@runtime_checkable
class SignerProtocol(Protocol):
    key_id: str
    key_version: str
    algorithm: str
    signing_context: str

    def sign_digest(self, digest: bytes) -> str: ...
    def verify_digest(self, digest: bytes, signature_b64: str) -> bool: ...


class LocalHmacSigner:
    """Deterministic local/test signer. Never use for production certification."""

    key_id = "local-test-only"
    key_version = "local-test-only"
    algorithm = "HMAC-SHA256-TEST-ONLY"
    signing_context = "dreamco.local-test-only"

    def __init__(self, secret: bytes):
        if not isinstance(secret, bytes) or len(secret) < 32:
            raise ValueError("Local test signing key must contain at least 32 bytes.")
        self._secret = secret

    def sign_digest(self, digest: bytes) -> str:
        if len(digest) != 32:
            raise ValueError("Signer input must be a 32-byte SHA-256 digest.")
        mac = hmac.new(self._secret, digest, hashlib.sha256).digest()
        return base64.b64encode(mac).decode("ascii")

    def verify_digest(self, digest: bytes, signature_b64: str) -> bool:
        if len(digest) != 32:
            return False
        try:
            supplied = base64.b64decode(signature_b64.encode("ascii"), validate=True)
        except (ValueError, UnicodeError):
            return False
        expected = hmac.new(self._secret, digest, hashlib.sha256).digest()
        return hmac.compare_digest(expected, supplied)


class AwsKmsSigner:
    """AWS KMS asymmetric signer; the key never leaves KMS.

    A client is injected so boto3 remains an optional deployment dependency and
    CI can use a deterministic local signer. ECDSA_SHA_256 accepts a precomputed
    SHA-256 digest when MessageType='DIGEST'.
    """

    def __init__(self, kms_client, key_id: str | None = None,
                 signing_algorithm: str = "ECDSA_SHA_256",
                 key_version: str | None = None,
                 signing_context: str = "dreamco.media-rights.v1"):
        self.key_id = (key_id or os.environ.get("BUDDY_KMS_KEY_ID", "")).strip()
        if not self.key_id:
            raise RuntimeError("FAIL-CLOSED: BUDDY_KMS_KEY_ID is required.")
        if kms_client is None:
            raise RuntimeError("FAIL-CLOSED: an authenticated AWS KMS client is required.")
        if signing_algorithm not in {"ECDSA_SHA_256", "RSASSA_PSS_SHA_256"}:
            raise ValueError("Unsupported KMS signing algorithm.")
        self.kms_client = kms_client
        self.signing_algorithm = signing_algorithm
        self.algorithm = signing_algorithm
        self.key_version = (key_version or self.key_id).strip()
        self.signing_context = signing_context
        if not self.key_version or not self.signing_context:
            raise RuntimeError("FAIL-CLOSED: KMS key version and signing context are required.")

    def sign_digest(self, digest: bytes) -> str:
        if not isinstance(digest, bytes) or len(digest) != 32:
            raise ValueError("KMS signer input must be a 32-byte SHA-256 digest.")
        response = self.kms_client.sign(
            KeyId=self.key_id,
            Message=digest,
            MessageType="DIGEST",
            SigningAlgorithm=self.signing_algorithm,
        )
        signature = response.get("Signature")
        if not isinstance(signature, (bytes, bytearray)) or not signature:
            raise RuntimeError("KMS returned no signature; signing is blocked.")
        return base64.b64encode(bytes(signature)).decode("ascii")

    def verify_digest(self, digest: bytes, signature_b64: str) -> bool:
        if not isinstance(digest, bytes) or len(digest) != 32:
            return False
        try:
            signature = base64.b64decode(signature_b64.encode("ascii"), validate=True)
        except (ValueError, UnicodeError):
            return False
        if not signature:
            return False
        response = self.kms_client.verify(
            KeyId=self.key_id,
            Message=digest,
            MessageType="DIGEST",
            Signature=signature,
            SigningAlgorithm=self.signing_algorithm,
        )
        return bool(response.get("SignatureValid", False))


class CallbackKmsSigner:
    """GCP KMS/HSM bridge using deployment-supplied sign and verify operations."""

    def __init__(self, key_id: str, sign_digest, verify_digest, *,
                 key_version: str | None = None,
                 algorithm: str = "ECDSA-SHA256",
                 signing_context: str = "dreamco.media-rights.v1"):
        if not key_id or not callable(sign_digest) or not callable(verify_digest):
            raise RuntimeError("FAIL-CLOSED: KMS/HSM key ID and sign/verify callbacks are required.")
        self.key_id = key_id
        self.key_version = key_version or key_id
        self.algorithm = algorithm
        self.signing_context = signing_context
        self._sign = sign_digest
        self._verify = verify_digest

    def sign_digest(self, digest: bytes) -> str:
        if not isinstance(digest, bytes) or len(digest) != 32:
            raise ValueError("KMS/HSM signer input must be a 32-byte SHA-256 digest.")
        signature = self._sign(self.key_id, digest)
        if not isinstance(signature, bytes) or not signature:
            raise RuntimeError("KMS/HSM returned no signature.")
        return base64.b64encode(signature).decode("ascii")

    def verify_digest(self, digest: bytes, signature_b64: str) -> bool:
        if not isinstance(digest, bytes) or len(digest) != 32:
            return False
        try:
            signature = base64.b64decode(signature_b64.encode("ascii"), validate=True)
        except (ValueError, UnicodeError):
            return False
        return bool(signature) and bool(self._verify(self.key_id, digest, signature))


def canonical_payload_digest(payload: dict) -> bytes:
    canonical = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(canonical).digest()


def production_signer_from_environment(kms_client) -> AwsKmsSigner:
    """There is deliberately no HMAC/environment-secret production fallback."""
    if os.environ.get("BUDDY_SIGNING_MODE", "kms").strip().lower() != "kms":
        raise RuntimeError("FAIL-CLOSED: production signing mode must be 'kms'.")
    return AwsKmsSigner(kms_client=kms_client)
