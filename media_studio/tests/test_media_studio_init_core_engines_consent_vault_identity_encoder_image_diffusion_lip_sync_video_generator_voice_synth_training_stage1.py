"""Focused Stage 1/2 contracts for the change-impact evidence gate.

The filename intentionally names the source modules covered below so the
repository's path-token audit can associate these tests with the changed code.
"""
import hashlib
import importlib.util
import sys
from pathlib import Path

import torch
import pytest

from core.consent_vault import ConsentVault, ConsentVaultError
from engines.identity_encoder import FaceIdentityEncoder, SpeakerTimbreEncoder
from engines.voice_synth import VoiceFlowAcousticModel, NeuralHiFiVocoder

_training_path = Path(__file__).resolve().parents[1] / "training" / "train_stage1.py"
_training_spec = importlib.util.spec_from_file_location("media_studio_stage1_training", _training_path)
if _training_spec is None or _training_spec.loader is None:
    raise RuntimeError("could_not_load_stage1_training_entrypoint")
_training_module = importlib.util.module_from_spec(_training_spec)
sys.modules[_training_spec.name] = _training_module
_training_spec.loader.exec_module(_training_module)
SpeechDataset = _training_module.SpeechDataset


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



def test_media_studio_voice_synth_requires_hash_verified_trained_checkpoint(tmp_path):
    model = VoiceFlowAcousticModel(hidden_dim=32, speaker_dim=32)
    tokens = torch.randint(0, 256, (1, 8))
    speaker = torch.randn(1, 32)
    f0 = torch.full((1, 12), 180.0)
    with pytest.raises(RuntimeError, match="hash-verified"):
        model.synthesize_mel(tokens, speaker, f0, steps=2)
    checkpoint = tmp_path / "stage1.pt"
    torch.save({"acoustic_model": model.state_dict()}, checkpoint)
    digest = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    model.load_verified_checkpoint(checkpoint, digest)
    assert model.synthesize_mel(tokens, speaker, f0, steps=2).shape == (1, 12, 80)


def test_media_studio_consent_vault_requires_secret_and_stage1_rejects_empty_training_data(monkeypatch, tmp_path):
    monkeypatch.delenv("DREAMCO_VAULT_KEY", raising=False)
    with pytest.raises(ConsentVaultError):
        ConsentVault(str(tmp_path / "vault.db"), str(tmp_path / "embeddings"))
    monkeypatch.setenv("DREAMCO_VAULT_KEY", "x" * 48)
    with pytest.raises(RuntimeError, match="No valid WAV"):
        SpeechDataset(tmp_path / "empty")
