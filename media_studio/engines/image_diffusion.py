"""Research-stage latent image VAE and multi-subject diffusion transformer."""
import math
import torch
import torch.nn as nn
import torch.nn.functional as F


class ImageLatentVAE(nn.Module):
    def __init__(self, latent_dim: int = 4):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Conv2d(3,64,4,2,1), nn.SiLU(), nn.Conv2d(64,128,4,2,1), nn.SiLU(),
            nn.Conv2d(128,256,4,2,1), nn.SiLU(), nn.Conv2d(256,latent_dim*2,3,padding=1))
        self.decoder = nn.Sequential(
            nn.Conv2d(latent_dim,256,3,padding=1), nn.SiLU(),
            nn.ConvTranspose2d(256,128,4,2,1), nn.SiLU(),
            nn.ConvTranspose2d(128,64,4,2,1), nn.SiLU(),
            nn.ConvTranspose2d(64,3,4,2,1), nn.Tanh())

    def encode(self, image):
        mean, logvar = self.encoder(image).chunk(2, dim=1)
        return mean + torch.exp(0.5 * logvar.clamp(-10, 2)) * torch.randn_like(mean)

    def decode(self, latent):
        return self.decoder(latent)


class DiTBlock(nn.Module):
    def __init__(self, dim: int, heads: int = 6):
        super().__init__()
        self.norm1 = nn.LayerNorm(dim)
        self.self_attn = nn.MultiheadAttention(dim, heads, batch_first=True)
        self.norm2 = nn.LayerNorm(dim)
        self.cross_attn = nn.MultiheadAttention(dim, heads, batch_first=True)
        self.norm3 = nn.LayerNorm(dim)
        self.ffn = nn.Sequential(nn.Linear(dim, dim*4), nn.GELU(), nn.Linear(dim*4, dim))
        self.mod = nn.Sequential(nn.SiLU(), nn.Linear(dim, dim*6))

    def forward(self, x, t_emb, context, context_mask=None):
        s1,b1,g1,s2,b2,g2 = self.mod(t_emb).chunk(6, dim=-1)
        h = self.norm1(x) * (1+s1[:,None]) + b1[:,None]
        y,_ = self.self_attn(h,h,h,need_weights=False)
        x = x + torch.tanh(g1[:,None]) * y
        y,_ = self.cross_attn(self.norm2(x),context,context,key_padding_mask=context_mask,need_weights=False)
        x = x + y
        h = self.norm3(x) * (1+s2[:,None]) + b2[:,None]
        return x + torch.tanh(g2[:,None]) * self.ffn(h)


class MultiSubjectImageDiT(nn.Module):
    def __init__(self, latent_dim=4, patch_size=2, dim=384, depth=6, vocab_size=512, max_tokens=1024):
        super().__init__()
        if dim % 6:
            raise ValueError("dim must be divisible by six attention heads")
        self.latent_dim, self.patch_size = latent_dim, patch_size
        patch_flat = latent_dim * patch_size * patch_size
        self.patch_embed = nn.Linear(patch_flat, dim)
        self.text_embed = nn.Embedding(vocab_size, dim)
        self.face_proj = nn.Linear(512, dim)
        self.time_mlp = nn.Sequential(nn.Linear(1,dim),nn.SiLU(),nn.Linear(dim,dim))
        self.blocks = nn.ModuleList([DiTBlock(dim,6) for _ in range(depth)])
        self.out_proj = nn.Linear(dim, patch_flat)
        self.max_tokens = max_tokens

    def patchify(self,z):
        b,c,h,w=z.shape; p=self.patch_size
        if h%p or w%p: raise ValueError("latent height and width must be divisible by patch_size")
        z=z.reshape(b,c,h//p,p,w//p,p).permute(0,2,4,1,3,5)
        return z.reshape(b,(h//p)*(w//p),c*p*p)

    def unpatchify(self,tokens,h,w):
        b,_,_=tokens.shape; p=self.patch_size; gh,gw=h//p,w//p
        z=tokens.reshape(b,gh,gw,self.latent_dim,p,p).permute(0,3,1,4,2,5)
        return z.reshape(b,self.latent_dim,h,w)

    def forward(self,z_t,t,prompt_tokens,cast_face_embs,context_mask=None):
        x=self.patch_embed(self.patchify(z_t))
        if x.size(1)>self.max_tokens: raise ValueError("latent resolution exceeds configured max_tokens")
        text=self.text_embed(prompt_tokens)
        faces=self.face_proj(cast_face_embs)
        context=torch.cat([text,faces],dim=1)
        mask=None
        if context_mask is not None:
            face_mask=context_mask.bool()
            text_mask=torch.zeros(text.shape[:2],dtype=torch.bool,device=text.device)
            mask=torch.cat([text_mask,face_mask],dim=1)
        t_emb=self.time_mlp(t.reshape(-1,1))
        for block in self.blocks: x=block(x,t_emb,context,mask)
        return self.unpatchify(self.out_proj(x),z_t.size(2),z_t.size(3))

    @torch.no_grad()
    def generate_latent(self,prompt_tokens,cast_face_embs,steps=20,latent_size=32):
        if steps<1: raise ValueError("steps must be positive")
        b=prompt_tokens.size(0); device=prompt_tokens.device
        z=torch.randn(b,self.latent_dim,latent_size,latent_size,device=device)
        for i in range(steps):
            t=torch.full((b,),i/steps,device=device)
            z=z+self.forward(z,t,prompt_tokens,cast_face_embs)/steps
        return z
