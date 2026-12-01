import hashlib
import json
import pytest
import torch
import torchaudio
from torch import nn
from core.checkpoint_loader import CheckpointVerificationError,load_verified_checkpoint
from core.media_assembler import MediaExportError,NativeMediaAssembler
from training.prepare_datasets import DreamCoDatasetPreparer

def approve(path):
    path.with_suffix(path.suffix+".rights.json").write_text(json.dumps({"training_use_approved":True,"license":"owner-approved-test-fixture","consent_record":"test-consent-001"}),encoding="utf-8")

def test_dataset_requires_rights_and_transcript(tmp_path):
    speaker=tmp_path/"raw"/"voice"/"speaker_a"; speaker.mkdir(parents=True)
    wav=speaker/"sample.wav"; torchaudio.save(str(wav),torch.randn(1,96000)*.05,24000)
    wav.with_suffix(".txt").write_text("test transcript",encoding="utf-8")
    prep=DreamCoDatasetPreparer(tmp_path/"raw",tmp_path/"data")
    with pytest.raises(PermissionError,match="rights_sidecar_required"): prep.prepare_voice_clips()
    approve(wav); assert prep.prepare_voice_clips()==1
    output=next((tmp_path/"data"/"train_audio"/"speaker_a").glob("*.wav"))
    assert torchaudio.info(str(output)).sample_rate==24000
    meta=json.loads(output.with_suffix(".json").read_text())
    assert meta["rights"]["training_use_approved"] is True
    assert meta["source_sha256"]==hashlib.sha256(wav.read_bytes()).hexdigest()

def test_dataset_requires_transcript_even_with_rights(tmp_path):
    speaker=tmp_path/"raw"/"voice"/"speaker_a"; speaker.mkdir(parents=True)
    wav=speaker/"sample.wav"; torchaudio.save(str(wav),torch.randn(1,96000)*.05,24000); approve(wav)
    with pytest.raises(RuntimeError,match="transcript_required"): DreamCoDatasetPreparer(tmp_path/"raw",tmp_path/"data").prepare_voice_clips()

def test_checkpoint_hash_and_schema(tmp_path):
    source=nn.Linear(3,2); path=tmp_path/"model.pt"; torch.save({"state_dict":source.state_dict()},path)
    digest=hashlib.sha256(path.read_bytes()).hexdigest(); target=nn.Linear(3,2)
    assert load_verified_checkpoint(target,path,digest)["status"]=="loaded_verified"
    assert all(torch.equal(a,b) for a,b in zip(source.parameters(),target.parameters()))
    with pytest.raises(CheckpointVerificationError,match="sha256_mismatch"): load_verified_checkpoint(nn.Linear(3,2),path,"0"*64)
    with pytest.raises(CheckpointVerificationError,match="keys_mismatch"): load_verified_checkpoint(nn.Linear(4,2),path,digest)

def test_media_assembler_rejects_invalid_tensors(tmp_path):
    mux=NativeMediaAssembler(target_size=(32,32),fps=12)
    with pytest.raises(ValueError,match="non-empty"): mux.export_mp4(torch.empty(0,3,32,32),torch.ones(1,100),tmp_path/"bad.mp4")
    with pytest.raises(ValueError,match="audio_wav"): mux.export_mp4(torch.ones(1,3,32,32),torch.empty(1,0),tmp_path/"bad.mp4")

def test_media_assembler_does_not_fake_success_when_codec_missing(tmp_path,monkeypatch):
    import core.media_assembler as m
    monkeypatch.setattr(m.tvio,"write_video",lambda **kwargs: (_ for _ in ()).throw(RuntimeError("codec unavailable")))
    mux=NativeMediaAssembler(target_size=(32,32),fps=12)
    with pytest.raises(MediaExportError,match="native_mp4_export_failed"): mux.export_mp4(torch.zeros(2,3,32,32),torch.zeros(1,2400),tmp_path/"bad.mp4")
    assert not (tmp_path/"bad.mp4").exists() and not (tmp_path/"bad.partial.mp4").exists()
