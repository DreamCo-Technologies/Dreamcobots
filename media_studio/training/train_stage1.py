"""Fail-closed Stage 1 acoustic/speaker training entry point.

Requires real, rights-cleared WAV/transcript pairs. No random-data fallback is allowed.
This baseline trains a speaker encoder and flow acoustic model; vocoder training needs
aligned waveform targets and adversarial/multi-resolution spectral losses before release.
"""
import argparse
import hashlib
import json
from pathlib import Path
import torch
import torch.nn.functional as F
import torchaudio
import soundfile as sf
from torch.utils.data import Dataset,DataLoader

from engines.voice_synth import VoiceFlowAcousticModel
from engines.identity_encoder import SpeakerTimbreEncoder, ArcFaceMarginHead


class SpeechDataset(Dataset):
    def __init__(self,root,sample_rate=24000,seconds=2):
        self.root=Path(root); self.sr=sample_rate; self.length=sample_rate*seconds
        self.items=[]
        if self.root.exists():
            for speaker in sorted(p for p in self.root.iterdir() if p.is_dir()):
                for wav in sorted(speaker.glob("*.wav")):
                    txt=wav.with_suffix(".txt")
                    meta=wav.with_suffix(".json")
                    if not txt.is_file() or not txt.read_text(encoding="utf-8").strip():
                        continue
                    if not meta.is_file():
                        raise PermissionError(f"training_rights_metadata_required:{wav.name}")
                    try:
                        provenance=json.loads(meta.read_text(encoding="utf-8"))
                    except (OSError,json.JSONDecodeError) as exc:
                        raise RuntimeError(f"invalid_training_provenance:{wav.name}") from exc
                    rights=provenance.get("rights",{})
                    digest=str(provenance.get("source_sha256",""))
                    if (rights.get("training_use_approved") is not True
                            or not str(rights.get("license","")).strip()
                            or not str(rights.get("consent_record","")).strip()
                            or len(digest)!=64):
                        raise PermissionError(f"training_rights_not_approved:{wav.name}")
                    self.items.append((wav,speaker.name,txt))
        if not self.items: raise RuntimeError("No valid WAV+transcript pairs found; refusing synthetic fallback training.")
        self.speakers={name:i for i,name in enumerate(sorted({x[1] for x in self.items}))}
        if len(self.speakers)<2: raise RuntimeError("Speaker-discriminative training requires at least two speakers.")
        self.mel=torchaudio.transforms.MelSpectrogram(sample_rate=sample_rate,n_fft=1024,hop_length=256,n_mels=80)
    def __len__(self): return len(self.items)
    def __getitem__(self,i):
        path,name,txt=self.items[i]
        samples,sr=sf.read(str(path),dtype="float32",always_2d=True)
        wav=torch.from_numpy(samples.T.copy()).mean(0)
        if sr!=self.sr: wav=torchaudio.functional.resample(wav,sr,self.sr)
        wav=wav[:self.length]
        wav=F.pad(wav,(0,max(0,self.length-wav.numel())))
        transcript=txt.read_text(encoding="utf-8").strip().lower()
        tokens=torch.tensor([ord(c)%256 for c in transcript[:128]] or [1],dtype=torch.long)
        tokens=F.pad(tokens,(0,128-tokens.numel()))
        mel=torch.log(self.mel(wav).clamp_min(1e-5)).T
        # This is an explicitly labelled coarse pitch proxy, not an F0 estimator.
        bins=torch.linspace(60,500,80)
        f0=(torch.softmax(mel,dim=-1)*bins).sum(-1)
        return wav,mel,tokens,f0,torch.tensor(self.speakers[name])


def train(args):
    mps_available = hasattr(torch.backends, "mps") and torch.backends.mps.is_available()
    device=torch.device("cuda" if torch.cuda.is_available() and not args.cpu else "mps" if mps_available and not args.cpu else "cpu")
    ds=SpeechDataset(args.audio_dir)
    loader=DataLoader(ds,batch_size=args.batch_size,shuffle=True,drop_last=True)
    if len(loader)==0: raise RuntimeError("Dataset is smaller than one full batch.")
    speaker=SpeakerTimbreEncoder().to(device); acoustic=VoiceFlowAcousticModel().to(device)
    speaker_head=ArcFaceMarginHead(256, len(ds.speakers)).to(device)
    trainable=list(speaker.parameters())+list(acoustic.parameters())+list(speaker_head.parameters())
    opt=torch.optim.AdamW(trainable,lr=args.lr)
    out=Path(args.checkpoint_dir); out.mkdir(parents=True,exist_ok=True)
    for epoch in range(1,args.epochs+1):
        speaker.train(); acoustic.train(); speaker_head.train(); total=0.0
        for wav,mel,tokens,f0,labels in loader:
            wav,mel,tokens,f0,labels=[x.to(device) for x in (wav,mel,tokens,f0,labels)]
            emb=speaker(wav)
            acoustic_loss=acoustic.compute_cfm_loss(mel,tokens,emb,f0)
            speaker_loss=F.cross_entropy(speaker_head(emb,labels),labels)
            loss=acoustic_loss + 0.1 * speaker_loss
            opt.zero_grad(set_to_none=True); loss.backward()
            torch.nn.utils.clip_grad_norm_(trainable,1.0)
            opt.step(); total+=loss.item()
        avg=total/len(loader)
        checkpoint=out/"stage1_latest.pt"
        torch.save({"epoch":epoch,"speaker_encoder":speaker.state_dict(),
                    "speaker_head":speaker_head.state_dict(),
                    "acoustic_model":acoustic.state_dict(),"loss":avg,
                    "dataset_items":len(ds),"speaker_count":len(ds.speakers),
                    "status":"research_checkpoint_not_production_certification"},checkpoint)
        digest=hashlib.sha256(checkpoint.read_bytes()).hexdigest()
        manifest={"status":"UNATTESTED_CHECKPOINT_HASH","checkpoint":checkpoint.name,"sha256":digest,
                  "epoch":epoch,"dataset_items":len(ds),"speaker_count":len(ds.speakers),
                  "note":"Digest is a handoff value, not an independent training attestation."}
        (out/"stage1_latest.manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
        print(f"epoch={epoch} loss={avg:.6f} sha256={digest}")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--audio-dir",default="data/train_audio"); p.add_argument("--checkpoint-dir",default="checkpoints/stage1")
    p.add_argument("--epochs",type=int,default=10); p.add_argument("--batch-size",type=int,default=8)
    p.add_argument("--lr",type=float,default=2e-4); p.add_argument("--cpu",action="store_true")
    a=p.parse_args()
    if a.epochs<1 or a.batch_size<2: p.error("epochs must be positive and batch-size at least 2")
    train(a)
