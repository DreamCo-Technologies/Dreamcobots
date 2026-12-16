"""Opt-in, private workflow analysis backed by Buddy's canonical memory service.

No browser history, keystrokes, or screen recording are collected. Production
construction requires the canonical tenant-scoped private-memory adapter. The
in-memory implementation is available only under explicit local-test mode.
"""
from __future__ import annotations

import os
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Protocol


@dataclass(frozen=True)
class WorkflowEvent:
    owner_id: str
    app_id: str
    action: str
    input_types: tuple[str, ...]
    output_type: str
    occurred_at: str
    source_event_id: str


class PrivateWorkflowMemoryBackend(Protocol):
    """Contract implemented by Buddy's existing tenant-scoped private memory service."""

    def set_workflow_observation_consent(self, owner_id: str, app_id: str, enabled: bool) -> None: ...
    def has_workflow_observation_consent(self, owner_id: str, app_id: str) -> bool: ...
    def append_private_workflow_event(self, owner_id: str, app_id: str, event: dict,
                                      *, training_allowed: bool, provenance: dict) -> None: ...
    def list_private_workflow_events(self, owner_id: str, app_id: str) -> list[dict]: ...
    def delete_private_workflow_events(self, owner_id: str, app_id: str) -> int: ...
    def delete_all_private_workflow_data(self, owner_id: str) -> int: ...


class CanonicalBuddyWorkflowMemoryStore:
    """Thin adapter; all durable storage and tenant isolation remain with Buddy Memory."""

    def __init__(self, backend: PrivateWorkflowMemoryBackend):
        if backend is None:
            raise RuntimeError("FAIL-CLOSED: canonical Buddy private-memory backend is required.")
        self.backend = backend

    def grant_observation(self, owner_id: str, app_id: str) -> None:
        self.backend.set_workflow_observation_consent(owner_id, app_id, True)

    def revoke_observation(self, owner_id: str, app_id: str) -> int:
        self.backend.set_workflow_observation_consent(owner_id, app_id, False)
        return self.backend.delete_private_workflow_events(owner_id, app_id)

    def is_opted_in(self, owner_id: str, app_id: str) -> bool:
        return bool(self.backend.has_workflow_observation_consent(owner_id, app_id))

    def record(self, event: WorkflowEvent) -> None:
        if not self.is_opted_in(event.owner_id, event.app_id):
            raise PermissionError("Workflow observation is not enabled for this user and app.")
        self.backend.append_private_workflow_event(
            event.owner_id, event.app_id, asdict(event),
            training_allowed=False,
            provenance={"source_event_id": event.source_event_id,
                        "observed_at": event.occurred_at, "private_user_data": True},
        )

    def list_events(self, owner_id: str, app_id: str) -> list[WorkflowEvent]:
        if not self.is_opted_in(owner_id, app_id):
            raise PermissionError("Workflow observation is not enabled.")
        events = []
        for row in self.backend.list_private_workflow_events(owner_id, app_id):
            events.append(WorkflowEvent(
                owner_id=row["owner_id"], app_id=row["app_id"], action=row["action"],
                input_types=tuple(row.get("input_types", ())), output_type=row["output_type"],
                occurred_at=row["occurred_at"], source_event_id=row["source_event_id"],
            ))
        return events

    def delete_user_data(self, owner_id: str) -> int:
        return self.backend.delete_all_private_workflow_data(owner_id)


class AppWorkflowAnalyzer:
    def __init__(self, store: CanonicalBuddyWorkflowMemoryStore | None = None) -> None:
        if store is None and os.environ.get("BUDDY_WORKFLOW_MEMORY_MODE", "canonical").strip().lower() != "local_test":
            raise RuntimeError("FAIL-CLOSED: production workflow analysis requires canonical Buddy private memory.")
        self.store = store
        self._consents: set[tuple[str, str]] = set()
        self._events: dict[tuple[str, str], list[WorkflowEvent]] = defaultdict(list)

    def grant_observation(self, owner_id: str, app_id: str) -> None:
        if not owner_id or not app_id:
            raise ValueError("Owner and app identifiers are required.")
        if self.store is not None:
            self.store.grant_observation(owner_id, app_id)
        else:
            self._consents.add((owner_id, app_id))

    def revoke_observation(self, owner_id: str, app_id: str) -> None:
        if self.store is not None:
            self.store.revoke_observation(owner_id, app_id)
        else:
            self._consents.discard((owner_id, app_id))
            self._events.pop((owner_id, app_id), None)

    def record(self, event: WorkflowEvent) -> None:
        key = (event.owner_id, event.app_id)
        if not all((event.owner_id, event.app_id, event.action, event.output_type, event.source_event_id)):
            raise ValueError("Workflow event is incomplete.")
        if self.store is not None:
            self.store.record(event)
            return
        if key not in self._consents:
            raise PermissionError("Workflow observation is not enabled for this user and app.")
        existing = self._events[key]
        if any(item.source_event_id == event.source_event_id for item in existing):
            return
        existing.append(event)

    def propose_workflows(self, owner_id: str, app_id: str,
                          min_repetitions: int = 2) -> list[dict]:
        if min_repetitions < 2:
            raise ValueError("At least two repetitions are required.")
        if self.store is not None:
            events = self.store.list_events(owner_id, app_id)
        else:
            if (owner_id, app_id) not in self._consents:
                raise PermissionError("Workflow observation is not enabled.")
            events = self._events[(owner_id, app_id)]
        grouped: dict[tuple, list[WorkflowEvent]] = defaultdict(list)
        for event in events:
            grouped[(event.action, event.input_types, event.output_type)].append(event)
        proposals = []
        for (action, inputs, output), matches in grouped.items():
            if len(matches) < min_repetitions:
                continue
            proposals.append({
                "owner_id": owner_id, "app_id": app_id, "observed_action": action,
                "input_types": list(inputs), "output_type": output,
                "repetitions": len(matches),
                "evidence_event_ids": [event.source_event_id for event in matches],
                "proposal": "Draft a first-party workflow/tool specification for user review.",
                "implementation_status": "PROPOSAL_ONLY", "private_user_data": True,
                "shared_training_allowed": False,
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
        return sorted(proposals, key=lambda item: (-item["repetitions"], item["observed_action"]))

    def delete_user_data(self, owner_id: str) -> int:
        if self.store is not None:
            return self.store.delete_user_data(owner_id)
        keys = [key for key in self._events if key[0] == owner_id]
        removed = sum(len(self._events.pop(key)) for key in keys)
        self._consents = {item for item in self._consents if item[0] != owner_id}
        return removed
