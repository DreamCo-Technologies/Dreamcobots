"""Consent-bound bridge between Buddy personas and Media Studio identity vault."""

from __future__ import annotations

import re
from typing import Any, Protocol


class PersonaMediaError(RuntimeError):
    pass


class ConsentVaultProtocol(Protocol):
    def load_verified_embeddings(
        self, identity_id: str, project_id: str, device: str = "cpu"
    ) -> dict[str, Any]: ...


class BuddyPersonaMediaBridge:
    def __init__(
        self,
        consent_vault: ConsentVaultProtocol,
        project_id: str,
        runtime_status: dict[str, Any],
        authorized_identity_ids: set[str],
    ):
        if not project_id.strip():
            raise ValueError("A project id is required.")
        if not authorized_identity_ids:
            raise PermissionError(
                "An authenticated consent grant must supply authorized identity ids."
            )
        self.consent_vault = consent_vault
        self.project_id = project_id
        self.runtime_status = dict(runtime_status)
        self.authorized_identity_ids = frozenset(authorized_identity_ids)

    @staticmethod
    def _identity_id(persona: Any) -> str:
        profile = getattr(persona, "profile", None)
        identity = getattr(profile, "custom_media_identity", None)
        if identity is None:
            raise PersonaMediaError(
                "This persona has no enrolled real-person media identity."
            )
        identity.validate()
        subject_ref = identity.subject_reference
        if not isinstance(subject_ref, str) or not re.fullmatch(
            r"id_[A-Fa-f0-9]{32}", subject_ref
        ):
            raise PersonaMediaError(
                "Persona subject_reference must be an identity id issued by the Media Studio consent vault."
            )
        return subject_ref

    def _authorized_identity_id(self, persona: Any) -> str:
        identity_id = self._identity_id(persona)
        if identity_id not in self.authorized_identity_ids:
            raise PermissionError(
                "Identity is not in the authenticated user consent grant."
            )
        return identity_id

    def resolve_voice_embedding(self, persona: Any, device: str = "cpu") -> Any:
        identity = getattr(persona.profile, "custom_media_identity", None)
        if identity is None:
            raise PersonaMediaError(
                "This persona has no enrolled real-person media identity."
            )
        if not identity.voice_use_approved:
            raise PermissionError("This persona has no explicit voice-use approval.")
        if not self.runtime_status.get("stage1_loaded", False):
            raise PersonaMediaError(
                "Stage 1 speaker/acoustic checkpoints are not verified and loaded."
            )
        identity_id = self._authorized_identity_id(persona)
        record = self.consent_vault.load_verified_embeddings(
            identity_id, self.project_id, device=device
        )
        embedding = record.get("voice_emb")
        if embedding is None:
            raise PersonaMediaError(
                "The consent vault has no verified voice embedding for this identity."
            )
        return embedding

    def resolve_face_embedding(self, persona: Any, device: str = "cpu") -> Any:
        identity = getattr(persona.profile, "custom_media_identity", None)
        if identity is None:
            raise PersonaMediaError(
                "This persona has no enrolled real-person media identity."
            )
        if not identity.likeness_use_approved:
            raise PermissionError("This persona has no explicit likeness-use approval.")
        if not self.runtime_status.get("stage2_3_loaded", False):
            raise PersonaMediaError(
                "Stage 2/3 image checkpoints are not verified and loaded."
            )
        if not self.runtime_status.get("capabilities", {}).get(
            "face_identity_conditioning", False
        ):
            raise PersonaMediaError(
                "Trained face-identity conditioning is unavailable in the current Media Studio runtime."
            )
        identity_id = self._authorized_identity_id(persona)
        record = self.consent_vault.load_verified_embeddings(
            identity_id, self.project_id, device=device
        )
        embedding = record.get("face_emb")
        if embedding is None:
            raise PersonaMediaError(
                "The consent vault has no verified face embedding for this identity."
            )
        return embedding

    def speech_readiness(self) -> dict[str, Any]:
        caps = self.runtime_status.get("capabilities", {})
        ready = bool(caps.get("voice_waveform_generation"))
        return {
            "stage1_checkpoint_loaded": bool(self.runtime_status.get("stage1_loaded")),
            "voice_mel_generation": bool(caps.get("voice_mel_generation")),
            "voice_waveform_generation": ready,
            "ready_to_speak_audio": ready,
            "reason": (
                None
                if ready
                else "A trained, verified waveform vocoder and end-to-end speech runtime are not available."
            ),
        }

    def avatar_readiness(self) -> dict[str, Any]:
        caps = self.runtime_status.get("capabilities", {})
        ready = bool(
            self.runtime_status.get("stage2_3_loaded")
            and caps.get("face_identity_conditioning")
        )
        return {
            "stage2_3_checkpoint_loaded": bool(
                self.runtime_status.get("stage2_3_loaded")
            ),
            "face_identity_conditioning": bool(caps.get("face_identity_conditioning")),
            "ready_for_identity_preserving_generation": ready,
            "reason": (
                None
                if ready
                else "Trained, verified face-identity conditioning is not available."
            ),
        }

    def synthesize_voice(self, persona: Any, text: str, adapter: Any) -> Any:
        readiness = self.speech_readiness()
        if not readiness["ready_to_speak_audio"]:
            raise PersonaMediaError(readiness["reason"])
        embedding = self.resolve_voice_embedding(persona)
        return adapter.synthesize(
            text, voice=persona.voice.to_dict(), speaker_embedding=embedding
        )

    def generate_identity_avatar(self, persona: Any, prompt: str, adapter: Any) -> Any:
        readiness = self.avatar_readiness()
        if not readiness["ready_for_identity_preserving_generation"]:
            raise PersonaMediaError(readiness["reason"])
        embedding = self.resolve_face_embedding(persona)
        return adapter.generate(
            prompt, appearance=persona.avatar.to_dict(), face_embedding=embedding
        )
