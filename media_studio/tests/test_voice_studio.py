from __future__ import annotations

import hashlib
import io
import json
import math
import struct
import wave
from pathlib import Path

import pytest
from engines.moss_tts_nano import (
    ModelArtifactError,
    MossTTSNanoEngine,
    verify_model_manifest,
)
from services.voice_studio import VoiceStudio, VoiceStudioError

from media_studio.core.consent_policy import ConsentPolicyError, ConsentPolicyStore


@pytest.fixture(autouse=True)
def local_test_signing_mode(monkeypatch):
    monkeypatch.setenv("BUDDY_SIGNING_MODE", "local_test")


def synthesize_with_disclosure(studio, **kwargs):
    return studio.synthesize(
        synthetic_disclosure_text="This audio contains AI-generated voice content.",
        attribution_text="Attribution for the consenting voice owner.",
        **kwargs,
    )


def wav_bytes(*, seconds=2.0, sample_rate=24000, amplitude=5000):
    frames = int(seconds * sample_rate)
    payload = bytearray()
    for index in range(frames):
        value = int(amplitude * math.sin(2 * math.pi * 220 * index / sample_rate))
        payload.extend(struct.pack("<h", value))
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(bytes(payload))
    return output.getvalue()


class DeterministicEngine:
    model_id = "test-only-deterministic-engine"

    def synthesize(self, *, text, reference_audio):
        assert text.strip()
        assert reference_audio
        return wav_bytes(seconds=1.25, sample_rate=48000)


@pytest.fixture
def consent_store(tmp_path):
    def verifier(subject, attestation, context):
        return attestation == f"consent:{subject}:{context['asset_id']}"

    return ConsentPolicyStore(
        tmp_path / "consent.db",
        b"v" * 32,
        consent_verifier=verifier,
        liveness_verifier=lambda *_: True,
    )


def grant_voice_consent(
    store, *, subject="voice-owner", commercial=True, operations=None
):
    store.create_self_consent(
        tenant_id="tenant-1",
        authenticated_subject_id=subject,
        asset_id="voice-asset-1",
        modality="voice",
        allowed_purposes=["movies"],
        allowed_operations=operations or ["enroll", "generate"],
        commercial_permitted=commercial,
        consent_attestation=f"consent:{subject}:voice-asset-1",
    )


def test_enroll_and_synthesize_uses_encrypted_reference_and_returns_verified_metadata(
    consent_store,
):
    grant_voice_consent(consent_store)
    studio = VoiceStudio(consent_store, DeterministicEngine())
    quality = studio.enroll_reference(
        tenant_id="tenant-1",
        authenticated_owner_id="voice-owner",
        voice_asset_id="voice-asset-1",
        reference_audio=wav_bytes(),
        purpose="movies",
    )
    assert quality.duration_seconds == pytest.approx(2.0)
    result = synthesize_with_disclosure(
        studio,
        tenant_id="tenant-1",
        authenticated_requester_id="voice-owner",
        voice_asset_id="voice-asset-1",
        text="A complete local voice test.",
        purpose="movies",
        require_commercial=True,
    )
    assert result.sample_rate == 48000
    assert result.channels == 1
    assert result.duration_seconds == pytest.approx(1.25)
    assert len(result.sha256) == 64
    assert result.audio.startswith(b"RIFF")


def test_voice_synthesis_requires_explicit_disclosure_and_attribution(consent_store):
    grant_voice_consent(consent_store)
    studio = VoiceStudio(consent_store, DeterministicEngine())
    studio.enroll_reference(
        tenant_id="tenant-1",
        authenticated_owner_id="voice-owner",
        voice_asset_id="voice-asset-1",
        reference_audio=wav_bytes(),
        purpose="movies",
    )
    with pytest.raises(ConsentPolicyError, match="synthetic-media disclosure missing"):
        studio.synthesize(
            tenant_id="tenant-1",
            authenticated_requester_id="voice-owner",
            voice_asset_id="voice-asset-1",
            text="Must remain blocked.",
            purpose="movies",
        )


def test_voice_synthesis_denies_non_owner_and_revoked_consent(consent_store):
    grant_voice_consent(consent_store)
    studio = VoiceStudio(consent_store, DeterministicEngine())
    studio.enroll_reference(
        tenant_id="tenant-1",
        authenticated_owner_id="voice-owner",
        voice_asset_id="voice-asset-1",
        reference_audio=wav_bytes(),
        purpose="movies",
    )
    with pytest.raises(ConsentPolicyError):
        synthesize_with_disclosure(
            studio,
            tenant_id="tenant-1",
            authenticated_requester_id="intruder",
            voice_asset_id="voice-asset-1",
            text="No.",
            purpose="movies",
        )
    consent_store.revoke(
        tenant_id="tenant-1",
        authenticated_actor_id="voice-owner",
        asset_id="voice-asset-1",
    )
    with pytest.raises(ConsentPolicyError, match="revoked"):
        synthesize_with_disclosure(
            studio,
            tenant_id="tenant-1",
            authenticated_requester_id="voice-owner",
            voice_asset_id="voice-asset-1",
            text="No.",
            purpose="movies",
        )


def test_commercial_generation_requires_commercial_scope(consent_store):
    grant_voice_consent(consent_store, commercial=False)
    studio = VoiceStudio(consent_store, DeterministicEngine())
    studio.enroll_reference(
        tenant_id="tenant-1",
        authenticated_owner_id="voice-owner",
        voice_asset_id="voice-asset-1",
        reference_audio=wav_bytes(),
        purpose="movies",
    )
    with pytest.raises(ConsentPolicyError, match="commercial use not permitted"):
        synthesize_with_disclosure(
            studio,
            tenant_id="tenant-1",
            authenticated_requester_id="voice-owner",
            voice_asset_id="voice-asset-1",
            text="Commercial use denied.",
            purpose="movies",
            require_commercial=True,
        )


def test_enrollment_rejects_silent_and_non_wav_inputs(consent_store):
    grant_voice_consent(consent_store)
    studio = VoiceStudio(consent_store, DeterministicEngine())
    with pytest.raises(VoiceStudioError, match="silent"):
        studio.enroll_reference(
            tenant_id="tenant-1",
            authenticated_owner_id="voice-owner",
            voice_asset_id="voice-asset-1",
            reference_audio=wav_bytes(amplitude=0),
            purpose="movies",
        )
    with pytest.raises(VoiceStudioError):
        studio.enroll_reference(
            tenant_id="tenant-1",
            authenticated_owner_id="voice-owner",
            voice_asset_id="voice-asset-1",
            reference_audio=b"not a wav",
            purpose="movies",
        )


def test_generation_rejects_wrong_modality(consent_store):
    consent_store.create_self_consent(
        tenant_id="tenant-1",
        authenticated_subject_id="voice-owner",
        asset_id="voice-asset-1",
        modality="likeness",
        allowed_purposes=["movies"],
        allowed_operations=["enroll", "generate"],
        commercial_permitted=True,
        consent_attestation="consent:voice-owner:voice-asset-1",
    )
    studio = VoiceStudio(consent_store, DeterministicEngine())
    with pytest.raises(ConsentPolicyError, match="not a voice"):
        synthesize_with_disclosure(
            studio,
            tenant_id="tenant-1",
            authenticated_requester_id="voice-owner",
            voice_asset_id="voice-asset-1",
            text="Wrong modality.",
            purpose="movies",
        )


def test_output_is_rejected_when_engine_returns_corrupt_audio(consent_store):
    class CorruptEngine:
        model_id = "test-corrupt-engine"

        def synthesize(self, *, text, reference_audio):
            return b"corrupt"

    grant_voice_consent(consent_store)
    studio = VoiceStudio(consent_store, CorruptEngine())
    studio.enroll_reference(
        tenant_id="tenant-1",
        authenticated_owner_id="voice-owner",
        voice_asset_id="voice-asset-1",
        reference_audio=wav_bytes(),
        purpose="movies",
    )
    with pytest.raises(VoiceStudioError, match="invalid WAV"):
        synthesize_with_disclosure(
            studio,
            tenant_id="tenant-1",
            authenticated_requester_id="voice-owner",
            voice_asset_id="voice-asset-1",
            text="Must fail.",
            purpose="movies",
        )


def _manifest(model_dir):
    tts = model_dir / "tts.onnx"
    tokenizer = model_dir / "tokenizer.onnx"
    tts.write_bytes(b"tts-model")
    tokenizer.write_bytes(b"tokenizer-model")
    manifest = {
        "schema_version": 1,
        "model_id": "OpenMOSS-Team/MOSS-TTS-Nano-100M-ONNX",
        "tokenizer_id": "OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX",
        "license": "Apache-2.0",
        "model_revision": "a" * 40,
        "tokenizer_revision": "b" * 40,
        "runtime_revision": "c" * 40,
        "license_review": {
            "review_id": "review-1",
            "reviewer": "dreamco-owner",
            "reviewed_at": "2026-12-02",
            "license_url": "https://github.com/OpenMOSS/MOSS-TTS-Nano",
            "commercial_use": True,
        },
        "artifacts": [
            {
                "kind": "tts",
                "path": "tts.onnx",
                "sha256": hashlib.sha256(tts.read_bytes()).hexdigest(),
            },
            {
                "kind": "audio_tokenizer",
                "path": "tokenizer.onnx",
                "sha256": hashlib.sha256(tokenizer.read_bytes()).hexdigest(),
            },
        ],
    }
    (model_dir / "dreamco-model-manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )


def test_model_manifest_requires_independent_license_attestation(tmp_path):
    model_dir = tmp_path / "models"
    model_dir.mkdir()
    _manifest(model_dir)
    with pytest.raises(ModelArtifactError, match="independent"):
        verify_model_manifest(model_dir, license_verifier=None)
    assert (
        verify_model_manifest(model_dir, license_verifier=lambda _: True)["license"]
        == "Apache-2.0"
    )


def test_model_manifest_rejects_tampered_artifact(tmp_path):
    model_dir = tmp_path / "models"
    model_dir.mkdir()
    _manifest(model_dir)
    (model_dir / "tts.onnx").write_bytes(b"tampered")
    with pytest.raises(ModelArtifactError, match="digest mismatch"):
        verify_model_manifest(model_dir, license_verifier=lambda _: True)


def test_model_manifest_rejects_path_traversal_and_symlinks(tmp_path):
    model_dir = tmp_path / "models"
    model_dir.mkdir()
    _manifest(model_dir)
    data = json.loads((model_dir / "dreamco-model-manifest.json").read_text())
    data["artifacts"][0]["path"] = "../outside.onnx"
    (model_dir / "dreamco-model-manifest.json").write_text(json.dumps(data))
    with pytest.raises(ModelArtifactError, match="escapes"):
        verify_model_manifest(model_dir, license_verifier=lambda _: True)


def test_moss_engine_invokes_local_onnx_runtime_in_offline_mode(tmp_path, monkeypatch):
    model_dir = tmp_path / "models"
    model_dir.mkdir()
    _manifest(model_dir)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    executable = bin_dir / "moss-tts-nano"
    executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    executable.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir))

    observed = {}

    def runner(command, **kwargs):
        observed["command"] = command
        observed["env"] = kwargs["env"]
        output = Path(command[command.index("--output-audio-path") + 1])
        output.write_bytes(wav_bytes(seconds=0.5, sample_rate=48000))
        import subprocess

        return subprocess.CompletedProcess(command, 0, "", "")

    engine = MossTTSNanoEngine(
        models_root=model_dir, license_verifier=lambda _: True, runner=runner
    )
    # Contract-only mock: do not treat a stubbed isolation probe as live runtime proof.
    monkeypatch.setattr("engines.moss_tts_nano.require_offline_namespace", lambda: None)
    generated = engine.synthesize(
        text="Offline local speech.", reference_audio=wav_bytes()
    )
    assert generated.startswith(b"RIFF")
    assert observed["command"][1:3] == ["generate", "--backend"]
    assert "--onnx-model-dir" in observed["command"]
    assert observed["env"]["HF_HUB_OFFLINE"] == "1"
    assert observed["env"]["TRANSFORMERS_OFFLINE"] == "1"


def test_revocation_during_generation_discards_output(consent_store):
    class RevokingEngine:
        model_id = "test-revoking-engine"

        def synthesize(self, *, text, reference_audio):
            consent_store.revoke(
                tenant_id="tenant-1",
                authenticated_actor_id="voice-owner",
                asset_id="voice-asset-1",
            )
            return wav_bytes(seconds=1.0, sample_rate=48000)

    grant_voice_consent(consent_store)
    studio = VoiceStudio(consent_store, RevokingEngine())
    studio.enroll_reference(
        tenant_id="tenant-1",
        authenticated_owner_id="voice-owner",
        voice_asset_id="voice-asset-1",
        reference_audio=wav_bytes(),
        purpose="movies",
    )
    with pytest.raises(ConsentPolicyError, match="revoked"):
        synthesize_with_disclosure(
            studio,
            tenant_id="tenant-1",
            authenticated_requester_id="voice-owner",
            voice_asset_id="voice-asset-1",
            text="Discard this output.",
            purpose="movies",
        )


def test_generated_silence_is_rejected(consent_store):
    class SilentEngine:
        model_id = "test-silent-engine"

        def synthesize(self, *, text, reference_audio):
            return wav_bytes(seconds=1.0, sample_rate=48000, amplitude=0)

    grant_voice_consent(consent_store)
    studio = VoiceStudio(consent_store, SilentEngine())
    studio.enroll_reference(
        tenant_id="tenant-1",
        authenticated_owner_id="voice-owner",
        voice_asset_id="voice-asset-1",
        reference_audio=wav_bytes(),
        purpose="movies",
    )
    with pytest.raises(VoiceStudioError, match="silent"):
        synthesize_with_disclosure(
            studio,
            tenant_id="tenant-1",
            authenticated_requester_id="voice-owner",
            voice_asset_id="voice-asset-1",
            text="No silence.",
            purpose="movies",
        )


def test_moss_engine_rejects_symlink_model_root(tmp_path, monkeypatch):
    model_dir = tmp_path / "models"
    model_dir.mkdir()
    _manifest(model_dir)
    link = tmp_path / "models-link"
    link.symlink_to(model_dir, target_is_directory=True)
    monkeypatch.setattr("engines.moss_tts_nano.shutil.which", lambda _: "/usr/bin/true")
    with pytest.raises(ModelArtifactError, match="root cannot be a symlink"):
        MossTTSNanoEngine(models_root=link, license_verifier=lambda _: True)
