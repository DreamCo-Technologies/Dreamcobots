"""Rights-aware local dataset preparation for DreamCo Media Studio."""
from __future__ import annotations
import hashlib, json, re
from pathlib import Path
from typing import Any
import torch
import torch.nn.functional as F
import torchaudio
import soundfile as sf
import av
import torchvision.io as tvio

AUDIO_EXTENSIONS={".wav",".mp3",".flac",".ogg",".m4a"}
VIDEO_EXTENSIONS={".mp4",".mov",".avi",".mkv"}

class DatasetPreparationError(RuntimeError):
    pass

class DreamCoDatasetPreparer:
    def __init__(self, raw_root="raw_media", out_root="data", sample_rate=24000):
        if sample_rate != 24000: raise ValueError("canonical sample rate is 24 kHz")
        self.raw_root=Path(raw_root).resolve(); self.out_root=Path(out_root).resolve(); self.sample_rate=sample_rate
        self.audio_out=self.out_root/"train_audio"; self.music_out=self.out_root/"train_music"; self.image_out=self.out_root/"train_images"
        for p in (self.audio_out,self.music_out,self.image_out): p.mkdir(parents=True,exist_ok=True)

    @staticmethod
    def _label(value):
        result=re.sub(r"[^a-zA-Z0-9_-]+","_",value).strip("_").lower()
        if not result or result in {".",".."}: raise DatasetPreparationError("invalid_source_label")
        return result[:64]

    @staticmethod
    def _hash(path):
        h=hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
        return h.hexdigest()

    def _rights(self, source):
        if source.is_symlink() or not source.is_file(): raise DatasetPreparationError("source_must_be_regular_file")
        try: source.resolve().relative_to(self.raw_root)
        except ValueError as exc: raise DatasetPreparationError("source_outside_raw_root") from exc
        sidecar=source.with_suffix(source.suffix+".rights.json")
        if not sidecar.is_file(): raise PermissionError(f"rights_sidecar_required:{sidecar.name}")
        try: record=json.loads(sidecar.read_text(encoding="utf-8"))
        except (OSError,json.JSONDecodeError) as exc: raise DatasetPreparationError("invalid_rights_sidecar") from exc
        if record.get("training_use_approved") is not True or not str(record.get("license","")).strip() or not str(record.get("consent_record","")).strip():
            raise PermissionError(f"training_rights_not_approved:{source.name}")
        return record

    def _audio(self, source):
        samples,sr=sf.read(str(source),dtype="float32",always_2d=True)
        wav=torch.from_numpy(samples.T.copy())
        if wav.ndim!=2 or not wav.numel(): raise DatasetPreparationError(f"invalid_audio:{source.name}")
        wav=wav.float().mean(0,keepdim=True)
        if sr!=self.sample_rate: wav=torchaudio.functional.resample(wav,sr,self.sample_rate)
        if not torch.isfinite(wav).all(): raise DatasetPreparationError("non_finite_audio")
        peak=wav.abs().max()
        if peak>1e-6: wav=wav/peak*.95
        return wav

    def _tags(self,wav):
        x=wav[0,:self.sample_rate*2]
        if x.numel()<2: return ["short"]
        mag=torch.fft.rfft(x).abs(); freq=torch.fft.rfftfreq(x.numel(),d=1/self.sample_rate)
        centroid=(mag*freq).sum()/mag.sum().clamp_min(1e-8); rms=wav.square().mean().sqrt()
        return ["bright" if centroid.item()>=2200 else "warm","energetic" if rms.item()>=.18 else "smooth"]

    def _bpm(self,wav):
        hop=512; x=wav[0]
        if x.numel()<1024+hop*100: return 115.0
        energy=x.unfold(0,1024,hop).square().mean(-1); onset=F.relu(energy[1:]-energy[:-1]); onset-=onset.mean()
        fps=self.sample_rate/hop; lo=max(1,int(fps*60/180)); hi=min(onset.numel()-1,int(fps*60/65))
        if hi<=lo: return 115.0
        scores=torch.stack([(onset[:-lag]*onset[lag:]).sum() for lag in range(lo,hi+1)])
        return round(60*fps/(lo+int(scores.argmax())),1)

    @staticmethod
    def _write(path, data): path.write_text(json.dumps(data,sort_keys=True,indent=2),encoding="utf-8")

    def prepare_voice_clips(self,clip_seconds=4.0,silence_threshold=.015):
        root=self.raw_root/"voice"
        if not root.exists(): return 0
        if clip_seconds<=0 or silence_threshold<0: raise ValueError("invalid clip settings")
        count=0; size=int(clip_seconds*self.sample_rate)
        for speaker_dir in sorted(p for p in root.iterdir() if p.is_dir() and not p.is_symlink()):
            speaker=self._label(speaker_dir.name); target=self.audio_out/speaker; target.mkdir(parents=True,exist_ok=True)
            for source in sorted(p for p in speaker_dir.iterdir() if p.suffix.lower() in AUDIO_EXTENSIONS):
                rights=self._rights(source); wav=self._audio(source); txt=source.with_suffix(".txt")
                if not txt.is_file() or not txt.read_text(encoding="utf-8").strip(): raise DatasetPreparationError(f"transcript_required:{source.name}")
                transcript=txt.read_text(encoding="utf-8").strip(); digest=self._hash(source)
                for index,start in enumerate(range(0,wav.size(1),size)):
                    clip=wav[:,start:start+size]
                    if clip.size(1)<size: break
                    if clip.square().mean().sqrt().item()<silence_threshold: continue
                    stem=f"{digest[:16]}_{index:04d}"; out=target/f"{stem}.wav"; sf.write(str(out),clip.squeeze(0).numpy(),self.sample_rate)
                    out.with_suffix(".txt").write_text(transcript,encoding="utf-8")
                    self._write(out.with_suffix(".json"),{"source_sha256":digest,"source_name":source.name,"speaker_id":speaker,"transcript":transcript,"tags":self._tags(clip),"rights":rights,"sample_rate":self.sample_rate,"clip_index":index})
                    count+=1
        return count

    def prepare_music_tracks(self,segment_seconds=8.0):
        root=self.raw_root/"music"
        if not root.exists(): return 0
        if segment_seconds<=0: raise ValueError("segment_seconds must be positive")
        count=0; size=int(segment_seconds*self.sample_rate)
        for genre_dir in sorted(p for p in root.iterdir() if p.is_dir() and not p.is_symlink()):
            genre=self._label(genre_dir.name); target=self.music_out/genre; target.mkdir(parents=True,exist_ok=True)
            for source in sorted(p for p in genre_dir.iterdir() if p.suffix.lower() in AUDIO_EXTENSIONS):
                rights=self._rights(source); wav=self._audio(source); txt=source.with_suffix(".txt")
                description=txt.read_text(encoding="utf-8").strip() if txt.is_file() else ""
                if not description: raise DatasetPreparationError(f"music_description_or_lyrics_required:{source.name}")
                digest=self._hash(source); bpm=self._bpm(wav)
                for index in range(wav.size(1)//size):
                    clip=wav[:,index*size:(index+1)*size]; stem=f"{digest[:16]}_{index:04d}"
                    out=target/f"{stem}.wav"; sf.write(str(out),clip.squeeze(0).numpy(),self.sample_rate)
                    self._write(out.with_suffix(".json"),{"source_sha256":digest,"source_name":source.name,"genre":genre,"bpm_estimate":bpm,"tags":self._tags(clip),"description":description,"rights":rights,"sample_rate":self.sample_rate,"segment_index":index})
                    count+=1
        return count

    def prepare_video_keyframes(self,frame_stride=24,target_size=(256,256)):
        root=self.raw_root/"videos"
        if not root.exists(): return 0
        if frame_stride<1 or min(target_size)<1: raise ValueError("invalid video extraction settings")
        count=0
        for source in sorted(p for p in root.iterdir() if p.suffix.lower() in VIDEO_EXTENSIONS):
            rights=self._rights(source)
            txt=source.with_suffix(".txt"); prompt=txt.read_text(encoding="utf-8").strip() if txt.is_file() else ""
            if not prompt: raise DatasetPreparationError(f"video_scene_description_required:{source.name}")
            digest=self._hash(source)
            with av.open(str(source),mode="r") as container:
                stream=next((item for item in container.streams if item.type=="video"),None)
                if stream is None: continue
                info={"fps":float(stream.average_rate) if stream.average_rate else 0.0,
                      "width":int(stream.codec_context.width),"height":int(stream.codec_context.height)}
                for index,decoded in enumerate(container.decode(stream)):
                    if index%frame_stride: continue
                    rgb=decoded.to_ndarray(format="rgb24")
                    frame=torch.from_numpy(rgb.copy()).permute(2,0,1).float().div(255).unsqueeze(0)
                    frame=F.interpolate(frame,size=target_size,mode="bilinear",align_corners=False)
                    out=self.image_out/f"{digest[:16]}_f{index:06d}.png"
                    tvio.write_png((frame[0].clamp(0,1)*255).round().byte(),str(out))
                    self._write(out.with_suffix(".json"),{"source_sha256":digest,"source_name":source.name,"frame_index":index,"prompt":prompt,"rights":rights,"video_info":info})
                    count+=1
        return count

    def build_all(self):
        counts={"voice_clips_created":self.prepare_voice_clips(),"music_segments_created":self.prepare_music_tracks(),"video_keyframes_created":self.prepare_video_keyframes()}
        self._write(self.out_root/"dataset_manifest.json",{"status":"prepared_not_training_approved","sample_rate":self.sample_rate,"counts":counts,"note":"Counts are not training authorization or model-quality evidence."})
        return counts

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--raw-root",default="raw_media"); p.add_argument("--out-root",default="data")
    args=p.parse_args(); print(json.dumps(DreamCoDatasetPreparer(args.raw_root,args.out_root).build_all(),indent=2))
