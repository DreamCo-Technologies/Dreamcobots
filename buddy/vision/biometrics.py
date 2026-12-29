"""Non-identifying face-landmark motion cue; not identity recognition or speech ASR."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class LipMotion:
    mouth_aperture_ratio: float
    activity_detected: bool
    confidence: float = 0.25
    semantic_limit: str = "lip_motion_is_not_speech_transcription"


class MediaPipeLipMotionAdapter:
    UPPER_LIP, LOWER_LIP, LEFT_CORNER, RIGHT_CORNER = 13, 14, 61, 291

    def __init__(self, face_mesh: Any, *, activity_threshold: float = 0.12) -> None:
        if face_mesh is None:
            raise ValueError("initialized Face Mesh processor required")
        if not 0 < activity_threshold < 1:
            raise ValueError("invalid activity threshold")
        self.face_mesh, self.activity_threshold = face_mesh, activity_threshold

    def estimate(self, rgb_frame: Any) -> LipMotion | None:
        faces = getattr(self.face_mesh.process(rgb_frame), "multi_face_landmarks", None)
        if not faces:
            return None
        points = faces[0].landmark
        try:
            u, l, left, right = (
                points[i]
                for i in (
                    self.UPPER_LIP,
                    self.LOWER_LIP,
                    self.LEFT_CORNER,
                    self.RIGHT_CORNER,
                )
            )
            aperture, width = (
                math.hypot(u.x - l.x, u.y - l.y),
                math.hypot(left.x - right.x, left.y - right.y),
            )
        except (AttributeError, IndexError, TypeError):
            return None
        if not math.isfinite(aperture) or not math.isfinite(width) or width <= 1e-6:
            return None
        ratio = aperture / width
        if not math.isfinite(ratio):
            return None
        return LipMotion(ratio, ratio >= self.activity_threshold)
