"""Local Apple-Silicon Qwen3-TTS voice-cloning engine.

The engine uses the Apache-2.0 Qwen3-TTS Base checkpoint through MLX-Audio.
It never handles consent itself: VoiceStudio must authorize and decrypt the
reference asset before calling this engine.
"""

from __future__ import annotations

import io
import platform
import tempfile
import threading
import wave
from collections.abc import Callable
from pathlib import Path

MODEL_ID = "mlx-community/Qwen3-TTS-12Hz-0.6B-Base-8bit"


class Qwen3MLXEngineError(RuntimeError):
    """Qwen3 MLX model loading or synthesis failed."""


class Qwen3MLXSpeechEngine:
    """MLX-Audio Qwen3-TTS voice cloning adapter for Apple Silicon."""

    # VoiceStudio passes the sample's transcript only to engines that ask for it.
    requires_reference_text = True

    def __init__(
        self,
        model_id: str = MODEL_ID,
        *,
        model_path: str | Path | None = None,
        revision: str | None = None,
        model_loader: Callable[..., object] | None = None,
    ) -> None:
        self.model_id = str(model_path) if model_path else model_id
        self.revision = revision
        self._model_loader = model_loader
        self._model = None
        self._lock = threading.RLock()

    def load(self) -> None:
        with self._lock:
            if self._model is not None:
                return
            loader = self._model_loader
            if loader is None:
                if platform.system() != "Darwin" or platform.machine() != "arm64":
                    raise Qwen3MLXEngineError(
                        "Qwen3 MLX voice cloning requires macOS on Apple Silicon."
                    )
                try:
                    from mlx_audio.tts.utils import load_model
                except ImportError as exc:
                    raise Qwen3MLXEngineError(
                        "Install the optional mlx-audio runtime to enable Qwen3 voice cloning."
                    ) from exc
                loader = load_model
            try:
                if self.revision:
                    self._model = loader(self.model_id, revision=self.revision)
                else:
                    self._model = loader(self.model_id)
            except Exception as exc:
                raise Qwen3MLXEngineError("Qwen3-TTS model failed to load.") from exc

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def synthesize(
        self, *, text: str, reference_audio: bytes, reference_text: str
    ) -> bytes:
        if not text.strip() or len(text) > 12000:
            raise ValueError("text must contain 1 to 12000 characters")
        if not reference_text.strip() or len(reference_text) > 4000:
            raise ValueError(
                "reference_text must contain the accurate transcript of the consented voice sample"
            )
        if not reference_audio:
            raise ValueError("a consent-authorized reference recording is required")
        self.load()

        try:
            import numpy as np
        except ImportError as exc:
            raise Qwen3MLXEngineError(
                "NumPy is required by the MLX audio runtime."
            ) from exc

        reference_path = None
        try:
            with tempfile.NamedTemporaryFile(
                suffix=".wav", delete=False
            ) as reference_file:
                reference_file.write(reference_audio)
                reference_path = reference_file.name
            with self._lock:
                results = list(
                    self._model.generate(
                        text=text,
                        ref_audio=reference_path,
                        ref_text=reference_text,
                    )
                )
            if not results:
                raise Qwen3MLXEngineError("Qwen3-TTS returned no audio segments.")
            sample_rates = {int(result.sample_rate) for result in results}
            if len(sample_rates) != 1:
                raise Qwen3MLXEngineError(
                    "Qwen3-TTS returned inconsistent audio sample rates."
                )
            sample_rate = sample_rates.pop()
            if not 16000 <= sample_rate <= 96000:
                raise Qwen3MLXEngineError(
                    "Qwen3-TTS returned an unsupported sample rate."
                )
            segments = [
                np.asarray(result.audio, dtype=np.float32).reshape(-1)
                for result in results
            ]
            audio = np.concatenate(segments)
            if audio.size == 0 or not np.isfinite(audio).all():
                raise Qwen3MLXEngineError(
                    "Qwen3-TTS returned empty or non-finite audio."
                )
            pcm = (np.clip(audio, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()
            output = io.BytesIO()
            with wave.open(output, "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(sample_rate)
                wav.writeframes(pcm)
            return output.getvalue()
        except Qwen3MLXEngineError:
            raise
        except Exception as exc:
            raise Qwen3MLXEngineError("Qwen3-TTS voice synthesis failed.") from exc
        finally:
            if reference_path is not None:
                Path(reference_path).unlink(missing_ok=True)
