"""Optional local detector adapter. Model loading and downloads are caller-owned."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Detection:
    label: str
    confidence: float
    box: tuple[float, float, float, float]


class OnnxDetector:
    """Run an already-loaded ONNX session using explicit preprocessing/decoding."""

    def __init__(
        self,
        *,
        session: Any,
        model_sha256: str,
        preprocess: Callable[[bytes], Any],
        decode: Callable[[Any], Iterable[Detection]],
        confidence_threshold: float = 0.35,
    ) -> None:
        if (
            session is None
            or len(model_sha256) != 64
            or any(c not in "0123456789abcdef" for c in model_sha256.lower())
        ):
            raise ValueError("loaded session and SHA-256 model revision are required")
        if not 0 <= confidence_threshold <= 1:
            raise ValueError("invalid confidence threshold")
        self.session, self.model_sha256, self.preprocess, self.decode = (
            session,
            model_sha256.lower(),
            preprocess,
            decode,
        )
        self.confidence_threshold = confidence_threshold
        self.revision = f"onnx:{self.model_sha256}:threshold={confidence_threshold:.6f}"

    def detect(self, image_bytes: bytes) -> list[Detection]:
        if not image_bytes:
            raise ValueError("image bytes are required")
        inputs = self.session.get_inputs()
        if len(inputs) != 1:
            raise ValueError("preprocess adapter must target a single-input ONNX model")
        outputs = self.session.run(None, {inputs[0].name: self.preprocess(image_bytes)})
        clean = []
        for item in self.decode(outputs):
            if not isinstance(item, Detection) or not item.label:
                continue
            if len(item.box) != 4 or not all(math.isfinite(float(v)) for v in item.box):
                continue
            if not math.isfinite(item.confidence) or not 0 <= item.confidence <= 1:
                continue
            if item.confidence >= self.confidence_threshold:
                clean.append(item)
        return clean
