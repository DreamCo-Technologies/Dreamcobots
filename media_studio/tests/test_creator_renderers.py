from __future__ import annotations

import hashlib
import math
import struct
import wave
from io import BytesIO

import pytest

from media_studio.core.consent_policy import ConsentPolicyStore
from media_studio.rights.signing import LocalHmacSigner
from services.creator_pipeline import (
    AssetBinding,
    CreatorAuthorizationError,
    CreatorPipeline,
    CreatorRequestError,
    CreatorProductionRequest,
)
from services.creator_renderers import MOSS_MODEL_ID, MossVoiceoverRenderer
from services.voice_studio import VoiceStudio


def pcm_wav(duration_seconds: float, sample_rate: int = 24000) -> bytes:
    buffer = BytesIO()
    frame_count = int(duration_seconds * sample_rate)
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        frames = b"".join(
            struct.pack("<h", int(5000 * math.sin(2 * math.pi * 220 * i / sample_rate)))
            for i in range(frame_count)
        )
        wav.writeframes(frames)
    return buffer.getvalue()


class FakeMossEngine:
    model_id = MOSS_MODEL_ID

    def synthesize(self, *, text, reference_audio):
        assert text
        assert reference_audio
        return pcm_wav(0.2)


class ApprovedModels:
    def verify_model(self, model_id, *, commercial_use):
        return {
            "decision": "approved",
            "model_id": model_id,
            "checkpoint_sha256": "a" * 64,
            "license_id": "Apache-2.0",
            "commercial_use_allowed": True,
        }


def build_voice_studio(tmp_path):
    store = ConsentPolicyStore(
        tmp_path / "consent.db",
        b"v" * 32,
        consent_verifier=lambda subject, attestation, context: attestation == "owner confirms voice use",
        signer=LocalHmacSigner(b"v" * 32),
    )
    reference_audio = pcm_wav(1.5)
    store.create_self_consent(
        tenant_id="tenant-1",
        authenticated_subject_id="creator-1",
        asset_id="voice-1",
        modality="voice",
        allowed_purposes=["commercials"],
        allowed_operations=["enroll", "generate"],
        commercial_permitted=True,
        consent_attestation="owner confirms voice use",
        asset_sha256=hashlib.sha256(reference_audio).hexdigest(),
        asset_name="reference.wav",
    )
    store.store_encrypted_asset(
        tenant_id="tenant-1",
        authenticated_owner_id="creator-1",
        asset_id="voice-1",
        asset_name="reference.wav",
        plaintext=reference_audio,
        purpose="commercials",
    )
    return store, VoiceStudio(store, FakeMossEngine())


def test_moss_voiceover_renderer_runs_through_voice_studio_and_creator_pipeline(tmp_path):
    store, voice_studio = build_voice_studio(tmp_path)
    renderer = MossVoiceoverRenderer(voice_studio)
    pipeline = CreatorPipeline(
        consent_store=store,
        model_verifier=ApprovedModels(),
        asset_rights_verifier=None,
        renderer=renderer,
        db_path=tmp_path / "jobs.db",
        artifact_root=tmp_path / "artifacts",
    )
    request = CreatorProductionRequest(
        production_type="voiceover",
        title="DreamCo narrated intro",
        brief="A short narrated introduction.",
        model_ids=(MOSS_MODEL_ID,),
        assets=(AssetBinding("voice-1", "voice", "self"),),
        duration_seconds=30,
        commercial_intent=True,
        script_text="Welcome to DreamCo. Create anything you can imagine.",
        synthetic_disclosure_text="AI-generated narration; voice use is explicitly consented.",
        attribution_text="Voice identity used with the owner's explicit consent.",
    )
    job = pipeline.submit(
        tenant_id="tenant-1",
        authenticated_owner_id="creator-1",
        idempotency_key="moss-voiceover-001",
        request=request,
    )
    result = pipeline.execute(
        tenant_id="tenant-1",
        authenticated_owner_id="creator-1",
        job_id=job["job_id"],
    )
    assert result["status"] == "SUCCEEDED"
    artifact_names = {item["name"] for item in result["result"]["artifacts"]}
    assert artifact_names == {"voiceover.wav", "voiceover-metadata.json"}


def test_moss_voiceover_rejects_missing_script_and_non_voice_asset(tmp_path):
    store, voice_studio = build_voice_studio(tmp_path)
    renderer = MossVoiceoverRenderer(voice_studio)
    base = {
        "production_type": "voiceover",
        "model_ids": [MOSS_MODEL_ID],
        "assets": [{"asset_id": "voice-1", "modality": "voice", "source_type": "self"}],
        "commercial_intent": True,
        "synthetic_disclosure_text": "AI-generated narration; voice use is explicitly consented.",
        "attribution_text": "Voice identity used with the owner's explicit consent.",
    }
    with pytest.raises(CreatorRequestError, match="script_text"):
        list(renderer.render(
            {**base, "script_text": ""},
            tenant_id="tenant-1",
            authenticated_owner_id="creator-1",
        ))
    with pytest.raises(CreatorAuthorizationError, match="voice cloning"):
        list(renderer.render(
            {**base, "script_text": "Narration.", "assets": [
                {"asset_id": "cc0-voice", "modality": "voice", "source_type": "open_source_licensed"}
            ]},
            tenant_id="tenant-1",
            authenticated_owner_id="creator-1",
        ))


def test_moss_voiceover_requires_its_model_to_be_in_the_approved_model_set(tmp_path):
    _, voice_studio = build_voice_studio(tmp_path)
    renderer = MossVoiceoverRenderer(voice_studio)
    with pytest.raises(CreatorAuthorizationError, match="approved model set"):
        list(renderer.render(
            {
                "production_type": "voiceover",
                "script_text": "Narration.",
                "model_ids": ["different-model"],
                "assets": [{"asset_id": "voice-1", "modality": "voice", "source_type": "self"}],
                "commercial_intent": False,
            },
            tenant_id="tenant-1",
            authenticated_owner_id="creator-1",
        ))
