"""Typed session and observation contracts for Buddy Vision."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True)
class VisualSession:
    session_id: str
    tenant_id: str
    owner_id: str
    purpose: str
    modalities: frozenset[str]
    consent_receipt_id: str
    expires_at: datetime
    status: str
    capture_indicator_visible: bool

    def permits(self, modality: str, *, now: datetime | None = None) -> bool:
        instant = now or datetime.now(UTC)
        if (
            not isinstance(instant, datetime)
            or instant.utcoffset() is None
            or not isinstance(self.expires_at, datetime)
            or self.expires_at.utcoffset() is None
        ):
            return False
        identity = (
            self.session_id,
            self.tenant_id,
            self.owner_id,
            self.purpose,
            self.consent_receipt_id,
        )
        indicator_required = modality in {"live_camera", "screen"}
        return bool(
            all(isinstance(value, str) and value.strip() for value in identity)
            and isinstance(self.modalities, frozenset)
            and modality in {"still_image", "live_camera", "video", "screen"}
            and modality in self.modalities
            and self.status == "active"
            and self.expires_at > instant
            and (self.capture_indicator_visible is True or not indicator_required)
        )


def require_session(session: VisualSession, modality: str, consent_verifier) -> None:
    if not session.permits(modality):
        raise PermissionError("visual session is inactive, expired, or out of scope")
    try:
        verified = callable(consent_verifier) and consent_verifier(session) is True
    except (OSError, RuntimeError, LookupError, TypeError, ValueError):
        # An unavailable host authority is not evidence of consent.
        verified = False
    if not verified:
        raise PermissionError("host consent receipt could not be verified")
