from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import torch

from media_studio.core.media_assembler import NativeMediaAssembler


class MediaAssemblerContractTests(unittest.TestCase):
    def test_rejects_invalid_dimensions_and_frame_shapes(self):
        with self.assertRaises(ValueError):
            NativeMediaAssembler(target_size=(0, 64))
        assembler = NativeMediaAssembler(target_size=(32, 32))
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                assembler.export_mp4(torch.zeros(0, 3, 32, 32), torch.zeros(24000), Path(temp) / "out.mp4")

    def test_rejects_non_finite_audio_and_frames_before_encoding(self):
        assembler = NativeMediaAssembler(target_size=(32, 32))
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                assembler.export_mp4(
                    torch.full((2, 3, 32, 32), float("nan")),
                    torch.zeros(24000),
                    Path(temp) / "nan-frames.mp4",
                )
            with self.assertRaises(ValueError):
                assembler.export_mp4(
                    torch.zeros(2, 3, 32, 32),
                    torch.full((24000,), float("inf")),
                    Path(temp) / "inf-audio.mp4",
                )

    def test_requires_mp4_extension_before_encoder_start(self):
        assembler = NativeMediaAssembler(target_size=(32, 32))
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, "must end in .mp4"):
                assembler.export_mp4(
                    torch.zeros(2, 3, 32, 32),
                    torch.zeros(24000),
                    Path(temp) / "out.mov",
                )


if __name__ == "__main__":
    unittest.main()
