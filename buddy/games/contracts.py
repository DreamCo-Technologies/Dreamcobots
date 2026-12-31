"""Provider-neutral contracts for safe game companion observations."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import MappingProxyType
from typing import Any, Protocol, runtime_checkable

_GAME_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_PLATFORM_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_EVENT_NAME = re.compile(r"^[a-zA-Z][a-zA-Z0-9_.-]{0,63}$")
_SOURCE_ID = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$")


def _validate_timestamp(value: str, field_name: str) -> None:
    if not isinstance(value, str):
        raise TypeError(f"{field_name} must be an ISO-8601 string")
    candidate = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(candidate)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a valid ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field_name} must include a timezone")


def _freeze_json(value: Any) -> Any:
    if isinstance(value, dict):
        return MappingProxyType(
            {key: _freeze_json(item) for key, item in value.items()}
        )
    if isinstance(value, list):
        return tuple(_freeze_json(item) for item in value)
    return value


def _validated_attributes(value: Any) -> Mapping[str, Any]:
    if not isinstance(value, dict):
        raise TypeError("event attributes must be an object")
    if len(value) > 32:
        raise ValueError("event attributes exceed the allowed field count")
    if any(not isinstance(key, str) or not key or len(key) > 64 for key in value):
        raise ValueError("event attribute keys must be 1-64 character strings")
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, RecursionError) as exc:
        raise ValueError("event attributes must contain finite JSON values") from exc
    if len(encoded) > 8192:
        raise ValueError("event attributes exceed the 8192-byte limit")
    return _freeze_json(value)


@dataclass(frozen=True)
class GameEvent:
    game_id: str
    event_name: str
    occurred_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    source: str = "user_note"
    attributes: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.game_id, str) or not _GAME_ID.fullmatch(self.game_id):
            raise ValueError("game_id must be a lowercase stable identifier")
        if not isinstance(self.event_name, str) or not _EVENT_NAME.fullmatch(
            self.event_name
        ):
            raise ValueError("event_name must be a short identifier")
        if not isinstance(self.source, str) or not _SOURCE_ID.fullmatch(self.source):
            raise ValueError("source must be a stable lowercase identifier")
        _validate_timestamp(self.occurred_at, "occurred_at")
        object.__setattr__(self, "attributes", _validated_attributes(self.attributes))


@dataclass
class GameSession:
    game_id: str
    platform: str
    started_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    events: list[GameEvent] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not isinstance(self.game_id, str) or not _GAME_ID.fullmatch(self.game_id):
            raise ValueError("game_id must be a lowercase stable identifier")
        if not isinstance(self.platform, str) or not _PLATFORM_ID.fullmatch(
            self.platform
        ):
            raise ValueError("platform must be a stable lowercase identifier")
        _validate_timestamp(self.started_at, "started_at")

    def add_event(self, event: GameEvent) -> None:
        if not isinstance(event, GameEvent):
            raise TypeError("event must be a GameEvent")
        if event.game_id != self.game_id:
            raise ValueError("event game_id must match the session")
        if len(self.events) >= 10000:
            raise ValueError("session event limit reached")
        self.events.append(event)

    def add_note(self, note: str) -> None:
        if not isinstance(note, str):
            raise TypeError("note must be a string")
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
