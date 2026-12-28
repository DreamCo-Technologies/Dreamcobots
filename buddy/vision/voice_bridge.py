"""Explicit text-only bridge from visual observations to Buddy speech output."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


class VisionVoiceBridge:
    def __init__(self, speak: Callable[[str], Any] | None = None) -> None:
        self._speak = speak

    def speak_observation(
        self, observation: dict[str, Any], *, voice_output_enabled: bool
    ) -> bool:
        if voice_output_enabled is not True or not callable(self._speak):
            return False
        if observation.get("provenance") != "vision_provider":
            return False
        summary, uncertainty = (
            observation.get("summary"),
            observation.get("uncertainty"),
        )
        if not isinstance(summary, str) or not summary.strip() or len(summary) > 2000:
            return False
        if not isinstance(uncertainty, str) or not uncertainty.strip():
            return False
        self._speak(f"{summary.strip()} Uncertainty: {uncertainty.strip()}")
        return True
