"""Opt-in, user-scoped workflow pattern analysis.

Only events explicitly submitted by an authorized integration are accepted.
This is not a browser-history scraper, keylogger, screen recorder, or app decompiler.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable


@dataclass(frozen=True)
class WorkflowEvent:
    owner_id: str
    app_id: str
    action: str
    input_types: tuple[str, ...]
    output_type: str
    occurred_at: str
    source_event_id: str


class AppWorkflowAnalyzer:
    def __init__(self) -> None:
        self._consents: set[tuple[str, str]] = set()
        self._events: dict[tuple[str, str], list[WorkflowEvent]] = defaultdict(list)

    def grant_observation(self, owner_id: str, app_id: str) -> None:
        if not owner_id or not app_id:
            raise ValueError("Owner and app identifiers are required.")
        self._consents.add((owner_id, app_id))

    def revoke_observation(self, owner_id: str, app_id: str) -> None:
        self._consents.discard((owner_id, app_id))
        self._events.pop((owner_id, app_id), None)

    def record(self, event: WorkflowEvent) -> None:
        key = (event.owner_id, event.app_id)
        if key not in self._consents:
            raise PermissionError("Workflow observation is not enabled for this user and app.")
        if not all((event.action, event.output_type, event.source_event_id)):
            raise ValueError("Workflow event is incomplete.")
        # De-duplicate provider retries and reject duplicate event IDs per owner/app.
        existing = self._events[key]
        if any(item.source_event_id == event.source_event_id for item in existing):
            return
        existing.append(event)

    def propose_workflows(self, owner_id: str, app_id: str,
                          min_repetitions: int = 2) -> list[dict]:
        if (owner_id, app_id) not in self._consents:
            raise PermissionError("Workflow observation is not enabled.")
        if min_repetitions < 2:
            raise ValueError("At least two repetitions are required.")
        grouped: dict[tuple, list[WorkflowEvent]] = defaultdict(list)
        for event in self._events[(owner_id, app_id)]:
            grouped[(event.action, event.input_types, event.output_type)].append(event)
        proposals = []
        for (action, inputs, output), events in grouped.items():
            if len(events) < min_repetitions:
                continue
            proposals.append({
                "owner_id": owner_id,
                "app_id": app_id,
                "observed_action": action,
                "input_types": list(inputs),
                "output_type": output,
                "repetitions": len(events),
                "evidence_event_ids": [event.source_event_id for event in events],
                "proposal": "Draft a first-party workflow/tool specification for user review.",
                "implementation_status": "PROPOSAL_ONLY",
                "private_user_data": True,
                "shared_training_allowed": False,
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
        return sorted(proposals, key=lambda item: (-item["repetitions"], item["observed_action"]))

    def delete_user_data(self, owner_id: str) -> int:
        keys = [key for key in self._events if key[0] == owner_id]
        removed = sum(len(self._events.pop(key)) for key in keys)
        self._consents = {item for item in self._consents if item[0] != owner_id}
        return removed
