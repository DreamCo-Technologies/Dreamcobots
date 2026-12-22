"""Buddy's safe, provider-neutral game companion interfaces."""

from .contracts import GameAdapter, GameAdapterRegistry, GameEvent, GameSession
from .fortnite import FortniteIslandMetricsAdapter

__all__ = [
    "FortniteIslandMetricsAdapter",
    "GameAdapter",
    "GameAdapterRegistry",
    "GameEvent",
    "GameSession",
]
