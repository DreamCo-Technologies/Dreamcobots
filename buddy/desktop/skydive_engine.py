"""Governed desktop vision/action core for native Buddy desktop hosts.

The native host supplies capture/accessibility. Every real action is delegated
to the canonical MasterFrontierEngine; this module never calls OS input APIs
directly and never treats a caller-provided boolean as an approval credential.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Protocol


class DesktopBlocked(PermissionError):
    pass


class DesktopBackend(Protocol):
    def active_window(self) -> Mapping[str, Any]: ...
    def capture_active_window(self) -> bytes: ...


@dataclass(frozen=True)
class DesktopAction:
    kind: str
    x: int | None = None
    y: int | None = None
    key: str | None = None
    text: str | None = None
    amount: int | None = None

    def as_dict(self) -> dict[str, Any]:
        return {k: v for k, v in {
            "kind": self.kind, "x": self.x, "y": self.y, "key": self.key,
            "text": self.text, "amount": self.amount,
        }.items() if v is not None}


class BuddyDesktopEngine:
    """Two-brain router with active-window scope, dry-run and governed execution."""

    REFLEX = {
        "scroll down": DesktopAction("scroll", amount=500),
        "scroll up": DesktopAction("scroll", amount=-500),
    }
    ALLOWED_ACTIONS = {"click", "keypress", "scroll", "type_text"}

    def __init__(self, backend: DesktopBackend | None, *,
                 policy: Callable[[str, Mapping[str, Any]], str],
                 governed_engine: Any | None = None,
                 deep_planner: Callable[[bytes, str], DesktopAction] | None = None,
                 max_frame_bytes: int = 12_000_000) -> None:
        self.backend = backend
        self.policy = policy
        self.governed_engine = governed_engine
        self.deep_planner = deep_planner
        self.max_frame_bytes = max_frame_bytes
        self._interrupted = threading.Event()
        self._last_window_id: str | None = None

    def interrupt(self) -> None:
        """Cooperative stop; native hosts must also bind an OS-level emergency hotkey."""
        self._interrupted.set()

    def resume(self) -> None:
        self._interrupted.clear()

    def observe(self) -> dict[str, Any]:
        backend = self._require_backend()
        window = backend.active_window()
        if not isinstance(window, Mapping) or not window.get("window_id"):
            raise DesktopBlocked("active_window_identity_unavailable")
        frame = backend.capture_active_window()
        if not isinstance(frame, bytes) or not frame or len(frame) > self.max_frame_bytes:
            raise DesktopBlocked("active_window_capture_invalid_or_too_large")
        self._last_window_id = str(window["window_id"])
        return {"window": dict(window), "frame": frame, "captured_at": time.time(),
                "privacy_scope": "active_window_only"}

    def plan(self, instruction: str) -> tuple[DesktopAction, str]:
        if not isinstance(instruction, str) or not instruction.strip():
            raise ValueError("instruction is required")
        observation = self.observe()
        normalized = instruction.casefold().strip()
        reflex = self.REFLEX.get(normalized)
        if reflex is not None:
            return reflex, "local_reflex"
        if self.deep_planner is None:
            raise DesktopBlocked("deep_vision_planner_unavailable")
        action = self.deep_planner(observation["frame"], instruction)
        if not isinstance(action, DesktopAction):
            raise DesktopBlocked("planner_must_return_desktop_action")
        return action, "deep_vision"

    def execute(self, action: DesktopAction, *, dry_run: bool = True,
                approval_record: Mapping[str, Any] | None = None) -> dict[str, Any]:
        if self._interrupted.is_set():
            raise DesktopBlocked("desktop_emergency_stop_active")
        backend = self._require_backend()
        if not isinstance(action, DesktopAction) or action.kind not in self.ALLOWED_ACTIONS:
            raise DesktopBlocked("unsupported_desktop_action")
        payload = action.as_dict()
        window = backend.active_window()
        window_id = str(window.get("window_id", "")) if isinstance(window, Mapping) else ""
        if not window_id or window_id != self._last_window_id:
            raise DesktopBlocked("active_window_changed_reobserve_before_action")
        if action.kind == "click":
            if action.x is None or action.y is None:
                raise ValueError("click requires x and y")
            width, height = int(window.get("width", 0)), int(window.get("height", 0))
            if width <= 0 or height <= 0 or not (0 <= action.x < width and 0 <= action.y < height):
                raise DesktopBlocked("click_coordinates_outside_active_window")
        if action.kind == "keypress" and (not action.key or len(action.key) > 32):
            raise ValueError("keypress requires a bounded key identifier")
        if action.kind == "scroll" and (action.amount is None or abs(action.amount) > 5000):
            raise ValueError("scroll amount outside supported bounds")
        if action.kind == "type_text" and (not isinstance(action.text, str) or not action.text or len(action.text) > 2000):
            raise ValueError("type_text requires 1-2000 characters")
        decision = self.policy("desktop:" + action.kind, payload)
        if decision not in {"AUTO_ALLOW", "REQUIRE_APPROVAL", "BLOCK"}:
            raise DesktopBlocked("invalid_desktop_policy_decision")
        if decision == "BLOCK":
            raise DesktopBlocked("desktop_action_blocked_by_policy")
        if dry_run:
            return {"status": "dry_run", "action": payload, "window_id": window_id,
                    "executed": False, "policy": decision}
        if self.governed_engine is None or not callable(getattr(self.governed_engine, "run", None)):
            raise DesktopBlocked("canonical_governed_execution_engine_not_connected")
        if self._interrupted.is_set():
            raise DesktopBlocked("desktop_emergency_stop_active")
        result = self.governed_engine.run(
            "desktop:" + action.kind,
            {"window_id": window_id, "action": payload},
            approval_record=approval_record,
        )
        if not isinstance(result, Mapping) or result.get("status") != "VERIFIED":
            raise DesktopBlocked("canonical_governed_execution_not_verified")
        return {"status": "verified", "action": payload, "window_id": window_id,
                "executed": True, "governed_receipt": dict(result), "policy": decision}

    def duplex_turn(self, *, instruction: str, audio_transcript: str | None = None,
                    dry_run: bool = True,
                    approval_record: Mapping[str, Any] | None = None) -> dict[str, Any]:
        if self._interrupted.is_set():
            return {"status": "interrupted", "executed": False}
        utterance = audio_transcript.strip() if audio_transcript and audio_transcript.strip() else instruction
        if utterance.casefold().strip() in {"pause buddy", "stop buddy", "emergency stop"}:
            self.interrupt()
            return {"status": "interrupted", "executed": False}
        action, brain = self.plan(utterance)
        if self._interrupted.is_set():
            return {"status": "interrupted", "brain": brain, "executed": False}
        result = self.execute(action, dry_run=dry_run, approval_record=approval_record)
        return {"status": result["status"], "brain": brain, "action_result": result}

    def _require_backend(self) -> DesktopBackend:
        if self.backend is None:
            raise DesktopBlocked("native_desktop_backend_not_connected")
        required = ("active_window", "capture_active_window")
        if any(not callable(getattr(self.backend, name, None)) for name in required):
            raise DesktopBlocked("native_desktop_backend_contract_incomplete")
        return self.backend
