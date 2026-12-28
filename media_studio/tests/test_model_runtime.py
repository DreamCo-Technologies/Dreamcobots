from __future__ import annotations

import unittest

from torch import nn

from media_studio.core.model_runtime import MediaStudioModelRuntime


class ModelRuntimeContractTests(unittest.TestCase):
    def test_missing_checkpoints_keep_all_model_capabilities_disabled(self):
        keys = (
            "speaker_encoder", "acoustic_model", "image_vae", "image_dit",
            "video_dit", "lip_sync", "music_composer",
        )
        modules = {key: nn.Linear(2, 2) for key in keys}
        runtime = MediaStudioModelRuntime(device="cpu", modules=modules)
        report = runtime.loaded_checkpoints
        self.assertFalse(report["stage1_loaded"])
        self.assertFalse(report["stage2_3_loaded"])
        self.assertFalse(report["capabilities"]["voice_mel_generation"])
        self.assertFalse(report["capabilities"]["image_generation"])
        self.assertFalse(report["capabilities"]["production_ready"])
        self.assertTrue(all(not item["loaded"] for item in report["components"].values()))
        self.assertEqual(str(runtime.device), "cpu")


if __name__ == "__main__":
    unittest.main()
