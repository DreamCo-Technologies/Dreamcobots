"""Audio-conditioned face-frame reconstruction network (untrained architecture)."""
import torch
import torch.nn as nn


class AudioLipSyncNet(nn.Module):
    def __init__(self,n_mels=80):
        super().__init__()
        self.audio_enc=nn.Sequential(nn.Conv1d(n_mels,128,3,padding=1),nn.SiLU(),
            nn.AdaptiveAvgPool1d(1),nn.Flatten(),nn.Linear(128,256),nn.SiLU())
        self.enc1=nn.Sequential(nn.Conv2d(6,64,4,2,1),nn.SiLU())
        self.enc2=nn.Sequential(nn.Conv2d(64,128,4,2,1),nn.SiLU())
        self.enc3=nn.Sequential(nn.Conv2d(128,256,4,2,1),nn.SiLU())
        self.dec3=nn.Sequential(nn.ConvTranspose2d(512,128,4,2,1),nn.SiLU())
        self.dec2=nn.Sequential(nn.ConvTranspose2d(256,64,4,2,1),nn.SiLU())
        self.dec1=nn.Sequential(nn.ConvTranspose2d(128,3,4,2,1),nn.Tanh())

    def forward(self,reference_face,masked_face,mel_window):
        if reference_face.shape != masked_face.shape or reference_face.size(1)!=3:
            raise ValueError("reference and masked face must have matching (B,3,H,W) shapes")
        if reference_face.shape[-2:] != (128,128):
            raise ValueError("face crops must be 128x128")
        if mel_window.ndim!=3: raise ValueError("mel_window must have shape (B,n_mels,T)")
        e1=self.enc1(torch.cat([reference_face,masked_face],dim=1))
        e2=self.enc2(e1); e3=self.enc3(e2)
        audio=self.audio_enc(mel_window)[:,:,None,None].expand(-1,-1,e3.size(2),e3.size(3))
        d3=self.dec3(torch.cat([e3,audio],dim=1))
        d2=self.dec2(torch.cat([d3,e2],dim=1))
        return self.dec1(torch.cat([d2,e1],dim=1))
