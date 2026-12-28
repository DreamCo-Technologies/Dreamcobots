"""Strict SHA-256 and tensor-schema verification for local checkpoints."""
from __future__ import annotations
import hashlib
from pathlib import Path
from typing import Mapping
import torch
from torch import nn

class CheckpointVerificationError(RuntimeError):
    pass

def sha256_file(path: str | Path) -> str:
    digest=hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""): digest.update(chunk)
    return digest.hexdigest()

def load_verified_checkpoint(module: nn.Module, checkpoint_path: str | Path, expected_sha256: str, *, state_key: str | None=None) -> dict[str,object]:
    """Load only after byte hash, exact key set, tensor shape, and finite-value checks.

    The expected hash must come from a separately trusted manifest, not the checkpoint.
    """
    path=Path(checkpoint_path)
    if not path.is_file() or path.is_symlink(): raise CheckpointVerificationError("checkpoint_must_be_regular_file")
    if len(expected_sha256)!=64:
        raise CheckpointVerificationError("expected_sha256_must_be_64_hex_characters")
    try: int(expected_sha256,16)
    except ValueError as exc: raise CheckpointVerificationError("expected_sha256_is_not_hex") from exc
    actual=sha256_file(path)
    if actual.lower()!=expected_sha256.lower(): raise CheckpointVerificationError("checkpoint_sha256_mismatch")
    try: payload=torch.load(path,map_location="cpu",weights_only=True)
    except Exception as exc: raise CheckpointVerificationError("weights_only_load_failed") from exc
    if state_key is not None:
        if not isinstance(payload,Mapping) or state_key not in payload: raise CheckpointVerificationError(f"missing_state_key:{state_key}")
        state=payload[state_key]
    else: state=payload.get("state_dict",payload) if isinstance(payload,Mapping) else payload
    if not isinstance(state,Mapping) or not state: raise CheckpointVerificationError("state_dict_missing_or_empty")
    current=module.state_dict()
    if set(state)!=set(current):
        raise CheckpointVerificationError(f"checkpoint_keys_mismatch:missing={sorted(set(current)-set(state))[:8]}:unexpected={sorted(set(state)-set(current))[:8]}")
    for key,target in current.items():
        value=state[key]
        if not isinstance(value,torch.Tensor) or value.shape!=target.shape: raise CheckpointVerificationError(f"checkpoint_tensor_shape_mismatch:{key}")
        if not torch.isfinite(value).all(): raise CheckpointVerificationError(f"checkpoint_non_finite_tensor:{key}")
    module.load_state_dict(state,strict=True); module.eval()
    if hasattr(module,"_verified_checkpoint_sha256"):
        module._verified_checkpoint_sha256=actual
    return {"status":"loaded_verified","sha256":actual,"path":str(path.resolve())}
