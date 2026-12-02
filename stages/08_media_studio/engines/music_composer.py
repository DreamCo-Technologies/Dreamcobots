"""Local PyTorch music-model scaffold for DreamCo Media Studio.

This predicts mel-space flow velocities and an F0 guide. It is NOT a trained music
generator, waveform synthesizer, or proof of song quality. Composition is disabled
until a checkpoint is loaded and hash-verified.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Mapping

import torch
import torch.nn as nn
import torch.nn.functional as F

GENRE_MAP = {
    "hiphop": 0, "rock": 1, "pop": 2, "rnb": 3, "country": 4,
    "edm": 5, "orchestral": 6, "jazz": 7, "jingle": 8, "metal": 9,
}


class MusicBlock1D(nn.Module):
    """Dilated residual convolution and self-attention block."""

    def __init__(self, channels: int, cond_dim: int, dilation: int = 1):
        super().__init__()
        if channels % 8 or channels % 4:
            raise ValueError("channels must be divisible by 8 and 4")
        self.norm1 = nn.GroupNorm(8, channels)
        self.conv1 = nn.Conv1d(channels, channels, 3, padding=dilation, dilation=dilation)
        self.cond_proj = nn.Linear(cond_dim, channels * 2)
        self.norm2 = nn.GroupNorm(8, channels)
        self.attn = nn.MultiheadAttention(channels, 4, batch_first=True)
        self.conv2 = nn.Conv1d(channels, channels, 3, padding=1)

    def forward(self, x: torch.Tensor, cond: torch.Tensor) -> torch.Tensor:
        scale, shift = self.cond_proj(cond).unsqueeze(-1).chunk(2, dim=1)
        h = self.conv1(F.silu(self.norm1(x) * (1.0 + scale) + shift))
        h_t = self.norm2(h).transpose(1, 2)
        attended, _ = self.attn(h_t, h_t, h_t, need_weights=False)
        return x + self.conv2(F.silu(h + attended.transpose(1, 2)))


class MultiGenreMusicComposer(nn.Module):
    """A trainable mel/F0 prediction network; not a complete audio codec or renderer."""

    def __init__(self, n_mels: int = 80, hidden_dim: int = 256, vocab_size: int = 256):
        super().__init__()
        if n_mels < 1 or hidden_dim < 32 or hidden_dim % 8:
            raise ValueError("invalid model dimensions")
        self.n_mels = n_mels
        self.vocab_size = vocab_size
        self.genre_emb = nn.Embedding(len(GENRE_MAP), hidden_dim)
        self.bpm_mlp = nn.Sequential(nn.Linear(1, hidden_dim), nn.SiLU(), nn.Linear(hidden_dim, hidden_dim))
        self.time_mlp = nn.Sequential(nn.Linear(1, hidden_dim), nn.SiLU(), nn.Linear(hidden_dim, hidden_dim))
        self.lyric_emb = nn.Embedding(vocab_size, hidden_dim)
        self.cond_fuse = nn.Sequential(nn.Linear(hidden_dim * 3, hidden_dim), nn.SiLU(),
                                       nn.Linear(hidden_dim, hidden_dim))
        self.in_conv = nn.Conv1d(n_mels + hidden_dim, hidden_dim, 5, padding=2)
        self.blocks = nn.ModuleList([
            MusicBlock1D(hidden_dim, hidden_dim, 1),
            MusicBlock1D(hidden_dim, hidden_dim, 2),
            MusicBlock1D(hidden_dim, hidden_dim, 4),
            MusicBlock1D(hidden_dim, hidden_dim, 1),
        ])
        self.inst_head = nn.Conv1d(hidden_dim, n_mels, 3, padding=1)
        self.f0_head = nn.Sequential(nn.Conv1d(hidden_dim, 64, 3, padding=1),
                                     nn.SiLU(), nn.Conv1d(64, 1, 1), nn.Softplus())
        self._verified_checkpoint_sha256: str | None = None

    def forward(self, x_t: torch.Tensor, t: torch.Tensor, genre_ids: torch.Tensor,
                bpm: torch.Tensor, lyric_tokens: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        if x_t.ndim != 3 or x_t.shape[-1] != self.n_mels:
            raise ValueError("x_t must have shape (batch, frames, n_mels)")
        batch, frames, _ = x_t.shape
        if lyric_tokens.ndim != 2 or lyric_tokens.shape[0] != batch:
            raise ValueError("lyric_tokens must have shape (batch, token_count)")
        if t.shape != (batch,) or bpm.shape != (batch,) or genre_ids.shape != (batch,):
            raise ValueError("time, bpm, and genre_ids must each have shape (batch,)")
        if torch.any(lyric_tokens < 0) or torch.any(lyric_tokens >= self.vocab_size):
            raise ValueError("lyric token outside configured vocabulary")
        if torch.any(bpm <= 0):
            raise ValueError("BPM must be positive")
        cond = self.cond_fuse(torch.cat([
            self.genre_emb(genre_ids),
            self.bpm_mlp((bpm / 120.0).unsqueeze(-1)),
            self.time_mlp(t.unsqueeze(-1)),
        ], dim=-1))
        aligned = F.interpolate(self.lyric_emb(lyric_tokens).transpose(1, 2),
                                size=frames, mode="nearest")
        h = self.in_conv(torch.cat([x_t.transpose(1, 2), aligned], dim=1))
        for block in self.blocks:
            h = block(h, cond)
        mel_velocity = self.inst_head(h).transpose(1, 2)
        guide_f0 = self.f0_head(h).squeeze(1) + 110.0
        return mel_velocity, guide_f0

    def load_verified_checkpoint(self, path: str | Path, expected_sha256: str) -> str:
        """Load a weights-only checkpoint after verifying the exact file hash."""
        checkpoint = Path(path)
        if not checkpoint.is_file():
            raise FileNotFoundError(checkpoint)
        digest = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
        if digest.lower() != expected_sha256.lower():
            raise ValueError("checkpoint_sha256_mismatch")
        payload = torch.load(checkpoint, map_location="cpu", weights_only=True)
        state = payload.get("state_dict", payload) if isinstance(payload, Mapping) else payload
        if not isinstance(state, Mapping):
            raise ValueError("checkpoint_must_contain_a_state_dict")
        self.load_state_dict(state, strict=True)
        self._verified_checkpoint_sha256 = digest
        return digest

    @torch.no_grad()
    def compose_track(self, genre: str, bpm: float, lyric_tokens: torch.Tensor,
                      mel_frames: int = 320, steps: int = 16) -> tuple[torch.Tensor, torch.Tensor]:
        """Predict mel/F0 tensors. Requires trained, hash-verified weights."""
        if self._verified_checkpoint_sha256 is None:
            raise RuntimeError("composition_blocked: load a trained, hash-verified checkpoint first")
        genre_key = genre.strip().lower()
        if genre_key not in GENRE_MAP:
            raise ValueError(f"unsupported_genre:{genre_key}")
        if not isinstance(bpm, (int, float)) or bpm <= 0:
            raise ValueError("bpm_must_be_positive")
        if mel_frames < 1 or steps < 1:
            raise ValueError("mel_frames_and_steps_must_be_positive")
        if lyric_tokens.ndim != 2 or lyric_tokens.shape[1] < 1:
            raise ValueError("lyric_tokens_must_be_nonempty_2d")
        device = lyric_tokens.device
        batch = lyric_tokens.size(0)
        genre_ids = torch.full((batch,), GENRE_MAP[genre_key], dtype=torch.long, device=device)
        bpm_tensor = torch.full((batch,), float(bpm), dtype=torch.float32, device=device)
        x = torch.randn((batch, mel_frames, self.n_mels), device=device)
        dt = 1.0 / steps
        f0 = torch.zeros((batch, mel_frames), device=device)
        for index in range(steps):
            t = torch.full((batch,), index * dt, dtype=torch.float32, device=device)
            velocity, f0 = self.forward(x, t, genre_ids, bpm_tensor, lyric_tokens)
            x = x + velocity * dt
        return x, f0
