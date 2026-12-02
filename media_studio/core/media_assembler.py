"""Native MP4 muxing through the local PyAV/FFmpeg library (no CLI subprocess)."""
from __future__ import annotations
import os
from fractions import Fraction
from pathlib import Path
import av
import numpy as np
import torch
import torch.nn.functional as F

class MediaExportError(RuntimeError):
    """The local encoder could not create and verify an audiovisual MP4."""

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
        video_np=(video.permute(0,2,3,1)*255).round().to(torch.uint8).numpy()
        audio_np=wav.numpy()
        out=Path(output_path)
        if out.suffix.lower()!=".mp4": raise ValueError("output_path must end in .mp4")
        out.parent.mkdir(parents=True,exist_ok=True)
        tmp=out.with_name(out.stem+".partial.mp4"); tmp.unlink(missing_ok=True)
        try:
            layout="mono" if audio_np.shape[0]==1 else "stereo"
            with av.open(str(tmp),mode="w") as container:
                vstream=container.add_stream(video_codec,rate=self.fps)
                vstream.width=self.target_size[1]; vstream.height=self.target_size[0]
                vstream.pix_fmt="yuv420p"; vstream.options={"crf":"18"}
                astream=container.add_stream(audio_codec,rate=self.sample_rate)
                astream.layout=layout
                astream.bit_rate=192_000
                vstream.time_base=Fraction(1,self.fps)
                astream.time_base=Fraction(1,self.sample_rate)
                for index,array in enumerate(video_np):
                    frame=av.VideoFrame.from_ndarray(np.ascontiguousarray(array),format="rgb24")
                    frame.pts=index; frame.time_base=Fraction(1,self.fps)
                    for packet in vstream.encode(frame): container.mux(packet)
                frame_size=int(getattr(astream.codec_context,"frame_size",0) or 1024)
                for start in range(0,audio_np.shape[1],frame_size):
                    chunk=audio_np[:,start:start+frame_size]
                    if chunk.shape[1]<frame_size:
                        chunk=np.pad(chunk,((0,0),(0,frame_size-chunk.shape[1])))
                    audio_frame=av.AudioFrame.from_ndarray(np.ascontiguousarray(chunk),format="fltp",layout=layout)
                    audio_frame.sample_rate=self.sample_rate
                    audio_frame.pts=start; audio_frame.time_base=Fraction(1,self.sample_rate)
                    for packet in astream.encode(audio_frame): container.mux(packet)
                for packet in vstream.encode(None): container.mux(packet)
                for packet in astream.encode(None): container.mux(packet)
            if not tmp.is_file() or tmp.stat().st_size<=0: raise MediaExportError("encoder_did_not_create_mp4")
            with av.open(str(tmp),mode="r") as check:
                if not check.streams.video or not check.streams.audio: raise MediaExportError("mp4_missing_video_or_audio_stream")
            with av.open(str(tmp),mode="r") as check:
                if next(check.decode(video=0),None) is None: raise MediaExportError("mp4_video_stream_not_decodable")
            with av.open(str(tmp),mode="r") as check:
                if next(check.decode(audio=0),None) is None: raise MediaExportError("mp4_audio_stream_not_decodable")
            os.replace(tmp,out)
            return out
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            if isinstance(exc,MediaExportError): raise
            raise MediaExportError("native_pyav_mp4_export_failed: local FFmpeg build must support H.264 and AAC") from exc
