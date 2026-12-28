"""Original, policy-bounded conversational presence primitives for Buddy.

This module produces text and expression directives only. It does not perform
speech synthesis, audio/video transport, identity recognition, or consent checks.
Custom media identifiers must be resolved by the consent-gated gateway first.
"""
from __future__ import annotations

import math
import uuid
from dataclasses import dataclass
from typing import Any, Callable


_ALLOWED_EMOTIONS = frozenset({"neutral", "surprised", "excited", "confused", "frustrated"})
_SYCOPHANCY_PREFIXES = (
    "that's a great question!",
    "that is a great question!",
    "great question!",
    "absolutely!",
    "of course!",
    "you're absolutely right.",
    "you are absolutely right.",
)


@dataclass(frozen=True)
class PersonaTraitProfile:
    """Bounded style preferences; identity and consent are not persona traits."""

    persona_name: str = "Buddy"
    wit_and_curiosity: float = 0.75
    directness: float = 0.80
    warmth: float = 0.70
    expressiveness: float = 0.65
    allow_interruption: bool = True

    def validate(self) -> None:
        if (
            not isinstance(self.persona_name, str)
            or not self.persona_name.strip()
            or len(self.persona_name) > 64
            or any(ord(char) < 32 or ord(char) == 127 for char in self.persona_name)
        ):
            raise ValueError("persona_name must contain 1–64 printable non-whitespace characters")
        for name in ("wit_and_curiosity", "directness", "warmth", "expressiveness"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"{name} must be a finite number from 0.0 to 1.0")
            if not 0.0 <= float(value) <= 1.0:
                raise ValueError(f"{name} must be a finite number from 0.0 to 1.0")
        if not isinstance(self.allow_interruption, bool):
            raise ValueError("allow_interruption must be a boolean")


@dataclass(frozen=True)
class DuplexTurnDirective:
    turn_id: str
    spoken_text: str
    expression_cues: tuple[dict[str, Any], ...]
    prosody: dict[str, Any]
    interrupted_user: bool
    ai_identity_preserved: bool = True


class DuplexPersonaEngine:
    """Generate concise conversational directives without impersonation claims."""

    def __init__(self, profile: PersonaTraitProfile | None = None) -> None:
        self.profile = profile or PersonaTraitProfile()
        self.profile.validate()

    def build_system_prompt(self, domain_context: str = "") -> str:
        p = self.profile
        rules = [
            f"You are {p.persona_name}, an AI assistant created by DreamCo.",
            "Be warm, candid, curious, and concise. Give reasons for opinions.",
            "Do not agree merely to please the user; respectfully correct mistaken assumptions.",
            "Do not use empty praise, repeat the user's question, or force a follow-up question.",
            "Never claim to be human or to have human feelings, memories, or experiences.",
            "Do not infer a user's emotional state from voice, face, or appearance.",
            f"Style calibration: curiosity={p.wit_and_curiosity:.2f}, directness={p.directness:.2f}, warmth={p.warmth:.2f}, expressiveness={p.expressiveness:.2f}.",
        ]
        if domain_context.strip():
            rules.append("ACTIVE DOMAIN CONTEXT:\n" + domain_context.strip()[:12000])
        return "\n".join(rules)

    @staticmethod
    def strip_sycophancy(raw_reply: str) -> str:
        cleaned = raw_reply.strip()
        lowered = cleaned.casefold()
        for prefix in _SYCOPHANCY_PREFIXES:
            if lowered.startswith(prefix):
                cleaned = cleaned[len(prefix):].lstrip(" ,.-\n")
                break
        return cleaned

    def compute_backchannel_reaction(
        self,
        user_speech_active: bool,
        user_emotion: str = "neutral",
        speech_duration_ms: int = 0,
    ) -> dict[str, Any]:
        if not isinstance(user_speech_active, bool):
            raise ValueError("user_speech_active must be a boolean")
        if isinstance(speech_duration_ms, bool) or not isinstance(speech_duration_ms, int):
            raise ValueError("speech_duration_ms must be an integer")
        if not 0 <= speech_duration_ms <= 120000:
            raise ValueError("speech_duration_ms must be between 0 and 120000")
        emotion = user_emotion if isinstance(user_emotion, str) and user_emotion in _ALLOWED_EMOTIONS else "neutral"
        if not user_speech_active:
            return {"action": "attentive_idle", "blink_rate": "natural", "head_nod": False}
        if emotion in {"surprised", "excited"}:
            return {"action": "engaged_acknowledgment", "head_nod": True, "micro_cue": "engaged"}
        if emotion in {"confused", "frustrated"}:
            return {"action": "focused_listening", "head_nod": False, "micro_cue": "patient"}
        if speech_duration_ms > 2500:
            return {"action": "acknowledgment_nod", "head_nod": True, "micro_cue": "listening"}
        return {"action": "attentive_listening", "head_nod": False, "micro_cue": "steady"}

    def prepare_turn_directive(self, draft_response: str, interrupted_user: bool = False) -> DuplexTurnDirective:
        if not isinstance(draft_response, str):
            raise TypeError("draft_response must be text")
        spoken = self.strip_sycophancy(draft_response)
        if not spoken:
            raise ValueError("draft_response must contain non-empty text after normalization")
        if len(spoken) > 20000:
            raise ValueError("draft_response exceeds the 20000-character limit")
        if not isinstance(interrupted_user, bool):
            raise ValueError("interrupted_user must be a boolean")

        if "?" in spoken:
            expression = "curious_brow_lift"
        elif any(term in spoken.casefold() for term in ("i disagree", "not quite", "the risk is", "however")):
            expression = "thoughtful_expression"
        elif "!" in spoken:
            expression = "warm_smile"
        else:
            expression = "engaged_conversational"
        cues = (
            {"t_ms": 120, "expression": expression, "intensity": self.profile.expressiveness},
            {"t_ms": 900, "expression": "natural_blink", "intensity": 0.35},
        )
        prosody = {
            "emotion": "curious" if "?" in spoken else ("warm" if self.profile.warmth >= 0.6 else "calm"),
            "speaking_rate": 1.0,
            "pause_ms_on_comma": 160,
            "voice_binding": "synthetic_default",
            "avatar_binding": "default_avatar",
        }
        return DuplexTurnDirective(
            turn_id=uuid.uuid4().hex,
            spoken_text=spoken,
            expression_cues=cues,
            prosody=prosody,
            interrupted_user=interrupted_user,
            ai_identity_preserved=True,
        )


class DuplexSessionController:
    """Small deterministic control state machine; media transport is external."""

    def __init__(
        self,
        engine: DuplexPersonaEngine | None = None,
        cancel_playback: Callable[[], None] | None = None,
    ) -> None:
        self.engine = engine or DuplexPersonaEngine()
        self.cancel_playback = cancel_playback
        self.is_speaking = False
        self._was_interrupted = False

    def handle_incoming_event(self, event: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(event, dict):
            return {"type": "error", "detail": "Event must be a JSON object."}
        event_type = event.get("type")
        if event_type == "user_speech_start":
            if not self.engine.profile.allow_interruption:
                return {"type": "duplex_ack", "barge_in_triggered": False, "reason": "interruption_disabled"}
            interrupted = self.is_speaking
            if interrupted and self.cancel_playback is not None:
                try:
                    self.cancel_playback()
                except Exception:
                    return {"type": "error", "detail": "Playback cancellation failed; speaking state was retained."}
            self.is_speaking = False
            self._was_interrupted = self._was_interrupted or interrupted
            reaction = self.engine.compute_backchannel_reaction(
                True, str(event.get("emotion", "neutral")), 0
            )
            return {"type": "duplex_ack", "barge_in_triggered": interrupted, "avatar_reaction": reaction}
        if event_type == "user_listening_frame":
            try:
                reaction = self.engine.compute_backchannel_reaction(
                    True, event.get("emotion", "neutral"), event.get("duration_ms", 0)
                )
            except ValueError as exc:
                return {"type": "error", "detail": str(exc)}
            return {"type": "avatar_backchannel", "avatar_reaction": reaction}
        if event_type == "assistant_draft":
            try:
                directive = self.engine.prepare_turn_directive(
                    event.get("text", ""), interrupted_user=self._was_interrupted
                )
            except (TypeError, ValueError) as exc:
                return {"type": "error", "detail": str(exc)}
            self._was_interrupted = False
            self.is_speaking = True
            return {
                "type": "buddy_turn_directive",
                "turn_id": directive.turn_id,
                "spoken_text": directive.spoken_text,
                "expression_cues": list(directive.expression_cues),
                "prosody": directive.prosody,
                "ai_identity_preserved": directive.ai_identity_preserved,
            }
        if event_type == "playback_finished":
            self.is_speaking = False
            return {"type": "status", "is_speaking": False}
        return {"type": "error", "detail": "Unsupported duplex control event."}
