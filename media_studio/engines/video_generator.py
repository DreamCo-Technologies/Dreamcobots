"""Factorized spatio-temporal latent video network (untrained architecture)."""
import torch
import torch.nn as nn
import torch.nn.functional as F


class SpatioTemporalVideoDiT(nn.Module):
    def __init__(self, latent_dim=4, num_frames=16, dim=256, heads=4):
        super().__init__()
        if dim % heads: raise ValueError("dim must be divisible by attention heads")
        self.num_frames=num_frames
        self.in_conv=nn.Conv3d(latent_dim*2,dim,(1,3,3),padding=(0,1,1))
        self.spatial_attn=nn.MultiheadAttention(dim,heads,batch_first=True)
        self.temporal_attn=nn.MultiheadAttention(dim,heads,batch_first=True)
        self.time_proj=nn.Linear(1,dim)
        self.norm=nn.LayerNorm(dim)
        self.out_conv=nn.Conv3d(dim,latent_dim,(1,3,3),padding=(0,1,1))

    def forward(self,v_t,t,keyframe_z):
        b,frames,c,h,w=v_t.shape
        if frames != self.num_frames: raise ValueError("input frame count differs from configured num_frames")
        if keyframe_z.shape != (b,c,h,w): raise ValueError("keyframe latent shape mismatch")
        anchor=keyframe_z[:,None].expand(-1,frames,-1,-1,-1)
        x=torch.cat([v_t,anchor],dim=2).permute(0,2,1,3,4)
        x=F.silu(self.in_conv(x))
        x=x+self.time_proj(t.reshape(-1,1))[:,:,None,None,None]
        d=x.size(1)
        spatial=x.permute(0,2,3,4,1).reshape(b*frames,h*w,d)
        spatial,_=self.spatial_attn(spatial,spatial,spatial,need_weights=False)
        x=spatial.reshape(b,frames,h,w,d).permute(0,4,1,2,3)
        temporal=x.permute(0,3,4,2,1).reshape(b*h*w,frames,d)
        temporal,_=self.temporal_attn(temporal,temporal,temporal,need_weights=False)
        x=temporal.reshape(b,h,w,frames,d).permute(0,4,3,1,2)
        return self.out_conv(x).permute(0,2,1,3,4)

    @torch.no_grad()
    def generate_clip(self,keyframe_z,steps=12):
        if steps<1: raise ValueError("steps must be positive")
        b,c,h,w=keyframe_z.shape
        video=torch.randn(b,self.num_frames,c,h,w,device=keyframe_z.device)
        for i in range(steps):
            t=torch.full((b,),i/steps,device=keyframe_z.device)
            video=video+self.forward(video,t,keyframe_z)/steps
        video[:,0]=keyframe_z
        return video
