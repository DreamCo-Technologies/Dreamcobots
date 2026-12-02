"""Conservative YouTube rights gate. This is an engineering control, not legal advice."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import urllib.parse
import urllib.request
from typing import Any

TRAINABILITY_ENDPOINT = "https://youtube.googleapis.com/youtube/v3/videoTrainability"

class YouTubeLegalComplianceGate:
    MAX_NON_AUTHORIZED_API_RETENTION_DAYS = 30

    def __init__(self, permitted_company_name: str = "DreamCo Technologies",
                 approved_direct_licenses: dict[str, str] | None = None):
        self.permitted_company_name = permitted_company_name
        self.approved_direct_licenses = approved_direct_licenses or {}

    def check_video_trainability(self, video_id: str) -> dict[str, Any]:
        query = urllib.parse.urlencode({"id": video_id})
        request = urllib.request.Request(f"{TRAINABILITY_ENDPOINT}?{query}", method="GET")
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                payload = json.loads(response.read().decode("utf-8"))
            permitted = payload.get("permitted")
            if not isinstance(permitted, list):
                return {"allowed": False, "reason": "UNRECOGNIZED_TRAINABILITY_RESPONSE"}
            allowed = "all" in permitted or self.permitted_company_name in permitted
            checked_at = dt.datetime.now(dt.timezone.utc)
            return {"allowed": allowed, "permitted": permitted, "checked_at": checked_at.isoformat(),
                    "retention_days": self.MAX_NON_AUTHORIZED_API_RETENTION_DAYS,
                    "expires_at": (checked_at + dt.timedelta(days=self.MAX_NON_AUTHORIZED_API_RETENTION_DAYS)).isoformat()}
        except Exception:
            return {"allowed": False, "reason": "TRAINABILITY_LOOKUP_FAILED"}

    def evaluate(self, *, video_id: str, channel_id: str, intended_use: str,
                 direct_license_id: str | None = None) -> dict[str, Any]:
        if intended_use not in {"MODEL_TRAINING", "EPHEMERAL_REFERENCE"}:
            return self._decision(False, "INVALID_INTENDED_USE", 0)
        # A direct license is accepted only when a recorded license ID is in the trusted registry.
        direct = bool(direct_license_id and self.approved_direct_licenses.get(direct_license_id) == channel_id)
        if intended_use == "MODEL_TRAINING":
            trainability = self.check_video_trainability(video_id) if video_id else {"allowed": False}
            allowed = direct or trainability.get("allowed", False)
            basis = "VERIFIED_DIRECT_LICENSE" if direct else (
                "YOUTUBE_TRAINABILITY_PERMITS_DREAMCO" if allowed else "BLOCKED_NO_VERIFIED_TRAINING_PERMISSION"
            )
            # Creative Commons metadata alone is not treated as proof of all rights or training permission.
            return self._decision(allowed, basis, None if direct else (self.MAX_NON_AUTHORIZED_API_RETENTION_DAYS if allowed else 0),\n                                  trainability.get("expires_at") if allowed and not direct else None)
        # Reference use is not a blanket authorization to extract, retain, transcribe, or train.
        return self._decision(False, "BLOCKED_REFERENCE_CONTENT_EXTRACTION_NOT_AUTHORIZED_BY_THIS_GATE", 0)

    @staticmethod
    def _decision(allowed: bool, basis: str, retention_days: int | None, expires_at: str | None = None) -> dict[str, Any]:
        result = {
            "allowed": allowed,
            "legal_basis": basis,
            "retention_days": retention_days,\n            "expires_at": expires_at,
            "requires_rights_manifest": True,
            "raw_video_download_allowed": False,
            "automated_transcript_extraction_allowed": False,
            "clean_room_notes_are_not_training_permission": True
        }
        result["audit_hash"] = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
        return result
