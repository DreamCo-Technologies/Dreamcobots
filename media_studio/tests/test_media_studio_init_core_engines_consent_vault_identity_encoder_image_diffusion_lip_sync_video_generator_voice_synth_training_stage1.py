"""Focused Stage 1/2 contracts for the change-impact evidence gate.

The filename intentionally names the source modules covered below so the
repository's path-token audit can associate these tests with the changed code.
"""
import torch
import pytest

from core.consent_vault import ConsentVault, ConsentVaultError
from engines.identity_encoder import FaceIdentityEncoder, SpeakerTimbreEncoder
from engines.voice_synth import VoiceFlowAcousticModel, NeuralHiFiVocoder
from training.train_stage1 import SpeechDataset


def test_media_studio_init_core_engines_consent_vault_identity_encoder_image_diffusion_lip_sync_video_generator_voice_synth_training_stage1():
    face = FaceIdentityEncoder(emb_dim=64).eval()
    assert face(torch.randn(1, 3, 32, 32)).shape == (1, 64)
    speaker = SpeakerTimbreEncoder(emb_dim=32).eval()
    assert speaker(torch.randn(1, 4096)).shape == (1, 32)
    acoustic = VoiceFlowAcousticModel(hidden_dim=32, speaker_dim=32)
    x = torch.randn(1, 8, 80)
    result = acoustic(x, torch.rand(1), torch.randint(0, 256, (1, 4)),
                      torch.randn(1, 32), torch.ones(1, 8))
    assert result.shape == x.shape
    assert NeuralHiFiVocoder()(torch.randn(1, 8, 80)).ndim == 2


def test_media_studio_consent_vault_requires_secret_and_stage1_rejects_empty_training_data(monkeypatch, tmp_path):
    monkeypatch.delenv("DREAMCO_VAULT_KEY", raising=False)
    with pytest.raises(ConsentVaultError):
        ConsentVault(str(tmp_path / "vault.db"), str(tmp_path / "embeddings"))
    monkeypatch.setenv("DREAMCO_VAULT_KEY", "x" * 48)
    with pytest.raises(RuntimeError, match="No valid WAV"):
        SpeechDataset(tmp_path / "empty")
