"""Local-first, consent-gated visual assistance primitives for Buddy."""

from .contracts import VisualSession
from .engine import BuddyVisionEngine, VisionObservation

__all__ = ["BuddyVisionEngine", "VisionObservation", "VisualSession"]
