"""Fail-closed adapter for host-verified visual capture consent receipts.

The injected lookup MUST verify the canonical receipt signature and consult the
live revocation source before returning claims. This adapter binds those trusted
claims to the exact tenant, owner, purpose, modalities and expiry of a session.
It does not treat creator likeness licensing as camera-capture consent.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Any

from .contracts import VisualSession


class CanonicalConsentReceiptVerifier:
    def __init__(
        self,
        verified_receipt_lookup: Callable[[str], Mapping[str, Any] | None],
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if not callable(verified_receipt_lookup) or not callable(clock):
            raise TypeError("a trusted receipt lookup and clock are required")
        self._lookup = verified_receipt_lookup
        self._clock = clock

    def __call__(self, session: VisualSession) -> bool:
        try:
            claims = self._lookup(session.consent_receipt_id)
        except (OSError, RuntimeError, LookupError, TypeError, ValueError):
            return False
        try:
            if not isinstance(claims, Mapping):
                return False
            required = {
                "receipt_id",
                "tenant_id",
                "owner_id",
                "purpose",
                "modalities",
                "expires_at",
                "status",
                "revoked_at",
            }
            if not required.issubset(claims.keys()):
                return False
            if claims["receipt_id"] != session.consent_receipt_id:
                return False
            if (
                claims["tenant_id"] != session.tenant_id
                or claims["owner_id"] != session.owner_id
            ):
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
                receipt_expiry = datetime.fromisoformat(receipt_expiry)
            if not isinstance(receipt_expiry, datetime):
                return False
            now = self._clock()
            if (
                not isinstance(now, datetime)
                or now.utcoffset() is None
                or receipt_expiry.utcoffset() is None
            ):
                return False
            session_expiry = session.expires_at
            if (
                not isinstance(session_expiry, datetime)
                or session_expiry.utcoffset() is None
            ):
                return False
            return now < session_expiry <= receipt_expiry
        except (KeyError, TypeError, ValueError, OverflowError):
            return False
