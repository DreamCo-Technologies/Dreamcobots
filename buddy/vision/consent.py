"""Fail-closed adapter for host-verified visual capture consent receipts.

The injected lookup MUST verify the canonical receipt signature and consult the
live revocation source before returning claims. This adapter binds those trusted
claims to the exact tenant, owner, purpose, modalities and expiry of a session.
It does not treat creator likeness licensing as camera-capture consent.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Mapping

from .contracts import VisualSession


class CanonicalConsentReceiptVerifier:
    def __init__(
        self,
        verified_receipt_lookup: Callable[[str], Mapping[str, Any] | None],
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        if not callable(verified_receipt_lookup) or not callable(clock):
            raise TypeError("a trusted receipt lookup and clock are required")
        self._lookup = verified_receipt_lookup
        self._clock = clock

    def __call__(self, session: VisualSession) -> bool:
        try:
            claims = self._lookup(session.consent_receipt_id)
            if not isinstance(claims, Mapping):
                return False
            required = {
                "receipt_id", "tenant_id", "owner_id", "purpose", "modalities",
                "expires_at", "status", "revoked_at",
            }
            if not required.issubset(claims.keys()):
                return False
            if claims["receipt_id"] != session.consent_receipt_id:
                return False
            if claims["tenant_id"] != session.tenant_id or claims["owner_id"] != session.owner_id:
                return False
            if claims["purpose"] != session.purpose or claims["status"] != "active":
                return False
            if claims["revoked_at"] is not None:
                return False
            granted = claims["modalities"]
            if not isinstance(granted, (list, tuple, set, frozenset)):
                return False
            if not session.modalities.issubset(set(granted)):
                return False

            receipt_expiry = claims["expires_at"]
            if isinstance(receipt_expiry, str):
                receipt_expiry = datetime.fromisoformat(receipt_expiry.replace("Z", "+00:00"))
            if not isinstance(receipt_expiry, datetime):
                return False
            now = self._clock()
            if now.tzinfo is None or receipt_expiry.tzinfo is None:
                return False
            session_expiry = session.expires_at
            if session_expiry.tzinfo is None:
                session_expiry = session_expiry.replace(tzinfo=timezone.utc)
            receipt_expiry = receipt_expiry.astimezone(timezone.utc)
            return bool(
                receipt_expiry > now.astimezone(timezone.utc)
                and session_expiry <= receipt_expiry
            )
        except (KeyError, TypeError, ValueError, OverflowError):
            return False
