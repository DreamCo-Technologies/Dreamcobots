"""Governed desktop vision/action core for native Buddy desktop hosts.

The native host supplies capture/accessibility. Every real action is delegated
to the canonical MasterFrontierEngine; this module never calls OS input APIs
directly and never treats a caller-provided boolean as an approval credential.
"""
from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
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
                 learning_database: str | None = None,
                 learning_evidence_verifier: Callable[[Mapping[str, Any], Mapping[str, Any]], bool] | None = None,
                 deep_planner: Callable[[bytes, str], DesktopAction] | None = None,
                 local_planner_verifier: Callable[[Callable[[bytes, str], DesktopAction]], bool] | None = None,
                 max_frame_bytes: int = 12_000_000) -> None:
        self.backend = backend
        self.policy = policy
        self.governed_engine = governed_engine
        self.learning_database = learning_database
        self.learning_evidence_verifier = learning_evidence_verifier
        self.deep_planner = deep_planner
        self.local_planner_verifier = local_planner_verifier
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
        if self.local_planner_verifier is None:
            raise DesktopBlocked("local_planner_attestation_unavailable")
        try:
            planner_verified = self.local_planner_verifier(self.deep_planner)
        except Exception as exc:
            raise DesktopBlocked("local_planner_attestation_failed") from exc
        if planner_verified is not True:
            raise DesktopBlocked("screen_content_requires_verified_local_planner")
        action = self.deep_planner(observation["frame"], instruction)
        if not isinstance(action, DesktopAction):
            raise DesktopBlocked("planner_must_return_desktop_action")
        return action, "deep_vision"

    def execute(self, action: DesktopAction, *, dry_run: bool = True,
                approval_record: Mapping[str, Any] | None = None,
                learning_opt_in: bool = False,
                learning_context: Mapping[str, Any] | None = None) -> dict[str, Any]:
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
        if not dry_run and decision == "REQUIRE_APPROVAL" and approval_record is None:
            raise DesktopBlocked("desktop_action_requires_signed_approval_record")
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
        learning_status = "not_requested"
        if learning_opt_in is True:
            learning_status = self._record_learning_trace(
                action=action, result=result, context=learning_context
            )
        return {"status": "verified", "action": payload, "window_id": window_id,
                "executed": True, "governed_receipt": dict(result), "policy": decision,
                "learning_trace_status": learning_status}

    def duplex_turn(self, *, instruction: str, audio_transcript: str | None = None,
                    dry_run: bool = True,
                    approval_record: Mapping[str, Any] | None = None,
                    learning_opt_in: bool = False,
                    learning_context: Mapping[str, Any] | None = None) -> dict[str, Any]:
        if self._interrupted.is_set():
            return {"status": "interrupted", "executed": False}
        utterance = audio_transcript.strip() if audio_transcript and audio_transcript.strip() else instruction
        if utterance.casefold().strip() in {"pause buddy", "stop buddy", "emergency stop"}:
            self.interrupt()
            return {"status": "interrupted", "executed": False}
        action, brain = self.plan(utterance)
        if self._interrupted.is_set():
            return {"status": "interrupted", "brain": brain, "executed": False}
        result = self.execute(action, dry_run=dry_run, approval_record=approval_record,
                              learning_opt_in=learning_opt_in, learning_context=learning_context)
        return {"status": result["status"], "brain": brain, "action_result": result}

    def _record_learning_trace(self, *, action: DesktopAction, result: Mapping[str, Any],
                               context: Mapping[str, Any] | None) -> str:
        required = {
            "event_id", "repository", "branch", "commit_sha", "evidence_refs",
            "curriculum_refs", "split", "permission_approved", "source_rights_verified",
            "privacy_reviewed", "independent_holdout_id", "reviewer_label",
        }
        if not isinstance(context, Mapping) or not required.issubset(context):
            return "not_recorded_missing_independent_evidence"
        if any(context.get(key) is not True for key in
               ("permission_approved", "source_rights_verified", "privacy_reviewed")):
            return "not_recorded_consent_rights_or_privacy_gate"
        if context.get("reviewer_label") != "correct" or not context.get("independent_holdout_id"):
            return "not_recorded_independent_review_required"
        if self.learning_evidence_verifier is None:
            return "not_recorded_trusted_evidence_verifier_unavailable"
        try:
            evidence_verified = self.learning_evidence_verifier(context, result) is True
        except Exception:
            evidence_verified = False
        if not evidence_verified:
            return "not_recorded_trusted_evidence_verification_failed"
        from buddy.learning.engineering_action_trace import EngineeringActionTrace, record_trace
        receipt_sha = result.get("receipt_sha256") if isinstance(result, Mapping) else None
        receipt_signature = result.get("receipt_signature") if isinstance(result, Mapping) else None
        if not isinstance(receipt_sha, str) or len(receipt_sha) != 64 or not isinstance(receipt_signature, str) or not receipt_signature:
            return "not_recorded_missing_signed_execution_receipt"
        safe_input = {
            "action_kind": action.kind,
            "window_scope": "active_window_only",
            "screenshot_persisted": False,
            "typed_text_persisted": False,
        }
        evidence_refs = list(context["evidence_refs"])
        evidence_refs.append("sha256:" + receipt_sha)
        event = EngineeringActionTrace(
            event_id=str(context["event_id"]),
            occurred_at=datetime.now(timezone.utc).isoformat(),
            repository=str(context["repository"]),
            branch=str(context["branch"]),
            commit_sha=str(context["commit_sha"]),
            action_type="verified_desktop_action",
            tool_name="buddy.desktop.skydive_engine",
            input_summary=safe_input,
            outcome_summary="desktop_action_verified",
            status="VERIFIED",
            curriculum_refs=tuple(context["curriculum_refs"]),
            evidence_refs=tuple(evidence_refs),
            split=str(context["split"]),
            permission_approved=True,
            source_rights_verified=True,
            privacy_reviewed=True,
            independent_holdout_id=str(context["independent_holdout_id"]),
            reviewer_label="correct",
        )
        return "recorded" if record_trace(event, self.learning_database) else "already_recorded"

    def _require_backend(self) -> DesktopBackend:
        if self.backend is None:
            raise DesktopBlocked("native_desktop_backend_not_connected")
        required = ("active_window", "capture_active_window")
        if any(not callable(getattr(self.backend, name, None)) for name in required):
            raise DesktopBlocked("native_desktop_backend_contract_incomplete")
        return self.backend
