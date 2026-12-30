"""User-owned named Buddy personas with independent avatar and speech settings.

Identity labels never determine appearance, voice, personality, or capability.
The module stores references and user-authored preferences, not biometric media.
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Protocol

from .profile import BuddyCustomizationError, BuddyProfile

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{1,79}$")


@dataclass(frozen=True)
class AvatarAppearance:
    """Open-vocabulary appearance choices explicitly selected by the user."""

    visual_style: str = "illustrated"
    skin_tone: str = ""
    hair_style: str = ""
    hair_color: str = ""
    eye_style_or_color: str = ""
    face_features: str = ""
    clothing: str = ""
    cultural_attire: str = ""
    accessories: str = ""
    body_presentation: str = ""
    background: str = ""
    reference_asset_id: str | None = None

    def validate(self) -> None:
        for key, value in asdict(self).items():
            if value is not None and (not isinstance(value, str) or len(value) > 240):
                raise BuddyCustomizationError(
                    f"Avatar field {key} must be text of at most 240 characters."
                )
        if self.reference_asset_id and not _SAFE_ID.fullmatch(self.reference_asset_id):
            raise BuddyCustomizationError("Avatar reference asset id is invalid.")

    def to_dict(self) -> dict[str, Any]:
        self.validate()
        return {
            **asdict(self),
            "user_selected": True,
            "identity_to_appearance_inference": False,
        }


@dataclass(frozen=True)
class VoicePreferences:
    """Speech direction; provider voice IDs are references, never voice-clone authorization."""

    language: str = "en-US"
    regional_voice_notes: str = ""
    voice_preset_id: str = "voice-neutral-guide"
    provider_voice_id: str | None = None
    speaking_rate: float = 1.0
    pitch: float = 1.0
    expressiveness: float = 0.5
    pronunciation_guide: dict[str, str] = field(default_factory=dict)
    preferred_tone: str = "natural and clear"
    accessibility_notes: str = ""

    def validate(self) -> None:
        if (
            not isinstance(self.language, str)
            or not self.language.strip()
            or len(self.language) > 35
        ):
            raise BuddyCustomizationError("A valid language/locale is required.")
        for name, value in (
            ("speaking_rate", self.speaking_rate),
            ("pitch", self.pitch),
        ):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not 0.5 <= value <= 2.0
            ):
                raise BuddyCustomizationError(f"{name} must be between 0.5 and 2.0.")
        if (
            isinstance(self.expressiveness, bool)
            or not isinstance(self.expressiveness, (int, float))
            or not 0.0 <= self.expressiveness <= 1.0
        ):
            raise BuddyCustomizationError("expressiveness must be between 0.0 and 1.0.")
        if self.provider_voice_id is not None and (
            not isinstance(self.provider_voice_id, str)
            or not _SAFE_ID.fullmatch(self.provider_voice_id)
        ):
            raise BuddyCustomizationError(
                "Provider voice id must be a safe opaque identifier."
            )
        if (
            len(self.regional_voice_notes) > 240
            or len(self.preferred_tone) > 120
            or len(self.accessibility_notes) > 240
        ):
            raise BuddyCustomizationError(
                "Voice preference text exceeds the supported length."
            )
        if len(self.pronunciation_guide) > 100 or any(
            not isinstance(k, str)
            or not isinstance(v, str)
            or not k.strip()
            or len(k) > 100
            or len(v) > 160
            for k, v in self.pronunciation_guide.items()
        ):
            raise BuddyCustomizationError(
                "Pronunciation entries must be short text pairs."
            )

    def to_dict(self) -> dict[str, Any]:
        self.validate()
        return {
            **asdict(self),
            "user_configured": True,
            "voice_cloning_authorized": False,
        }


@dataclass(frozen=True)
class CustomBuddyPersona:
    """A named, independently configurable Buddy character owned by one user."""

    persona_id: str
    profile: BuddyProfile
    avatar: AvatarAppearance = field(default_factory=AvatarAppearance)
    voice: VoicePreferences = field(default_factory=VoicePreferences)

    def validate(self) -> None:
        if not _SAFE_ID.fullmatch(self.persona_id):
            raise BuddyCustomizationError("Persona id is invalid.")
        self.profile.validate()
        self.avatar.validate()
        self.voice.validate()
        if self.voice.voice_preset_id != self.profile.voice_preset_id:
            raise BuddyCustomizationError(
                "Voice preset must match the validated Buddy profile preset."
            )

    def to_dict(self) -> dict[str, Any]:
        self.validate()
        return {
            "schema": "dreamco.custom_buddy_persona.v1",
            "persona_id": self.persona_id,
            "display_name": self.profile.label,
            "profile": self.profile.to_public_dict(),
            "avatar": self.avatar.to_dict(),
            "voice": self.voice.to_dict(),
            "ownership": {
                "owner_user_id": self.profile.owner_user_id,
                "user_owned": True,
            },
        }


class SpeechAdapter(Protocol):
    """A real TTS integration must implement this contract and return its own result."""

    def synthesize(self, text: str, *, voice: dict[str, Any]) -> Any: ...


class PersonaRegistry:
    """Owner-scoped persona registry. Persistence is local JSON, not cloud sync."""

    def __init__(self, root: Path = Path("build/personas")) -> None:
        self.root = Path(root)
        self._personas: dict[tuple[str, str], CustomBuddyPersona] = {}

    def add(self, persona: CustomBuddyPersona) -> dict[str, Any]:
        persona.validate()
        key = (persona.profile.owner_user_id, persona.persona_id)
        if key in self._personas:
            raise BuddyCustomizationError("Persona id already exists for this owner.")
        self._personas[key] = persona
        return persona.to_dict()

    def get(self, owner_user_id: str, persona_id: str) -> CustomBuddyPersona:
        try:
            return self._personas[(owner_user_id, persona_id)]
        except KeyError as exc:
            raise KeyError("Persona not found for this owner.") from exc

    def list_for_owner(self, owner_user_id: str) -> list[dict[str, Any]]:
        return [
            p.to_dict()
            for (owner, _), p in self._personas.items()
            if owner == owner_user_id
        ]

    def save(self, owner_user_id: str, persona_id: str) -> Path:
        persona = self.get(owner_user_id, persona_id)
        owner_dir = self.root / str(uuid.uuid5(uuid.NAMESPACE_URL, owner_user_id))
        owner_dir.mkdir(parents=True, exist_ok=True)
        path = owner_dir / f"{persona_id}.json"
        path.write_text(
            json.dumps(persona.to_dict(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return path

    @staticmethod
    def speech_request(persona: CustomBuddyPersona, text: str) -> dict[str, Any]:
        persona.validate()
        if not isinstance(text, str) or not text.strip() or len(text) > 100_000:
            raise BuddyCustomizationError(
                "Speech text must contain 1 to 100000 characters."
            )
        return {
            "text": text,
            "voice": persona.voice.to_dict(),
            "display_name": persona.profile.label,
            "disclosure": "AI-generated speech; not a real person's voice unless separately authorized by a compliant provider workflow.",
        }

    @classmethod
    def speak(
        cls, persona: CustomBuddyPersona, text: str, adapter: SpeechAdapter
    ) -> Any:
        """Delegate to a connected TTS adapter; never fabricate a successful audio result."""
        request = cls.speech_request(persona, text)
        return adapter.synthesize(request["text"], voice=request["voice"])
