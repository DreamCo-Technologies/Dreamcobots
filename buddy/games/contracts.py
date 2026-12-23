"""Provider-neutral contracts for safe game companion observations."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol, runtime_checkable

_GAME_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_EVENT_NAME = re.compile(r"^[a-zA-Z][a-zA-Z0-9_.-]{0,63}$")


@dataclass(frozen=True)
class GameEvent:
    game_id: str
    event_name: str
    occurred_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    source: str = "user_note"
    attributes: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not _GAME_ID.fullmatch(self.game_id):
            raise ValueError("game_id must be a lowercase stable identifier")
        if not _EVENT_NAME.fullmatch(self.event_name):
            raise ValueError("event_name must be a short identifier")
        if not self.source or len(self.source) > 64:
            raise ValueError("source must be 1-64 characters")
        if len(self.attributes) > 32 or len(str(self.attributes)) > 8192:
            raise ValueError("event attributes exceed the allowed size")


@dataclass
class GameSession:
    game_id: str
    platform: str
    started_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    events: list[GameEvent] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def add_event(self, event: GameEvent) -> None:
        if event.game_id != self.game_id:
            raise ValueError("event game_id must match the session")
        if len(self.events) >= 10000:
            raise ValueError("session event limit reached")
        self.events.append(event)

    def add_note(self, note: str) -> None:
        clean = note.strip()
        if not clean or len(clean) > 2000:
            raise ValueError("note must contain 1-2000 characters")
        if len(self.notes) >= 1000:
            raise ValueError("session note limit reached")
        self.notes.append(clean)


@runtime_checkable
class GameAdapter(Protocol):
    game_id: str
    display_name: str
    capabilities: frozenset[str]

    def validate_observation(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Validate and normalize one game observation."""
        raise NotImplementedError


class GameAdapterRegistry:
    """Explicit registry; never imports adapters from untrusted user input."""

    def __init__(self) -> None:
        self._adapters: dict[str, GameAdapter] = {}

    def register(self, adapter: GameAdapter) -> None:
        if not _GAME_ID.fullmatch(adapter.game_id):
            raise ValueError("adapter game_id is invalid")
        if adapter.game_id in self._adapters:
            raise ValueError(f"adapter already registered: {adapter.game_id}")
        self._adapters[adapter.game_id] = adapter

    def get(self, game_id: str) -> GameAdapter:
        try:
            return self._adapters[game_id]
        except KeyError as exc:
            raise KeyError(f"no game adapter registered for {game_id}") from exc

    def list_adapters(self) -> list[dict[str, Any]]:
        return [
            {
                "game_id": adapter.game_id,
                "display_name": adapter.display_name,
                "capabilities": sorted(adapter.capabilities),
            }
            for adapter in sorted(
                self._adapters.values(), key=lambda item: item.game_id
            )
        ]
