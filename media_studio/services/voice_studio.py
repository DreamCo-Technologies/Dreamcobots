"""Consent-gated voice reference enrollment and local speech synthesis."""

from __future__ import annotations

import hashlib
import io
import math
import struct
import wave
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from media_studio.core.consent_policy import ConsentPolicyError, ConsentPolicyStore


class VoiceStudioError(RuntimeError):
    """Voice workflow validation or runtime error."""


@dataclass(frozen=True)
class AudioQualityReport:
    sample_rate: int
    channels: int
    duration_seconds: float
    rms: float
    peak: float
    clipped_sample_ratio: float


@dataclass(frozen=True)
class GeneratedSpeech:
    audio: bytes
    sample_rate: int
    channels: int
    duration_seconds: float
    sha256: str
    model_id: str
    synthetic_disclosure_text: str = ""
    attribution_text: str = ""


class SpeechEngine(Protocol):
    model_id: str
    synthesize: Callable[..., bytes]


def inspect_pcm_wav(
    payload: bytes,
    *,
    minimum_seconds: float = 1.0,
    maximum_seconds: float = 30.0,
) -> AudioQualityReport:
    """Validate bounded, uncompressed 16-bit PCM WAV and measure basic quality."""
    if not isinstance(payload, bytes) or not payload or len(payload) > 12_000_000:
        raise VoiceStudioError("audio must be bounded non-empty WAV bytes")
    try:
        with wave.open(io.BytesIO(payload), "rb") as wav:
            channels = wav.getnchannels()
            sample_width = wav.getsampwidth()
            sample_rate = wav.getframerate()
            frames = wav.getnframes()
            if wav.getcomptype() != "NONE" or sample_width != 2:
                raise VoiceStudioError("audio must be uncompressed 16-bit PCM WAV")
            if channels not in (1, 2):
                raise VoiceStudioError("audio must be mono or stereo")
            if not 16000 <= sample_rate <= 96000:
                raise VoiceStudioError(
                    "audio sample rate must be between 16 kHz and 96 kHz"
                )
            duration = frames / sample_rate
            if not minimum_seconds <= duration <= maximum_seconds:
                raise VoiceStudioError("audio duration is outside the allowed range")
            raw = wav.readframes(frames)
    except (wave.Error, EOFError, OSError) as exc:
        raise VoiceStudioError("audio is not a valid PCM WAV file") from exc

    sample_count = len(raw) // 2
    if sample_count == 0 or len(raw) != frames * channels * 2:
        raise VoiceStudioError("audio frame data is incomplete")
    sum_squares = 0.0
    peak_integer = 0
    clipped = 0
    for (sample,) in struct.iter_unpack("<h", raw):
        absolute = abs(sample)
        peak_integer = max(peak_integer, absolute)
        clipped += int(absolute >= 32760)
        sum_squares += float(sample * sample)
    rms = math.sqrt(sum_squares / sample_count) / 32768.0
    peak = peak_integer / 32768.0
    clipped_ratio = clipped / sample_count
    if rms < 0.002:
        raise VoiceStudioError("audio is silent or too quiet for voice enrollment")
    if clipped_ratio > 0.01:
        raise VoiceStudioError("audio clipping exceeds the enrollment quality limit")
    return AudioQualityReport(
        sample_rate=sample_rate,
        channels=channels,
        duration_seconds=duration,
        rms=rms,
        peak=peak,
        clipped_sample_ratio=clipped_ratio,
    )


def inspect_generated_wav(payload: bytes) -> tuple[int, int, float]:
    """Validate generated speech output without reference-recording duration limits."""
    if not isinstance(payload, bytes) or not payload or len(payload) > 64_000_000:
        raise VoiceStudioError("speech engine returned empty or oversized audio")
    try:
        with wave.open(io.BytesIO(payload), "rb") as wav:
            if wav.getcomptype() != "NONE" or wav.getsampwidth() != 2:
                raise VoiceStudioError(
                    "generated speech must be uncompressed 16-bit PCM WAV"
                )
            channels, sample_rate, frames = (
                wav.getnchannels(),
                wav.getframerate(),
                wav.getnframes(),
            )
            if channels not in (1, 2) or not 16000 <= sample_rate <= 96000:
                raise VoiceStudioError(
                    "generated speech has unsupported audio parameters"
                )
            duration = frames / sample_rate
            if not 0.05 <= duration <= 3600:
                raise VoiceStudioError("generated speech duration is invalid")
            raw = wav.readframes(frames)
            if len(raw) != frames * channels * 2:
                raise VoiceStudioError("generated speech frame data is truncated")
            sample_count = len(raw) // 2
            sum_squares = 0.0
            clipped = 0
            for (sample,) in struct.iter_unpack("<h", raw):
                magnitude = abs(sample)
                sum_squares += float(sample * sample)
                clipped += int(magnitude >= 32760)
            if math.sqrt(sum_squares / sample_count) / 32768.0 < 0.001:
                raise VoiceStudioError("generated speech is silent or too quiet")
            if clipped / sample_count > 0.02:
                raise VoiceStudioError(
                    "generated speech clipping exceeds the output quality limit"
                )
            return sample_rate, channels, duration
    except (wave.Error, EOFError, OSError) as exc:
        raise VoiceStudioError("speech engine returned an invalid WAV file") from exc


class VoiceStudio:
    """Coordinates identity consent, encrypted reference audio, and local synthesis."""

    def __init__(self, consent_store: ConsentPolicyStore, engine: SpeechEngine) -> None:
        self.consent_store = consent_store
        self.engine = engine

    def enroll_reference(
        self,
        *,
        tenant_id: str,
        authenticated_owner_id: str,
        voice_asset_id: str,
        reference_audio: bytes,
        purpose: str,
        asset_name: str = "reference.wav",
    ) -> AudioQualityReport:
        consent = self.consent_store.authorize(
            tenant_id=tenant_id,
            authenticated_requester_id=authenticated_owner_id,
            asset_id=voice_asset_id,
            purpose=purpose,
            operation="enroll",
        )
        if (
            consent["modality"] != "voice"
            or consent["owner_id"] != authenticated_owner_id
        ):
            raise ConsentPolicyError(
                "voice enrollment requires the authorized identity owner"
            )
        report = inspect_pcm_wav(reference_audio)
        self.consent_store.store_encrypted_asset(
            tenant_id=tenant_id,
            authenticated_owner_id=authenticated_owner_id,
            asset_id=voice_asset_id,
            asset_name=asset_name,
            plaintext=reference_audio,
            purpose=purpose,
        )
        return report

    def synthesize(
        self,
        *,
        tenant_id: str,
        authenticated_requester_id: str,
        voice_asset_id: str,
        text: str,
        purpose: str,
        require_commercial: bool = False,
        asset_name: str = "reference.wav",
        synthetic_disclosure_text: str = "",
        attribution_text: str = "",
        reference_text: str = "",
        channel: str | None = None,
        territory: str | None = None,
    ) -> GeneratedSpeech:
        if not isinstance(text, str) or not text.strip() or len(text) > 12000:
            raise ValueError("text must contain 1 to 12000 characters")
        if (
            not isinstance(synthetic_disclosure_text, str)
            or len(synthetic_disclosure_text) > 2000
        ):
            raise ValueError(
                "synthetic_disclosure_text must be a string of at most 2000 characters"
            )
        if not isinstance(attribution_text, str) or len(attribution_text) > 2000:
            raise ValueError(
                "attribution_text must be a string of at most 2000 characters"
            )
        if not isinstance(reference_text, str) or len(reference_text) > 4000:
            raise ValueError(
                "reference_text must be a string of at most 4000 characters"
            )
        needs_reference_text = getattr(self.engine, "requires_reference_text", False)
        if needs_reference_text and not reference_text.strip():
            raise ValueError(
                "this speech engine needs the exact transcript of the voice sample"
            )
        consent = self.consent_store.authorize(
            tenant_id=tenant_id,
            authenticated_requester_id=authenticated_requester_id,
            asset_id=voice_asset_id,
            purpose=purpose,
            operation="generate",
            require_commercial=require_commercial,
            channel=channel,
            territory=territory,
            synthetic_disclosure_provided=bool(synthetic_disclosure_text.strip()),
            attribution_included=bool(attribution_text.strip()),
        )
        if consent["modality"] != "voice":
            raise ConsentPolicyError("selected identity asset is not a voice asset")
        reference = self.consent_store.load_encrypted_asset(
            tenant_id=tenant_id,
            authenticated_requester_id=authenticated_requester_id,
            asset_id=voice_asset_id,
            asset_name=asset_name,
            purpose=purpose,
            operation="generate",
            synthetic_disclosure_provided=bool(synthetic_disclosure_text.strip()),
            attribution_included=bool(attribution_text.strip()),
        )
        inspect_pcm_wav(reference)
        engine_options = (
            {"reference_text": reference_text} if needs_reference_text else {}
        )
        output = self.engine.synthesize(
            text=text, reference_audio=reference, **engine_options
        )
        # Re-check after inference so a revocation during generation prevents the
        # generated media from being returned or persisted by the caller.
        self.consent_store.authorize(
            tenant_id=tenant_id,
            authenticated_requester_id=authenticated_requester_id,
            asset_id=voice_asset_id,
            purpose=purpose,
            operation="generate",
            require_commercial=require_commercial,
            channel=channel,
            territory=territory,
            synthetic_disclosure_provided=bool(synthetic_disclosure_text.strip()),
            attribution_included=bool(attribution_text.strip()),
        )
        sample_rate, channels, duration = inspect_generated_wav(output)
        return GeneratedSpeech(
            audio=output,
            sample_rate=sample_rate,
            channels=channels,
            duration_seconds=duration,
            sha256=hashlib.sha256(output).hexdigest(),
            model_id=self.engine.model_id,
            synthetic_disclosure_text=synthetic_disclosure_text.strip(),
            attribution_text=attribution_text.strip(),
        )
