"""Native MP4 muxing through torchvision's local PyAV/FFmpeg backend."""
from __future__ import annotations
import os
from pathlib import Path
import torch
import torch.nn.functional as F
import torchvision.io as tvio

class MediaExportError(RuntimeError):
    pass

class NativeMediaAssembler:
    def __init__(self,target_size=(512,512),fps=24,sample_rate=24000):
        if min(target_size)<1 or fps<1 or sample_rate<1: raise ValueError("invalid media dimensions or rates")
        self.target_size=target_size; self.fps=fps; self.sample_rate=sample_rate

    def export_mp4(self,frames:torch.Tensor,audio_wav:torch.Tensor,output_path:str|Path,video_codec="libx264",audio_codec="aac")->Path:
        if not isinstance(frames,torch.Tensor) or frames.ndim!=4 or frames.size(1)!=3 or frames.size(0)<1:
            raise ValueError("frames must be non-empty (T,3,H,W)")
        if not isinstance(audio_wav,torch.Tensor): raise ValueError("audio_wav must be a tensor")
        wav=audio_wav.detach().to(device="cpu",dtype=torch.float32)
        if wav.ndim==1: wav=wav.unsqueeze(0)
        if wav.ndim!=2 or wav.size(0) not in (1,2) or wav.size(1)<1: raise ValueError("audio_wav must be (N,) or (1|2,N)")
        if not torch.isfinite(wav).all(): raise ValueError("audio_wav contains non-finite values")
        wav=wav.clamp(-1,1)
        video=frames.detach().to(device="cpu",dtype=torch.float32)
        if not torch.isfinite(video).all(): raise ValueError("frames contain non-finite values")
        if video.min().item()<0: video=(video+1)*.5
        video=video.clamp(0,1)
        if tuple(video.shape[-2:])!=self.target_size: video=F.interpolate(video,size=self.target_size,mode="bilinear",align_corners=False)
        audio_frames=max(1,int(round(wav.size(1)/self.sample_rate*self.fps)))
        if video.size(0)<audio_frames:
            video=video.repeat((audio_frames+video.size(0)-1)//video.size(0),1,1,1)[:audio_frames]
        elif video.size(0)>audio_frames:
            target_samples=int(round(video.size(0)/self.fps*self.sample_rate))
            wav=F.pad(wav,(0,max(0,target_samples-wav.size(1))))[:,:target_samples]
        arr=(video.permute(0,2,3,1)*255).round().to(torch.uint8)
        out=Path(output_path)
        if out.suffix.lower()!=".mp4": raise ValueError("output_path must end in .mp4")
        out.parent.mkdir(parents=True,exist_ok=True); tmp=out.with_name(out.stem+".partial.mp4"); tmp.unlink(missing_ok=True)
        try:
            tvio.write_video(filename=str(tmp),video_array=arr,fps=self.fps,video_codec=video_codec,
                options={"crf":"18","pix_fmt":"yuv420p"},audio_array=wav,audio_fps=self.sample_rate,audio_codec=audio_codec)
            if not tmp.is_file() or tmp.stat().st_size<=0: raise MediaExportError("encoder_did_not_create_mp4")
            video_check,audio_check,info=tvio.read_video(str(tmp),pts_unit="sec")
            if not video_check.numel() or not audio_check.numel() or not info.get("audio_fps"):
                raise MediaExportError("mp4_missing_video_or_audio_stream")
            os.replace(tmp,out); return out
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            if isinstance(exc,MediaExportError): raise
            raise MediaExportError("native_mp4_export_failed: local PyAV/FFmpeg must support the requested H.264 and AAC codecs") from exc
