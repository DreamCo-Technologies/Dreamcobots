"""Trainable mel-space/F0 composer prototype; not a waveform synthesizer."""
from __future__ import annotations
import torch
import torch.nn as nn
import torch.nn.functional as F

GENRE_MAP={"hiphop":0,"rock":1,"pop":2,"rnb":3,"country":4,"edm":5,"orchestral":6,"jazz":7,"jingle":8,"metal":9}
GENRE_ALIASES={"hip_hop":"hiphop","trap":"hiphop","r_b":"rnb","commercial_jingle":"jingle","film_score":"orchestral","cinematic":"orchestral","electronic":"edm"}

class MusicBlock1D(nn.Module):
    def __init__(self,channels,cond_dim,dilation=1):
        super().__init__()
        if channels%8: raise ValueError("channels must be divisible by 8")
        self.norm=nn.GroupNorm(8,channels)
        self.conv=nn.Conv1d(channels,channels,3,padding=dilation,dilation=dilation)
        self.mod=nn.Linear(cond_dim,channels*2)
        self.attn=nn.MultiheadAttention(channels,4,batch_first=True)
        self.out=nn.Conv1d(channels,channels,3,padding=1)
    def forward(self,x,cond):
        scale,shift=self.mod(cond).unsqueeze(-1).chunk(2,dim=1)
        h=self.conv(F.silu(self.norm(x)*(1+scale)+shift))
        a,_=self.attn(h.transpose(1,2),h.transpose(1,2),h.transpose(1,2),need_weights=False)
        return x+self.out(F.silu(h+a.transpose(1,2)))

class MultiGenreMusicComposer(nn.Module):
    """Predicts mel velocities and a pitch guide; no audio codec/vocoder included."""
    def __init__(self,n_mels=80,hidden_dim=128,vocab_size=256):
        super().__init__()
        if n_mels<1 or hidden_dim<32 or hidden_dim%8: raise ValueError("invalid model dimensions")
        self.n_mels=n_mels; self.vocab_size=vocab_size
        self.genre=nn.Embedding(len(GENRE_MAP),hidden_dim)
        self.bpm=nn.Sequential(nn.Linear(1,hidden_dim),nn.SiLU(),nn.Linear(hidden_dim,hidden_dim))
        self.time=nn.Sequential(nn.Linear(1,hidden_dim),nn.SiLU(),nn.Linear(hidden_dim,hidden_dim))
        self.lyrics=nn.Embedding(vocab_size,hidden_dim)
        self.fuse=nn.Sequential(nn.Linear(hidden_dim*3,hidden_dim),nn.SiLU(),nn.Linear(hidden_dim,hidden_dim))
        self.input=nn.Conv1d(n_mels+hidden_dim,hidden_dim,5,padding=2)
        self.blocks=nn.ModuleList([MusicBlock1D(hidden_dim,hidden_dim,d) for d in (1,2,4,1)])
        self.mel_head=nn.Conv1d(hidden_dim,n_mels,3,padding=1)
        self.f0_head=nn.Sequential(nn.Conv1d(hidden_dim,64,3,padding=1),nn.SiLU(),nn.Conv1d(64,1,1),nn.Softplus())
    def forward(self,x_t,t,genre_ids,bpm,lyric_tokens):
        if x_t.ndim!=3 or x_t.size(-1)!=self.n_mels: raise ValueError("x_t must be (B,T,n_mels)")
        b,frames,_=x_t.shape
        if lyric_tokens.ndim!=2 or lyric_tokens.size(0)!=b: raise ValueError("lyric_tokens must be (B,L)")
        if t.shape!=(b,) or bpm.shape!=(b,) or genre_ids.shape!=(b,): raise ValueError("condition shapes must be (B,)")
        if torch.any(lyric_tokens<0) or torch.any(lyric_tokens>=self.vocab_size): raise ValueError("lyric token outside vocabulary")
        if torch.any(genre_ids<0) or torch.any(genre_ids>=len(GENRE_MAP)) or torch.any(bpm<=0): raise ValueError("invalid genre or BPM")
        cond=self.fuse(torch.cat([self.genre(genre_ids),self.bpm((bpm/120).unsqueeze(-1)),self.time(t.unsqueeze(-1))],-1))
        lyrics=F.interpolate(self.lyrics(lyric_tokens).transpose(1,2),size=frames,mode="nearest")
        h=self.input(torch.cat([x_t.transpose(1,2),lyrics],1))
        for block in self.blocks: h=block(h,cond)
        return self.mel_head(h).transpose(1,2),self.f0_head(h).squeeze(1)+110.0
