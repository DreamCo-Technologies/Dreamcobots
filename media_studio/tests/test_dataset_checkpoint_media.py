import hashlib
import json
import pytest
import torch
import torchaudio
import soundfile as sf
from torch import nn
from media_studio.core.checkpoint_loader import CheckpointVerificationError,load_verified_checkpoint
from media_studio.core.media_assembler import MediaExportError,NativeMediaAssembler
from media_studio.training.prepare_datasets import DreamCoDatasetPreparer

def approve(path):
    path.with_suffix(path.suffix+".rights.json").write_text(json.dumps({"training_use_approved":True,"license":"owner-approved-test-fixture","consent_record":"test-consent-001"}),encoding="utf-8")

def test_dataset_requires_rights_and_transcript(tmp_path):
    speaker=tmp_path/"raw"/"voice"/"speaker_a"; speaker.mkdir(parents=True)
    wav=speaker/"sample.wav"; sf.write(str(wav),torch.randn(96000).numpy()*.05,24000)
    wav.with_suffix(".txt").write_text("test transcript",encoding="utf-8")
    prep=DreamCoDatasetPreparer(tmp_path/"raw",tmp_path/"data")
    with pytest.raises(PermissionError,match="rights_sidecar_required"): prep.prepare_voice_clips()
    approve(wav); assert prep.prepare_voice_clips()==1
    output=next((tmp_path/"data"/"train_audio"/"speaker_a").glob("*.wav"))
    assert sf.info(str(output)).samplerate==24000
    assert output.with_suffix(".txt").read_text(encoding="utf-8")=="test transcript"
    meta=json.loads(output.with_suffix(".json").read_text())
    assert meta["rights"]["training_use_approved"] is True
    assert meta["source_sha256"]==hashlib.sha256(wav.read_bytes()).hexdigest()

def test_long_voice_recording_requires_timestamped_transcript_segments(tmp_path):
    speaker=tmp_path/"raw"/"voice"/"speaker_a"; speaker.mkdir(parents=True)
    wav=speaker/"long.wav"
    sf.write(str(wav),torch.randn(8*24_000).numpy()*.05,24_000)
    wav.with_suffix(".txt").write_text("one transcript for the whole recording",encoding="utf-8")
    approve(wav)
    prep=DreamCoDatasetPreparer(tmp_path/"raw",tmp_path/"data")
    with pytest.raises(RuntimeError,match="transcript_alignment_required"):
        prep.prepare_voice_clips()

    wav.with_suffix(wav.suffix+".segments.json").write_text(json.dumps({
        "segments":[
            {"start_seconds":0.0,"end_seconds":4.0,"text":"first aligned phrase"},
            {"start_seconds":4.0,"end_seconds":8.0,"text":"second aligned phrase"}
        ]
    }),encoding="utf-8")
    assert prep.prepare_voice_clips()==2
    clips=sorted((tmp_path/"data"/"train_audio"/"speaker_a").glob("*.wav"))
    assert len(clips)==2
    assert clips[0].with_suffix(".txt").read_text(encoding="utf-8")=="first aligned phrase"
    assert clips[1].with_suffix(".txt").read_text(encoding="utf-8")=="second aligned phrase"
    metadata=json.loads(clips[0].with_suffix(".json").read_text(encoding="utf-8"))
    assert metadata["transcript_alignment"]=="timestamped"


def test_dataset_requires_transcript_even_with_rights(tmp_path):
    speaker=tmp_path/"raw"/"voice"/"speaker_a"; speaker.mkdir(parents=True)
    wav=speaker/"sample.wav"; sf.write(str(wav),torch.randn(96000).numpy()*.05,24000); approve(wav)
    with pytest.raises(RuntimeError,match="transcript_required"): DreamCoDatasetPreparer(tmp_path/"raw",tmp_path/"data").prepare_voice_clips()

def test_checkpoint_hash_and_schema(tmp_path):
    source=nn.Linear(3,2); path=tmp_path/"model.pt"; torch.save({"state_dict":source.state_dict()},path)
    digest=hashlib.sha256(path.read_bytes()).hexdigest(); target=nn.Linear(3,2)
    assert load_verified_checkpoint(target,path,digest)["status"]=="loaded_verified"
    assert all(torch.equal(a,b) for a,b in zip(source.parameters(),target.parameters()))
    with pytest.raises(CheckpointVerificationError,match="sha256_mismatch"): load_verified_checkpoint(nn.Linear(3,2),path,"0"*64)
    with pytest.raises(CheckpointVerificationError,match="shape_mismatch"): load_verified_checkpoint(nn.Linear(4,2),path,digest)

def test_media_assembler_rejects_invalid_tensors(tmp_path):
    mux=NativeMediaAssembler(target_size=(32,32),fps=12)
    with pytest.raises(ValueError,match="non-empty"): mux.export_mp4(torch.empty(0,3,32,32),torch.ones(1,100),tmp_path/"bad.mp4")
    with pytest.raises(ValueError,match="audio_wav"): mux.export_mp4(torch.ones(1,3,32,32),torch.empty(1,0),tmp_path/"bad.mp4")

def test_media_assembler_does_not_fake_success_when_codec_missing(tmp_path,monkeypatch):
    import core.media_assembler as m
    monkeypatch.setattr(m.av,"open",lambda *args,**kwargs: (_ for _ in ()).throw(RuntimeError("codec unavailable")))
    mux=NativeMediaAssembler(target_size=(32,32),fps=12)
    with pytest.raises(MediaExportError,match="native_pyav_mp4_export_failed"): mux.export_mp4(torch.zeros(2,3,32,32),torch.zeros(1,2400),tmp_path/"bad.mp4")
    assert not (tmp_path/"bad.mp4").exists() and not (tmp_path/"bad.partial.mp4").exists()


def test_stage2_3_dataset_requires_real_ordered_video_clips_and_music(tmp_path):
    from media_studio.training.train_visual_music import LocalVisualMusicDataset
    from torchvision.io import write_png
    images=tmp_path/"images"; images.mkdir()
    music=tmp_path/"music"/"hip_hop"; music.mkdir(parents=True)
    rights={"training_use_approved":True,"license":"test-fixture","consent_record":"test-consent"}
    for index in range(8):
        image_path=images/f"frame_{index:02d}.png"
        write_png(torch.full((3,32,32),index,dtype=torch.uint8),str(image_path))
        image_path.with_suffix(".json").write_text(json.dumps({
            "source_name":"fixture.mp4","source_sha256":"a"*64,"frame_index":index,
            "prompt":"test video frame","rights":rights
        }),encoding="utf-8")
    audio_path=music/"beat.wav"
    sf.write(str(audio_path),torch.randn(24_000).numpy()*.03,24_000)
    audio_path.with_suffix(".json").write_text(json.dumps({
        "description":"instrumental test beat","bpm_estimate":120.0,
        "source_sha256":"b"*64,"rights":rights
    }),encoding="utf-8")
    unknown_audio=music/"unknown.wav"
    sf.write(str(unknown_audio),torch.randn(24_000).numpy()*.02,24_000)
    unknown_audio.with_suffix(".json").write_text(json.dumps({
        "description":"instrumental beat with no reliable tempo estimate","bpm_estimate":None,
        "source_sha256":"c"*64,"rights":rights
    }),encoding="utf-8")
    dataset=LocalVisualMusicDataset(str(images),str(tmp_path/"music"),mel_frames=32)
    sample=dataset[0]
    unknown_sample=dataset[1]
    assert sample[1].shape==(8,3,256,256)
    assert sample[3].shape==(32,80)
    assert sample[5].item()==0
    assert sample[6].item()==120.0
    assert unknown_sample[6].item()==0.0


def test_music_composer_contract_shapes():
    from engines.music_composer import GENRE_MAP,MultiGenreMusicComposer
    model=MultiGenreMusicComposer(hidden_dim=32).eval()
    with torch.no_grad():
        mel,f0=model(torch.randn(2,12,80),torch.rand(2),
                     torch.full((2,),GENRE_MAP["rock"]),
                     torch.full((2,),120.0),torch.randint(0,256,(2,16)))
    assert mel.shape==(2,12,80)
    assert f0.shape==(2,12)
    assert torch.isfinite(mel).all() and torch.isfinite(f0).all()


def test_model_runtime_loads_only_hash_verified_component_sets(tmp_path):
    from media_studio.core.model_runtime import MediaStudioModelRuntime
    names=("speaker_encoder","acoustic_model","image_vae","image_dit","video_dit","lip_sync","music_composer")
    source={name:nn.Linear(3,2) for name in names}
    target={name:nn.Linear(3,2) for name in names}
    stage1=tmp_path/"stage1.pt"
    stage23=tmp_path/"stage23.pt"
    torch.save({name:source[name].state_dict() for name in names[:2]},stage1)
    torch.save({name:source[name].state_dict() for name in names[2:]},stage23)
    h1=hashlib.sha256(stage1.read_bytes()).hexdigest()
    h23=hashlib.sha256(stage23.read_bytes()).hexdigest()
    runtime=MediaStudioModelRuntime(device="cpu",modules=target,
        stage1_path=stage1,stage1_sha256=h1,stage2_3_path=stage23,stage2_3_sha256=h23)
    assert runtime.loaded_checkpoints["stage1_loaded"] is True
    assert runtime.loaded_checkpoints["stage2_3_loaded"] is True
    assert runtime.loaded_checkpoints["capabilities"]["voice_waveform_generation"] is False
    assert runtime.reload_checkpoints()["stage2_3_loaded"] is True


def test_stage1_trainer_rejects_audio_without_rights_provenance(tmp_path):
    from training.train_stage1 import SpeechDataset
    speaker=tmp_path/"speaker_a"; speaker.mkdir()
    wav=speaker/"sample.wav"
    sf.write(str(wav),torch.randn(48_000).numpy()*.05,24_000)
    wav.with_suffix(".txt").write_text("fixture transcript",encoding="utf-8")
    with pytest.raises(PermissionError,match="training_rights_metadata_required"):
        SpeechDataset(tmp_path)
