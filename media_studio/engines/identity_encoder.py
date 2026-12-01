"""Compact identity encoders; random initialization is not a usable identity model."""
import torch
import torch.nn as nn
import torch.nn.functional as F
import torchaudio


class Residual2D(nn.Module):
    def __init__(self,cin,cout,stride=1):
        super().__init__()
        self.conv1=nn.Conv2d(cin,cout,3,stride,1,bias=False); self.bn1=nn.BatchNorm2d(cout)
        self.conv2=nn.Conv2d(cout,cout,3,1,1,bias=False); self.bn2=nn.BatchNorm2d(cout)
        self.skip=nn.Identity() if cin==cout and stride==1 else nn.Sequential(nn.Conv2d(cin,cout,1,stride,bias=False),nn.BatchNorm2d(cout))
    def forward(self,x):
        y=F.silu(self.bn1(self.conv1(x))); y=self.bn2(self.conv2(y))
        return F.silu(y+self.skip(x))


class FaceIdentityEncoder(nn.Module):
    def __init__(self,emb_dim=512):
        super().__init__()
        self.net=nn.Sequential(nn.Conv2d(3,64,3,padding=1),nn.BatchNorm2d(64),nn.SiLU(),
            Residual2D(64,64,2),Residual2D(64,128,2),Residual2D(128,256,2),Residual2D(256,512,2),
            nn.AdaptiveAvgPool2d(1),nn.Flatten(),nn.Linear(512,emb_dim),nn.BatchNorm1d(emb_dim))
    def forward(self,image):
        if image.ndim!=4 or image.size(1)!=3: raise ValueError("image must be (B,3,H,W)")
        return F.normalize(self.net(image),dim=-1)


class ArcFaceMarginHead(nn.Module):
    def __init__(self,emb_dim,num_classes,scale=30.0,margin=.5):
        super().__init__(); self.weight=nn.Parameter(torch.empty(num_classes,emb_dim))
        nn.init.xavier_uniform_(self.weight); self.scale=scale; self.margin=margin
    def forward(self,emb,labels):
        cosine=F.linear(F.normalize(emb),F.normalize(self.weight)).clamp(-1+1e-6,1-1e-6)
        sine=torch.sqrt((1-cosine.square()).clamp_min(1e-6))
        phi=cosine*torch.cos(torch.tensor(self.margin,device=emb.device))-sine*torch.sin(torch.tensor(self.margin,device=emb.device))
        onehot=F.one_hot(labels,num_classes=self.weight.size(0)).to(cosine.dtype)
        return self.scale*(onehot*phi+(1-onehot)*cosine)


class SpeakerTimbreEncoder(nn.Module):
    def __init__(self,sample_rate=24000,n_mels=80,emb_dim=256):
        super().__init__()
        self.mel=torchaudio.transforms.MelSpectrogram(sample_rate=sample_rate,n_fft=1024,hop_length=256,n_mels=n_mels)
        self.layers=nn.ModuleList([nn.Sequential(nn.Conv1d(n_mels,256,5,padding=2),nn.BatchNorm1d(256),nn.SiLU()),
            nn.Sequential(nn.Conv1d(256,256,3,padding=2,dilation=2),nn.BatchNorm1d(256),nn.SiLU()),
            nn.Sequential(nn.Conv1d(256,256,3,padding=3,dilation=3),nn.BatchNorm1d(256),nn.SiLU())])
        self.attn=nn.Conv1d(768,1,1); self.proj=nn.Linear(1536,emb_dim)
    def forward(self,waveform):
        if waveform.ndim!=2: raise ValueError("waveform must have shape (B,T)")
        x=torch.log(self.mel(waveform).clamp_min(1e-5))
        a=self.layers[0](x); b=self.layers[1](a); c=self.layers[2](b)
        h=torch.cat([a,b,c],1); weights=torch.softmax(self.attn(h),dim=-1)
        mean=(h*weights).sum(-1); std=(((h-mean.unsqueeze(-1)).square()*weights).sum(-1).clamp_min(1e-5)).sqrt()
        return F.normalize(self.proj(torch.cat([mean,std],-1)),dim=-1)
