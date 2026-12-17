"""Consent-gated meeting transcript copilot.

Connectors for Zoom, Meet and Teams must pass an authenticated, consented
transcript into this boundary. Raw transcript text is processed in memory and
is not persisted; extracted follow-ups remain drafts until owner approval.
"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from typing import Any, Callable, Mapping


class MeetingBlocked(PermissionError):
    pass


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class MeetingCopilot:
    def __init__(self, extractor: Callable[[str], list[Mapping[str, Any]]]) -> None:
        self.extractor = extractor

    def process_transcript(self, transcript: str, *, meeting_id: str,
                           participant_consent: bool, owner_id: str) -> dict[str, Any]:
        if participant_consent is not True:
            raise MeetingBlocked("participant_consent_required")
        if not owner_id.strip() or not meeting_id.strip() or not transcript.strip():
            raise ValueError("owner_id, meeting_id and transcript are required")
        if len(transcript) > 2_000_000:
            raise ValueError("transcript exceeds 2MB limit")
        extracted = self.extractor(transcript)
        if not isinstance(extracted, list):
            raise TypeError("meeting extractor must return a list")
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
