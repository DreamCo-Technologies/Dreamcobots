"""Verify a trusted, session-scoped voice reference and exact-script grant."""

from __future__ import annotations

import hashlib
import json
import math
import re
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from media_studio.core.consent_policy import ConsentPolicyError

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
SHA = re.compile(r"[a-f0-9]{64}\Z")
FIELDS = {
    "schema",
    "tenant_id",
    "subject_id",
    "requester_id",
    "session_id",
    "asset_id",
    "asset_name",
    "consent_id",
    "purpose",
    "reference_sha256",
    "text_sha256",
    "attribution",
    "permission_kind",
    "license_review_ref",
    "expires_at",
    "commercial",
    "disclosure_required",
    "no_impersonation",
    "operations",
}


def canonical(value: dict) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("ascii")


def verify_voice_grant(
    grant: dict,
    signature: bytes,
    *,
    key: Ed25519PublicKey,
    tenant_id: str,
    subject_id: str,
    requester_id: str,
    session_id: str,
    asset_id: str,
    asset_name: str,
    consent_id: str,
    purpose: str,
    operation: str,
    reference_sha256: str,
    text: str | None,
    require_commercial: bool,
    now: float | None = None,
) -> str:
    """Reject caller-supplied identity assertions without a separately trusted key."""
    if (
        not isinstance(key, Ed25519PublicKey)
        or not isinstance(signature, bytes)
        or len(signature) != 64
    ):
        raise ConsentPolicyError("trusted signed voice grant required")
    if not isinstance(grant, dict) or set(grant) != FIELDS:
        raise ConsentPolicyError("voice grant fields missing or unknown")
    try:
        raw = canonical(grant)
        if len(raw) > 8192:
            raise ValueError("grant exceeds byte bound")
        key.verify(signature, raw)
        value = json.loads(raw)
    except (InvalidSignature, ValueError, TypeError) as exc:
        raise ConsentPolicyError("voice grant signature invalid") from exc
    if value["schema"] != "dreamco.voice_grant.v1":
        raise ConsentPolicyError("voice grant schema invalid")
    expected = {
        "tenant_id": tenant_id,
        "subject_id": subject_id,
        "requester_id": requester_id,
        "session_id": session_id,
        "asset_id": asset_id,
        "asset_name": asset_name,
        "consent_id": consent_id,
        "purpose": purpose,
    }
    if any(
        not isinstance(item, str) or not ID.fullmatch(item) or value[field] != item
        for field, item in expected.items()
    ):
        raise ConsentPolicyError(
            "voice grant does not match authenticated session or consent"
        )
    expiry = value["expires_at"]
    current = time.time() if now is None else now
    if (
        isinstance(expiry, bool)
        or not isinstance(expiry, (int, float))
        or not math.isfinite(expiry)
        or expiry <= current
        or expiry > current + 86400
    ):
        raise ConsentPolicyError("voice grant is expired or exceeds 24 hour scope")
    if (
        value["permission_kind"] not in {"self", "licensed"}
        or not isinstance(value["license_review_ref"], str)
        or not ID.fullmatch(value["license_review_ref"])
    ):
        raise ConsentPolicyError("voice grant requires explicit reviewed rights")
    if value["permission_kind"] == "self" and subject_id != requester_id:
        raise ConsentPolicyError("self voice grant requires the identity owner")
    if (
        operation not in {"enroll", "generate"}
        or not isinstance(value["operations"], list)
        or not value["operations"]
        or any(item not in {"enroll", "generate"} for item in value["operations"])
        or operation not in value["operations"]
    ):
        raise ConsentPolicyError("voice operation not authorized")
    if type(value["commercial"]) is not bool or (
        require_commercial and not value["commercial"]
    ):
        raise ConsentPolicyError("commercial grant scope unavailable")
    if (
        value["disclosure_required"] is not True
        or value["no_impersonation"] is not True
    ):
        raise ConsentPolicyError(
            "synthetic disclosure and anti-impersonation agreement required"
        )
    attribution = value["attribution"]
    if (
        not isinstance(attribution, str)
        or not attribution.strip()
        or len(attribution.encode("utf-8")) > 512
        or any(ord(c) < 32 for c in attribution)
    ):
        raise ConsentPolicyError("signed bounded attribution required")
    if (
        not isinstance(value["reference_sha256"], str)
        or not SHA.fullmatch(value["reference_sha256"])
        or value["reference_sha256"] != reference_sha256
    ):
        raise ConsentPolicyError("voice reference digest mismatch")
    if not isinstance(value["text_sha256"], str) or not SHA.fullmatch(
        value["text_sha256"]
    ):
        raise ConsentPolicyError("approved exact script digest required")
    if operation == "generate" and (
        not isinstance(text, str)
        or value["text_sha256"] != hashlib.sha256(text.encode("utf-8")).hexdigest()
    ):
        raise ConsentPolicyError("voice script differs from authorized script")
    return hashlib.sha256(raw).hexdigest()
