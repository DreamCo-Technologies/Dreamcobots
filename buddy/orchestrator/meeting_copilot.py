"""Consent-gated meeting transcript copilot.

Connectors for Zoom, Meet and Teams must pass an authenticated, consented
transcript into this boundary. Raw transcript text is processed in memory and
is not persisted; extracted follow-ups remain drafts until owner approval.
"""
from __future__ import annotations

import hashlib
import uuid
from typing import Any, Callable, Mapping


class MeetingBlocked(PermissionError):
    pass


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


ConsentVerifier = Callable[[Mapping[str, Any], Mapping[str, Any]], bool]


class MeetingCopilot:
    def __init__(
        self,
        extractor: Callable[[str], list[Mapping[str, Any]]],
        *,
        consent_verifier: ConsentVerifier | None = None,
    ) -> None:
        self.extractor = extractor
        self.consent_verifier = consent_verifier

    def process_transcript(
        self,
        transcript: str,
        *,
        meeting_id: str,
        consent_evidence: Mapping[str, Any] | None,
        owner_id: str,
    ) -> dict[str, Any]:
        if (
            not isinstance(owner_id, str) or not owner_id.strip()
            or not isinstance(meeting_id, str) or not meeting_id.strip()
            or not isinstance(transcript, str) or not transcript.strip()
        ):
            raise ValueError("owner_id, meeting_id and transcript are required")
        if len(transcript) > 2_000_000:
            raise ValueError("transcript exceeds 2MB limit")
        if self.consent_verifier is None or not isinstance(consent_evidence, Mapping):
            raise MeetingBlocked("verified_participant_consent_required")
        consent_scope = {
            "action": "meeting_transcript_processing",
            "processing_location": "local",
            "owner_id": owner_id,
            "meeting_id": meeting_id,
            "transcript_sha256": _digest(transcript),
        }
        try:
            verified = self.consent_verifier(consent_evidence, consent_scope)
        except Exception as exc:
            raise MeetingBlocked("participant_consent_verification_failed") from exc
        if verified is not True:
            raise MeetingBlocked("participant_consent_not_verified")
        extracted = self.extractor(transcript)
        if not isinstance(extracted, list):
            raise TypeError("meeting extractor must return a list")
        if len(extracted) > 100:
            raise ValueError("meeting extractor returned more than 100 action items")
        actions = []
        for item in extracted:
            if not isinstance(item, Mapping):
                raise TypeError("each extracted action must be an object")
            title = item.get("title")
            assignee = item.get("assignee")
            due = item.get("due")
            if not isinstance(title, str) or not title.strip() or len(title) > 500:
                continue
            if assignee is not None and (not isinstance(assignee, str) or len(assignee) > 200):
                continue
            if due is not None and (not isinstance(due, str) or len(due) > 100):
                continue
            actions.append({
                "action_id": str(uuid.uuid4()),
                "title": title.strip(),
                "assignee": assignee,
                "due": due,
                "status": "draft_requires_owner_review",
                "source_meeting_id": meeting_id,
                "source_transcript_sha256": _digest(transcript),
            })
        # No transcript, participant names, or raw source content is returned.
        return {
            "schema": "dreamco.meeting_copilot_result.v1",
            "meeting_id": meeting_id,
            "owner_id": owner_id,
            "consent_verified": True,
            "action_items": actions,
            "raw_transcript_retained": False,
            "external_followups_sent": False,
        }
