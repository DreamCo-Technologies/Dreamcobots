from __future__ import annotations

import io
import wave
from types import SimpleNamespace

import numpy as np
import pytest

from media_studio.services.qwen3_mlx_speech_engine import Qwen3MLXSpeechEngine


class FakeQwenModel:
    def __init__(self):
        self.calls = []

    def generate(self, *, text, ref_audio, ref_text):
        assert text == "Hello from Buddy."
        assert ref_text == "This is my reference recording."
        with open(ref_audio, "rb") as source:
            assert source.read() == b"consented-reference-audio"
        self.calls.append((text, ref_text))
        return [
            SimpleNamespace(
                audio=np.asarray([0.0, 0.2, -0.2, 0.1], dtype=np.float32),
                sample_rate=24000,
            )
        ]


def test_qwen3_mlx_engine_generates_pcm_wav_from_consent_reference():
    model = FakeQwenModel()
    engine = Qwen3MLXSpeechEngine(model_loader=lambda model_id: model)
    output = engine.synthesize(
        text="Hello from Buddy.",
        reference_audio=b"consented-reference-audio",
        reference_text="This is my reference recording.",
    )
    assert engine.is_loaded
    assert model.calls == [("Hello from Buddy.", "This is my reference recording.")]
    with wave.open(io.BytesIO(output), "rb") as wav:
        assert wav.getnchannels() == 1
        assert wav.getsampwidth() == 2
        assert wav.getframerate() == 24000
        assert wav.getnframes() == 4


def test_qwen3_mlx_engine_requires_reference_transcript():
    engine = Qwen3MLXSpeechEngine(model_loader=lambda model_id: FakeQwenModel())
    with pytest.raises(ValueError, match="reference_text"):
        engine.synthesize(
            text="Hello from Buddy.",
            reference_audio=b"consented-reference-audio",
            reference_text="",
        )
