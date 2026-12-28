"""Research-stage joint image/video/lip-sync/music training.

Requires reviewed dataset outputs from prepare_datasets.py. No random-data fallback,
identity impersonation, or production certification is performed.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import torch
import torch.nn.functional as F
import torchaudio
import soundfile as sf
import torchvision.io as tvio
from torch.utils.data import Dataset,DataLoader
from engines.image_diffusion import ImageLatentVAE,MultiSubjectImageDiT
from engines.video_generator import SpatioTemporalVideoDiT
from engines.lip_sync import AudioLipSyncNet
from engines.music_composer import GENRE_ALIASES,GENRE_MAP,MultiGenreMusicComposer

def encode_text(text,max_len,vocab):
    ids=[ord(c)%vocab for c in text[:max_len]] or [1]
    return F.pad(torch.tensor(ids,dtype=torch.long),(0,max(0,max_len-len(ids))))[:max_len]

class LocalVisualMusicDataset(Dataset):
    def __init__(self,image_dir="data/train_images",music_dir="data/train_music",sample_rate=24000,mel_frames=240):
        self.sample_rate=sample_rate; self.mel_frames=mel_frames
        self.mel_transform=torchaudio.transforms.MelSpectrogram(sample_rate=sample_rate,n_fft=1024,hop_length=256,n_mels=80)
        self.images=[]; self.tracks=[]; video_sources={}
        root=Path(image_dir)
        if root.exists():
            for path in sorted(root.glob("*.png"))+sorted(root.glob("*.jpg"))+sorted(root.glob("*.jpeg")):
                meta=path.with_suffix(".json")
                if not meta.is_file(): raise RuntimeError(f"image provenance sidecar missing: {path.name}")
                data=json.loads(meta.read_text(encoding="utf-8"))
                rights=data.get("rights",{}); digest=str(data.get("source_sha256",""))
                if (rights.get("training_use_approved") is not True or not str(rights.get("license","")).strip()
                        or not str(rights.get("consent_record","")).strip() or len(digest)!=64):
                    raise PermissionError(f"image training rights/provenance not approved: {path.name}")
                prompt=str(data.get("prompt","")).strip()
                if not prompt: raise RuntimeError(f"image prompt missing: {path.name}")
                self.images.append((path,prompt))
                if str(data.get("source_name","")).lower().endswith((".mp4",".mov",".avi",".mkv")):
                    video_sources.setdefault(str(data.get("source_sha256","")),[]).append((int(data.get("frame_index",-1)),path))
        music=Path(music_dir)
        if music.exists():
            for genre_dir in sorted(p for p in music.iterdir() if p.is_dir()):
                raw_genre=genre_dir.name.lower()
                genre=GENRE_ALIASES.get(raw_genre,raw_genre)
                if genre not in GENRE_MAP:
                    raise RuntimeError(f"unsupported_music_genre:{raw_genre}; add a reviewed genre mapping instead of silently skipping its data")
                for path in sorted(genre_dir.glob("*.wav")):
                    meta=path.with_suffix(".json")
                    if not meta.is_file(): raise RuntimeError(f"music provenance sidecar missing: {path.name}")
                    data=json.loads(meta.read_text(encoding="utf-8"))
                    rights=data.get("rights",{}); digest=str(data.get("source_sha256",""))
                    if (rights.get("training_use_approved") is not True or not str(rights.get("license","")).strip()
                            or not str(rights.get("consent_record","")).strip() or len(digest)!=64):
                        raise PermissionError(f"music training rights/provenance not approved: {path.name}")
                    description=str(data.get("description","")).strip()
                    if not description: raise RuntimeError(f"music description missing: {path.name}")
                    bpm_raw = data.get("bpm_estimate")
                    bpm_value = float(bpm_raw) if isinstance(bpm_raw, (int, float)) and 65.0 <= float(bpm_raw) <= 180.0 else 0.0
                    self.tracks.append((path,GENRE_MAP[genre],description,bpm_value))
        self.video_clips=[]
        for source_hash, frames in video_sources.items():
            ordered=sorted((frame,path) for frame,path in frames if frame>=0)
            for offset in range(0,len(ordered)-7,8):
                group=ordered[offset:offset+8]
                if len(group)==8 and len({frame for frame,_ in group})==8:
                    self.video_clips.append([path for _,path in group])
        if not self.images or not self.tracks or not self.video_clips:
            raise RuntimeError("Stage 2/3 training requires rights-approved images, music segments, and at least eight video keyframes from one source; no synthetic fallback is permitted.")
    def __len__(self): return max(len(self.images),len(self.tracks))
    def __getitem__(self,index):
        image_path,prompt=self.images[index%len(self.images)]
        image=tvio.read_image(str(image_path),mode=tvio.ImageReadMode.RGB).float()/127.5-1.0
        image=F.interpolate(image.unsqueeze(0),size=(256,256),mode="bilinear",align_corners=False).squeeze(0)
        clip_paths=self.video_clips[index%len(self.video_clips)]
        clip_images=[]
        for frame_path in clip_paths:
            frame=tvio.read_image(str(frame_path),mode=tvio.ImageReadMode.RGB).float()/127.5-1.0
            clip_images.append(F.interpolate(frame.unsqueeze(0),size=(256,256),mode="bilinear",align_corners=False).squeeze(0))
        clip_images=torch.stack(clip_images)
        music_path,genre,description,bpm=self.tracks[index%len(self.tracks)]
        samples,sr=sf.read(str(music_path),dtype="float32",always_2d=True)
        wav=torch.from_numpy(samples.T.copy()).mean(0)
        if sr!=self.sample_rate: wav=torchaudio.functional.resample(wav,sr,self.sample_rate)
        needed=(self.mel_frames-1)*256+1024
        wav=wav[:needed]
        if wav.numel()<needed: wav=F.pad(wav,(0,needed-wav.numel()))
        mel=torch.log(self.mel_transform(wav).clamp_min(1e-5)).transpose(0,1)[:self.mel_frames]
        bins=torch.linspace(80,520,80)
        f0=(torch.softmax(mel,dim=-1)*bins).sum(-1)
        return image,clip_images,encode_text(prompt,32,512),mel,f0,torch.tensor(genre),torch.tensor(bpm),encode_text(description,64,256)

def train_visual_and_music(args):
    mps_available = hasattr(torch.backends, "mps") and torch.backends.mps.is_available()
    device=torch.device("cuda" if torch.cuda.is_available() and not args.cpu else "mps" if mps_available and not args.cpu else "cpu")
    dataset=LocalVisualMusicDataset(args.image_dir,args.music_dir)
    loader=DataLoader(dataset,batch_size=args.batch_size,shuffle=True,drop_last=False)
    image_vae=ImageLatentVAE().to(device); image_dit=MultiSubjectImageDiT().to(device)
    video_dit=SpatioTemporalVideoDiT(num_frames=8).to(device); lip_sync=AudioLipSyncNet().to(device)
    music=MultiGenreMusicComposer().to(device)
    modules=[image_vae,image_dit,video_dit,lip_sync,music]
    optimizer=torch.optim.AdamW([p for m in modules for p in m.parameters()],lr=args.lr,weight_decay=1e-2)
    out=Path(args.checkpoint_dir); out.mkdir(parents=True,exist_ok=True)
    for epoch in range(1,args.epochs+1):
        for model in modules: model.train()
        total=0.0
        for image,clip_images,prompt,mel,f0,genre,bpm,lyrics in loader:
            image=image.to(device); clip_images=clip_images.to(device); prompt=prompt.to(device); mel=mel.to(device); f0=f0.to(device)
            genre=genre.to(device); bpm=bpm.to(device); lyrics=lyrics.to(device); batch=image.size(0)
            optimizer.zero_grad(set_to_none=True)
            latent=image_vae.encode(image); reconstructed=image_vae.decode(latent)
            loss_vae=F.l1_loss(reconstructed,image)
            t=torch.rand(batch,device=device); noise=torch.randn_like(latent)
            zt=(1-t[:,None,None,None])*noise+t[:,None,None,None]*latent.detach()
            # Identity conditioning is deliberately neutral until a separately trained,
            # consented face encoder checkpoint is supplied.
            neutral_identity=torch.zeros(batch,1,512,device=device)
            pred=image_dit(zt,t,prompt,neutral_identity)
            loss_image=F.mse_loss(pred,latent.detach()-noise)
            clip_latent=image_vae.encode(clip_images.reshape(batch*8,3,256,256)).reshape(batch,8,4,32,32).detach()
            keyframe_latent=clip_latent[:,0]
            t_video=torch.rand(batch,device=device); video_noise=torch.randn_like(clip_latent)
            video_t=(1-t_video[:,None,None,None,None])*video_noise+t_video[:,None,None,None,None]*clip_latent
            pred_video=video_dit(video_t,t_video,keyframe_latent)
            loss_video=F.mse_loss(pred_video,clip_latent-video_noise)
            face=F.interpolate(image,size=(128,128),mode="bilinear",align_corners=False)
            masked=face.clone(); masked[:,:,64:,:]=0
            mel_window=mel[:,:16,:].transpose(1,2)
            pred_face=lip_sync(face,masked,mel_window)
            loss_lipsync=F.l1_loss(pred_face,face)
            t_music=torch.rand(batch,device=device); noise_m=torch.randn_like(mel)
            mel_t=(1-t_music[:,None,None])*noise_m+t_music[:,None,None]*mel
            pred_mel,pred_f0=music(mel_t,t_music,genre,bpm,lyrics)
            loss_music=F.mse_loss(pred_mel,mel-noise_m)+.01*F.l1_loss(pred_f0,f0)
            loss=loss_vae+loss_image+loss_video+loss_lipsync+loss_music
            loss.backward(); torch.nn.utils.clip_grad_norm_([p for m in modules for p in m.parameters()],1.0)
            optimizer.step(); total+=loss.detach().item()
        checkpoint=out/"stage2_3_latest.pt"
        torch.save({"image_vae":image_vae.state_dict(),"image_dit":image_dit.state_dict(),
                    "video_dit":video_dit.state_dict(),"lip_sync":lip_sync.state_dict(),
                    "music_composer":music.state_dict(),"epoch":epoch,"dataset_items":len(dataset),
                    "status":"research_checkpoint_not_production_certification",
                    "identity_conditioning":"neutral_until_verified_face_encoder_is_available"},checkpoint)
        digest=hashlib.sha256(checkpoint.read_bytes()).hexdigest()
        manifest={"status":"UNATTESTED_CHECKPOINT_HASH","checkpoint":checkpoint.name,"sha256":digest,
                  "epoch":epoch,"dataset_items":len(dataset),"mean_loss":total/len(loader),
                  "note":"Digest is a handoff value, not an independent training attestation."}
        (out/"stage2_3_latest.manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
        print(f"epoch={epoch}/{args.epochs} loss={total/len(loader):.6f} sha256={digest}")
    return out/"stage2_3_latest.pt"

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--image-dir",default="data/train_images"); p.add_argument("--music-dir",default="data/train_music")
    p.add_argument("--checkpoint-dir",default="checkpoints/stage2_3"); p.add_argument("--epochs",type=int,default=10)
    p.add_argument("--batch-size",type=int,default=2); p.add_argument("--lr",type=float,default=2e-4); p.add_argument("--cpu",action="store_true")
    a=p.parse_args()
    if a.epochs<1 or a.batch_size<1 or a.lr<=0: p.error("epochs/batch-size must be positive and learning rate must be > 0")
    train_visual_and_music(a)
