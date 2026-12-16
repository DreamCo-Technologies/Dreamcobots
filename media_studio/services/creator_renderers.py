"""Concrete local voiceover renderer adapter for the Creator Pipeline.

The adapter uses the existing VoiceStudio and its configured local speech engine.
For voice cloning this means a configured, independently verified MOSS-TTS-Nano
engine and encrypted reference audio in CAP-11 storage. No cloud voice service is
called by this adapter.
"""
from __future__ import annotations

import json
from typing import Any, Iterable

from .creator_pipeline import (
    PURPOSE_BY_TYPE,
    CreatorAuthorizationError,
    CreatorRequestError,
    RenderedArtifact,
)


MOSS_MODEL_ID = "OpenMOSS-Team/MOSS-TTS-Nano-100M-ONNX"

VOICEOVER_TYPES = frozenset({"voiceover", "podcast", "audiobook"})


class MossVoiceoverRenderer:
    """Render narrated audio using a consent-gated local VoiceStudio engine."""

    supported_production_types = VOICEOVER_TYPES

    def __init__(self, voice_studio: Any) -> None:
        if not callable(getattr(voice_studio, "synthesize", None)) or not getattr(voice_studio, "engine", None):
            raise TypeError("voice_studio must provide a configured engine and synthesize method")
        self.voice_studio = voice_studio

    def render(
        self,
        request: dict[str, Any],
        *,
        tenant_id: str,
        authenticated_owner_id: str,
    ) -> Iterable[RenderedArtifact]:
        production_type = request.get("production_type")
        if production_type not in VOICEOVER_TYPES:
            raise CreatorRequestError(
                "MOSS voiceover renderer supports voiceover, podcast and audiobook jobs only"
            )
        script_text = request.get("script_text")
        if not isinstance(script_text, str) or not script_text.strip():
            raise CreatorRequestError("voiceover, podcast and audiobook jobs require script_text")
        reference_text = request.get("reference_text")
        if not isinstance(reference_text, str) or not reference_text.strip() or len(reference_text) > 4000:
            raise CreatorRequestError("voiceover, podcast and audiobook jobs require the exact reference_text transcript")
        assets = request.get("assets")
        if not isinstance(assets, list):
            raise CreatorRequestError("voiceover asset bindings are invalid")
        voice_assets = [asset for asset in assets if isinstance(asset, dict) and asset.get("modality") == "voice"]
        if len(voice_assets) != 1:
            raise CreatorRequestError("voiceover generation requires exactly one authorized voice asset")
        voice_asset = voice_assets[0]
        if voice_asset.get("source_type") not in {"self", "collaborator_approved"}:
            raise CreatorAuthorizationError(
                "voice cloning requires the user's own voice or an explicitly consented collaborator voice"
            )
        engine_model_id = getattr(self.voice_studio.engine, "model_id", None)
        if engine_model_id != MOSS_MODEL_ID:
            raise CreatorAuthorizationError("MOSS voiceover adapter requires the pinned MOSS-TTS-Nano model")
        if engine_model_id not in request.get("model_ids", []):
            raise CreatorAuthorizationError("the configured voice engine is not included in the approved model set")
        commercial = request.get("commercial_intent") is True
        purpose = "commercials" if commercial else PURPOSE_BY_TYPE.get(production_type)
        if purpose is None:
            raise CreatorRequestError("voiceover purpose is unsupported")

        speech = self.voice_studio.synthesize(
            tenant_id=tenant_id,
            authenticated_requester_id=authenticated_owner_id,
            voice_asset_id=voice_asset["asset_id"],
            text=script_text,
            reference_text=reference_text,
            purpose=purpose,
            require_commercial=commercial,
            synthetic_disclosure_provided=bool(request.get("synthetic_disclosure_text")),
            attribution_included=bool(request.get("attribution_text")),
        )
        if speech.model_id != engine_model_id or not isinstance(speech.audio, bytes) or not speech.audio:
            raise CreatorAuthorizationError("voice engine returned an unexpected model or invalid audio artifact")
        metadata = {
            "model_id": speech.model_id,
            "sample_rate": speech.sample_rate,
            "channels": speech.channels,
            "duration_seconds": speech.duration_seconds,
            "sha256": speech.sha256,
            "voice_asset_id": voice_asset["asset_id"],
            "purpose": purpose,
            "commercial_intent": commercial,
        }
        return (
            RenderedArtifact("voiceover.wav", "audio/wav", speech.audio),
            RenderedArtifact(
                "voiceover-metadata.json",
                "application/json",
                json.dumps(metadata, sort_keys=True, separators=(",", ":")).encode("utf-8"),
            ),
        )
