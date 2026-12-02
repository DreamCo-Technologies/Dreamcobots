"""Conditional flow acoustic model and compact neural vocoder prototype."""
import math
import hashlib
from pathlib import Path
from typing import Mapping
import torch
import torch.nn as nn
import torch.nn.functional as F


class SinusoidalTimeEmb(nn.Module):
    def __init__(self,dim): super().__init__(); self.dim=dim
    def forward(self,t):
        half=self.dim//2
        freq=torch.exp(-math.log(10000)*torch.arange(half,device=t.device,dtype=t.dtype)/max(half,1))
        return torch.cat([torch.sin(t[:,None]*freq),torch.cos(t[:,None]*freq)],dim=-1)


class FlowBlock(nn.Module):
    def __init__(self,dim):
        super().__init__()
        self.n1=nn.LayerNorm(dim); self.attn=nn.MultiheadAttention(dim,4,batch_first=True)
        self.n2=nn.LayerNorm(dim); self.mod=nn.Linear(dim,dim*2)
        self.ff=nn.Sequential(nn.Linear(dim,dim*4),nn.GELU(),nn.Linear(dim*4,dim))
    def forward(self,x,cond):
        scale,shift=self.mod(cond).chunk(2,-1)
        h=self.n1(x)*(1+scale[:,None])+shift[:,None]
        y,_=self.attn(h,h,h,need_weights=False)
        x=x+y
        return x+self.ff(self.n2(x))


class VoiceFlowAcousticModel(nn.Module):
    def __init__(self,vocab_size=256,n_mels=80,hidden_dim=256,speaker_dim=256):
        super().__init__()
        self.n_mels=n_mels
        self.text=nn.Embedding(vocab_size,hidden_dim)
        self.pitch=nn.Linear(1,hidden_dim)
        self.time=SinusoidalTimeEmb(hidden_dim)
        self.cond=nn.Sequential(nn.Linear(hidden_dim+speaker_dim,hidden_dim),nn.SiLU(),nn.Linear(hidden_dim,hidden_dim))
        self.in_proj=nn.Linear(n_mels+hidden_dim,hidden_dim)
        self.blocks=nn.ModuleList([FlowBlock(hidden_dim) for _ in range(4)])
        self.out=nn.Linear(hidden_dim,n_mels)
        self._verified_checkpoint_sha256 = None
    def forward(self,x_t,t,tokens,speaker_emb,f0):
        length=x_t.size(1)
        text=F.interpolate(self.text(tokens).transpose(1,2),size=length,mode="linear",align_corners=False).transpose(1,2)
        pitch=self.pitch(f0.unsqueeze(-1))
        cond=self.cond(torch.cat([self.time(t),speaker_emb],dim=-1))
        h=self.in_proj(torch.cat([x_t,text+pitch],dim=-1))
        for block in self.blocks: h=block(h,cond)
        return self.out(h)
    def load_verified_checkpoint(self, path, expected_sha256: str) -> str:
        """Load this acoustic model from a hash-verified Stage 1 checkpoint."""
        checkpoint = Path(path)
        if not checkpoint.is_file():
            raise FileNotFoundError(checkpoint)
        digest = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
        if digest.lower() != expected_sha256.lower():
            raise ValueError("checkpoint_sha256_mismatch")
        payload = torch.load(checkpoint, map_location="cpu", weights_only=True)
        state = payload.get("acoustic_model", payload.get("state_dict", payload)) if isinstance(payload, Mapping) else payload
        if not isinstance(state, Mapping):
            raise ValueError("checkpoint_must_contain_a_state_dict")
        self.load_state_dict(state, strict=True)
        self._verified_checkpoint_sha256 = digest
        return digest

    @torch.no_grad()
    def synthesize_mel(self, text_tokens, speaker_emb, f0_contour, steps: int = 12):
        """Run flow integration only with trained, hash-verified acoustic weights."""
        if self._verified_checkpoint_sha256 is None:
            raise RuntimeError("voice_synthesis_blocked: load a trained, hash-verified Stage 1 checkpoint first")
        if text_tokens.ndim != 2 or text_tokens.size(1) < 1:
            raise ValueError("text_tokens must have shape (batch, token_count)")
        if speaker_emb.ndim != 2 or speaker_emb.size(0) != text_tokens.size(0):
            raise ValueError("speaker_emb batch must match text_tokens")
        if f0_contour.ndim != 2 or f0_contour.size(0) != text_tokens.size(0):
            raise ValueError("f0_contour must have shape (batch, frames)")
        if steps < 1:
            raise ValueError("steps must be positive")
        batch, frames = f0_contour.shape
        x = torch.randn(batch, frames, self.n_mels, device=f0_contour.device, dtype=f0_contour.dtype)
        dt = 1.0 / steps
        for index in range(steps):
            t = torch.full((batch,), index * dt, device=x.device, dtype=x.dtype)
            x = x + self.forward(x, t, text_tokens, speaker_emb, f0_contour) * dt
        return x

    def compute_cfm_loss(self,target_mel,tokens,speaker_emb,f0):
        b=target_mel.size(0); t=torch.rand(b,device=target_mel.device); noise=torch.randn_like(target_mel)
        tv=t[:,None,None]; xt=(1-tv)*noise+tv*target_mel
        return F.mse_loss(self(xt,t,tokens,speaker_emb,f0),target_mel-noise)


class NeuralHiFiVocoder(nn.Module):
    """A compact waveform decoder prototype, not a faithful production HiFi-GAN reproduction."""
    def __init__(self,n_mels=80,hop_length=256):
        super().__init__()
        self.hop_length=hop_length
        self.net=nn.Sequential(nn.Conv1d(n_mels,256,7,padding=3),nn.LeakyReLU(.1),
            nn.ConvTranspose1d(256,128,16,8,4),nn.LeakyReLU(.1),
            nn.ConvTranspose1d(128,64,16,8,4),nn.LeakyReLU(.1),
            nn.ConvTranspose1d(64,32,8,2,3),nn.LeakyReLU(.1),
            nn.ConvTranspose1d(32,1,4,2,1),nn.Tanh())
    def forward(self,mel):
        return self.net(mel.transpose(1,2)).squeeze(1)
