"""Typed session and observation contracts for Buddy Vision."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone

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
        instant = now or datetime.now(timezone.utc)
        expiry = self.expires_at if self.expires_at.tzinfo else self.expires_at.replace(tzinfo=timezone.utc)
        indicator_required = modality in {"live_camera", "screen"}
        return bool(self.session_id and self.tenant_id and self.owner_id and self.purpose
                    and self.consent_receipt_id and self.status == "active"
                    and modality in self.modalities and expiry > instant
                    and (self.capture_indicator_visible or not indicator_required))

def require_session(session: VisualSession, modality: str, consent_verifier) -> None:
    if not session.permits(modality):
        raise PermissionError("visual session is inactive, expired, or out of scope")
    if not callable(consent_verifier) or consent_verifier(session) is not True:
        raise PermissionError("host consent receipt could not be verified")
