"""Structured, bounded multi-bot delegation for Buddy.

Bots are selected from an explicit registry and communicate through immutable,
hash-addressed JSON artifacts. This module does not spawn arbitrary processes,
grant tools, or bypass the shared governed execution spine.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Mapping


class SwarmBlocked(PermissionError):
    pass


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def artifact_digest(value: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_json(dict(value))).hexdigest()


@dataclass(frozen=True)
class BotSpec:
    bot_id: str
    capabilities: frozenset[str]
    max_concurrent_tasks: int = 1
    enabled: bool = True

    def validate(self) -> None:
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,95}", self.bot_id):
            raise ValueError("invalid canonical bot_id")
        if not self.capabilities or any(not c.strip() for c in self.capabilities):
            raise ValueError("bot must declare non-empty capabilities")
        if not 1 <= self.max_concurrent_tasks <= 8:
            raise ValueError("max_concurrent_tasks must be between 1 and 8")


class BotSwarmRoom:
    """In-memory orchestration coordinator; durable jobs belong in DurableTaskQueue."""

    def __init__(self, bots: Mapping[str, BotSpec], *,
                 artifact_verifier: Callable[[str, Mapping[str, Any]], bool]) -> None:
        self.bots = dict(bots)
        self.artifact_verifier = artifact_verifier
        for key, spec in self.bots.items():
            spec.validate()
            if key != spec.bot_id:
                raise ValueError("bot registry key must equal canonical bot_id")
        self.rooms: dict[str, dict[str, Any]] = {}
        self._active: dict[str, int] = {}

    def create_room(self, owner_id: str, objective: str, *, max_handoffs: int = 12) -> dict[str, Any]:
        if not owner_id.strip() or not objective.strip():
            raise ValueError("owner_id and objective are required")
        if not 1 <= max_handoffs <= 40:
            raise ValueError("max_handoffs must be between 1 and 40")
        room_id = str(uuid.uuid4())
        room = {
            "schema": "dreamco.bot_swarm_room.v1",
            "room_id": room_id,
            "owner_id": owner_id,
            "objective": objective,
            "status": "active",
            "max_handoffs": max_handoffs,
            "handoffs": [],
            "created_at": time.time(),
        }
        self.rooms[room_id] = room
        return self.inspect(room_id, owner_id=owner_id)

    def delegate(self, room_id: str, *, owner_id: str, from_bot: str, to_bot: str,
                 capability: str, task: Mapping[str, Any], parent_handoff_id: str | None = None) -> dict[str, Any]:
        room = self._room(room_id, owner_id)
        if room["status"] != "active":
            raise SwarmBlocked("room_not_active")
        if len(room["handoffs"]) >= room["max_handoffs"]:
            raise SwarmBlocked("room_handoff_limit_reached")
        source = self.bots.get(from_bot)
        target = self.bots.get(to_bot)
        if source is None or target is None or not source.enabled or not target.enabled:
            raise SwarmBlocked("unknown_or_disabled_bot")
        if capability not in target.capabilities:
            raise SwarmBlocked("target_bot_lacks_capability")
        if from_bot != "chief-of-staff" and capability not in source.capabilities:
            raise SwarmBlocked("source_bot_cannot_delegate_this_capability")
        if parent_handoff_id and not any(h["handoff_id"] == parent_handoff_id for h in room["handoffs"]):
            raise SwarmBlocked("parent_handoff_not_in_room")
        json.dumps(dict(task), sort_keys=True, allow_nan=False)
        handoff = {
            "schema": "dreamco.bot_handoff.v1",
            "handoff_id": str(uuid.uuid4()),
            "room_id": room_id,
            "owner_id": owner_id,
            "from_bot": from_bot,
            "to_bot": to_bot,
            "capability": capability,
            "task": dict(task),
            "parent_handoff_id": parent_handoff_id,
            "status": "dispatched",
            "created_at": time.time(),
            "claimed_at": None,
            "artifact": None,
        }
        room["handoffs"].append(handoff)
        return dict(handoff)


    def claim_handoff(self, room_id: str, handoff_id: str, *, owner_id: str,
                      bot_id: str) -> dict[str, Any]:
        room = self._room(room_id, owner_id)
        handoff = self._handoff(room, handoff_id)
        if handoff["status"] != "dispatched" or handoff["to_bot"] != bot_id:
            raise SwarmBlocked("handoff_not_available_to_this_bot")
        spec = self.bots.get(bot_id)
        if spec is None or not spec.enabled:
            raise SwarmBlocked("bot_not_enabled")
        active = self._active.get(bot_id, 0)
        if active >= spec.max_concurrent_tasks:
            raise SwarmBlocked("bot_concurrency_limit_reached")
        self._active[bot_id] = active + 1
        handoff["status"] = "claimed"
        handoff["claimed_at"] = time.time()
        return dict(handoff)

    def complete_handoff(self, room_id: str, handoff_id: str, *, owner_id: str,
                         bot_id: str, artifact: Mapping[str, Any], evidence_ref: str) -> dict[str, Any]:
        room = self._room(room_id, owner_id)
        handoff = self._handoff(room, handoff_id)
        if handoff["status"] != "claimed" or handoff["to_bot"] != bot_id:
            raise SwarmBlocked("handoff_not_claimed_by_completing_bot")
        if not evidence_ref.strip() or not self.artifact_verifier(evidence_ref, artifact):
            handoff["status"] = "rejected"
            self._active[bot_id] = max(0, self._active.get(bot_id, 1) - 1)
            raise SwarmBlocked("artifact_evidence_not_verified")
        digest = artifact_digest(artifact)
        handoff["artifact"] = {
            "sha256": digest,
            "evidence_ref": evidence_ref,
            "content": dict(artifact),
        }
        handoff["status"] = "verified"
        handoff["completed_at"] = time.time()
        self._active[bot_id] = max(0, self._active.get(bot_id, 1) - 1)
        return dict(handoff)


    def fail_handoff(self, room_id: str, handoff_id: str, *, owner_id: str,
                     bot_id: str, error_code: str) -> dict[str, Any]:
        room = self._room(room_id, owner_id)
        handoff = self._handoff(room, handoff_id)
        if handoff["status"] != "claimed" or handoff["to_bot"] != bot_id:
            raise SwarmBlocked("handoff_not_claimed_by_failing_bot")
        handoff["status"] = "failed"
        handoff["error_code"] = str(error_code)[:128]
        handoff["completed_at"] = time.time()
        self._active[bot_id] = max(0, self._active.get(bot_id, 1) - 1)
        return dict(handoff)

    def require_owner_decision(self, room_id: str, *, owner_id: str, reason: str) -> dict[str, Any]:
        room = self._room(room_id, owner_id)
        room["status"] = "awaiting_owner"
        room["owner_decision_reason"] = reason
        return self.inspect(room_id, owner_id=owner_id)

    def resolve_owner_decision(self, room_id: str, *, owner_id: str, approved: bool) -> dict[str, Any]:
        room = self._room(room_id, owner_id)
        if room["status"] != "awaiting_owner":
            raise SwarmBlocked("room_not_awaiting_owner")
        room["status"] = "active" if approved else "blocked"
        room["owner_decision"] = "approved" if approved else "rejected"
        return self.inspect(room_id, owner_id=owner_id)

    def inspect(self, room_id: str, *, owner_id: str) -> dict[str, Any]:
        room = self._room(room_id, owner_id)
        return json.loads(json.dumps(room, sort_keys=True))

    def _room(self, room_id: str, owner_id: str) -> dict[str, Any]:
        room = self.rooms.get(room_id)
        if room is None or room["owner_id"] != owner_id:
            raise SwarmBlocked("room_not_found_or_wrong_owner")
        return room

    @staticmethod
    def _handoff(room: dict[str, Any], handoff_id: str) -> dict[str, Any]:
        for handoff in room["handoffs"]:
            if handoff["handoff_id"] == handoff_id:
                return handoff
        raise SwarmBlocked("handoff_not_found")
