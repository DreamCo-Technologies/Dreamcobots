"""Native PyTorch Llama-compatible scratch trainer.

This module is intentionally independent of Transformers, Datasets, TRL,
PEFT and huggingface_hub. It consumes only already-verified local manifests,
tokenizer artifacts and token shards supplied by train_weights.py.
"""

from __future__ import annotations

import copy
import hashlib
import importlib.metadata
import json
import math
import platform
import re
from pathlib import Path
from typing import Any

try:
    from .local_byte_tokenizer import LocalByteTokenizer
except ImportError:
    from local_byte_tokenizer import LocalByteTokenizer


def _torch_components():
    import torch
    import torch.nn.functional as F
    from torch import nn

    class RMSNorm(nn.Module):
        def __init__(self, width: int, eps: float = 1e-6):
            super().__init__()
            self.weight = nn.Parameter(torch.ones(width))
            self.eps = eps

        def forward(self, value):
            variance = value.float().pow(2).mean(dim=-1, keepdim=True)
            normalized = value * torch.rsqrt(variance + self.eps).to(value.dtype)
            return normalized * self.weight

    class Attention(nn.Module):
        def __init__(self, width: int, heads: int, theta: float = 10000.0):
            super().__init__()
            if width % heads:
                raise ValueError("hidden_size must be divisible by attention_heads")
            self.heads = heads
            self.head_dim = width // heads
            if self.head_dim % 2:
                raise ValueError("RoPE attention head dimension must be even")
            self.theta = theta
            self.q_proj = nn.Linear(width, width, bias=False)
            self.k_proj = nn.Linear(width, width, bias=False)
            self.v_proj = nn.Linear(width, width, bias=False)
            self.o_proj = nn.Linear(width, width, bias=False)

        def _rotate(self, value, positions):
            frequencies = torch.arange(
                0, self.head_dim, 2, device=value.device, dtype=torch.float32
            )
            inverse = 1.0 / (self.theta ** (frequencies / self.head_dim))
            angles = positions.float().unsqueeze(-1) * inverse.unsqueeze(0)
            cosine = angles.cos().to(value.dtype)[None, None, :, :]
            sine = angles.sin().to(value.dtype)[None, None, :, :]
            even, odd = value[..., 0::2], value[..., 1::2]
            rotated = torch.stack(
                (even * cosine - odd * sine, even * sine + odd * cosine), dim=-1
            )
            return rotated.flatten(-2)

        def forward(self, hidden):
            batch, length, width = hidden.shape
            shape = (batch, length, self.heads, self.head_dim)
            query = self.q_proj(hidden).view(shape).transpose(1, 2)
            key = self.k_proj(hidden).view(shape).transpose(1, 2)
            value = self.v_proj(hidden).view(shape).transpose(1, 2)
            positions = torch.arange(length, device=hidden.device)
            query = self._rotate(query, positions)
            key = self._rotate(key, positions)
            scores = torch.matmul(query, key.transpose(-2, -1)) / math.sqrt(
                self.head_dim
            )
            mask = torch.triu(
                torch.ones(length, length, device=hidden.device, dtype=torch.bool),
                diagonal=1,
            )
            scores = scores.masked_fill(mask, torch.finfo(scores.dtype).min)
            weights = torch.softmax(scores.float(), dim=-1).to(value.dtype)
            attended = (
                torch.matmul(weights, value)
                .transpose(1, 2)
                .contiguous()
                .view(batch, length, width)
            )
            return self.o_proj(attended)

    class MLP(nn.Module):
        def __init__(self, width: int, intermediate: int):
            super().__init__()
            self.gate_proj = nn.Linear(width, intermediate, bias=False)
            self.up_proj = nn.Linear(width, intermediate, bias=False)
            self.down_proj = nn.Linear(intermediate, width, bias=False)

        def forward(self, hidden):
            return self.down_proj(F.silu(self.gate_proj(hidden)) * self.up_proj(hidden))

    class DecoderLayer(nn.Module):
        def __init__(self, width: int, intermediate: int, heads: int, theta: float):
            super().__init__()
            self.input_layernorm = RMSNorm(width)
            self.self_attn = Attention(width, heads, theta)
            self.post_attention_layernorm = RMSNorm(width)
            self.mlp = MLP(width, intermediate)

        def forward(self, hidden):
            hidden = hidden + self.self_attn(self.input_layernorm(hidden))
            return hidden + self.mlp(self.post_attention_layernorm(hidden))

    class LocalCausalLM(nn.Module):
        def __init__(self, config: dict[str, Any]):
            super().__init__()
            self.config = dict(config)
            width = int(config["hidden_size"])
            vocab = int(config["vocab_size"])
            layers = int(config["num_hidden_layers"])
            intermediate = int(config["intermediate_size"])
            heads = int(config["num_attention_heads"])
            theta = float(config.get("rope_theta", 10000.0))
            self.embed_tokens = nn.Embedding(vocab, width)
            self.layers = nn.ModuleList(
                [DecoderLayer(width, intermediate, heads, theta) for _ in range(layers)]
            )
            self.norm = RMSNorm(width)

        def generate(
            self,
            input_ids,
            max_new_tokens: int,
            eos_token_id: int | None = None,
            do_sample: bool = False,
            temperature: float = 1.0,
            top_p: float = 1.0,
            num_return_sequences: int = 1,
        ):
            if max_new_tokens < 1 or max_new_tokens > 2048:
                raise ValueError("max_new_tokens must be between 1 and 2048")
            if num_return_sequences < 1 or num_return_sequences > 8:
                raise ValueError("num_return_sequences must be between 1 and 8")
            if not math.isfinite(temperature) or temperature <= 0 or not 0 < top_p <= 1:
                raise ValueError(
                    "temperature and top_p must be finite and within safe bounds"
                )
            self.eval()
            generated = input_ids.repeat_interleave(num_return_sequences, dim=0)
            finished = torch.zeros(
                generated.shape[0], dtype=torch.bool, device=generated.device
            )
            for _ in range(max_new_tokens):
                window = generated[:, -int(self.config["max_position_embeddings"]) :]
                logits = self(window)["logits"][:, -1, :]
                if do_sample:
                    logits = logits / temperature
                    if top_p < 1.0:
                        sorted_logits, sorted_indices = torch.sort(
                            logits, descending=True, dim=-1
                        )
                        cumulative = torch.softmax(
                            sorted_logits.float(), dim=-1
                        ).cumsum(dim=-1)
                        remove = cumulative > top_p
                        remove[..., 1:] = remove[..., :-1].clone()
                        remove[..., 0] = False
                        sorted_logits = sorted_logits.masked_fill(
                            remove, torch.finfo(sorted_logits.dtype).min
                        )
                        logits = torch.full_like(
                            logits, torch.finfo(logits.dtype).min
                        ).scatter(1, sorted_indices, sorted_logits)
                    probabilities = torch.softmax(logits.float(), dim=-1)
                    next_token = torch.multinomial(probabilities, num_samples=1)
                else:
                    next_token = logits.argmax(dim=-1, keepdim=True)
                if eos_token_id is not None:
                    eos_fill = torch.full_like(next_token, int(eos_token_id))
                    next_token = torch.where(
                        finished.unsqueeze(-1), eos_fill, next_token
                    )
                    finished = finished | (next_token.squeeze(-1) == int(eos_token_id))
                generated = torch.cat((generated, next_token), dim=1)
                if eos_token_id is not None and torch.all(finished):
                    break
            return generated

        def forward(self, input_ids, labels=None):
            if input_ids.shape[1] > int(self.config["max_position_embeddings"]):
                raise ValueError(
                    "sequence length exceeds the configured local context window"
                )
            hidden = self.embed_tokens(input_ids)
            for layer in self.layers:
                hidden = layer(hidden)
            hidden = self.norm(hidden)
            logits = F.linear(hidden, self.embed_tokens.weight)
            loss = None
            if labels is not None:
                loss = F.cross_entropy(
                    logits[:, :-1, :].contiguous().view(-1, logits.shape[-1]),
                    labels[:, 1:].contiguous().view(-1),
                    ignore_index=-100,
                )
            return {"logits": logits, "loss": loss}

    return torch, nn, F, LocalCausalLM


def local_model_config(
    recipe: dict[str, Any], tokenizer: LocalByteTokenizer
) -> dict[str, Any]:
    architecture = recipe.get("architecture", {})
    packing = recipe.get("packing", {})
    return {
        "model_type": "dreamco_local_llama",
        "vocab_size": len(tokenizer),
        "hidden_size": int(architecture.get("hidden_size", 512)),
        "intermediate_size": int(architecture.get("intermediate_size", 1376)),
        "num_hidden_layers": int(architecture.get("layers", 8)),
        "num_attention_heads": int(architecture.get("attention_heads", 8)),
        "max_position_embeddings": int(packing.get("sequence_length", 1024)),
        "rope_theta": float(architecture.get("rope_theta", 10000.0)),
        "tie_word_embeddings": True,
        "backend": "dreamco_native_torch",
        "huggingface_dependency": False,
        "network_access_policy": "requires_verified_isolated_namespace_for_optimizer_steps",
    }


def _packed_dataset(shard_paths: list[Path], sequence_length: int):
    import numpy as np

    torch, _, _, _ = _torch_components()
    from torch.utils.data import Dataset

    class PackedDataset(Dataset):
        def __init__(self):
            self.maps = [
                np.memmap(path, dtype=np.uint32, mode="r") for path in shard_paths
            ]
            self.lengths = [len(array) // sequence_length for array in self.maps]
            self.total = sum(self.lengths)
            if self.total < 1:
                raise ValueError("no complete local token sequences were found")

        def __len__(self):
            return self.total

        def __getitem__(self, index):
            for array, count in zip(self.maps, self.lengths):
                if index < count:
                    start = index * sequence_length
                    ids = torch.as_tensor(
                        array[start : start + sequence_length].astype("int64"),
                        dtype=torch.long,
                    )
                    return {"input_ids": ids, "labels": ids.clone()}
                index -= count
            raise IndexError(index)

    return PackedDataset()


def _sft_dataset(
    manifest: dict[str, Any],
    tokenizer: LocalByteTokenizer,
    max_length: int,
    division_id: str,
):
    torch, _, _, _ = _torch_components()
    from torch.utils.data import Dataset

    try:
        from .guardrails import iter_authorized_records
    except ImportError:
        from guardrails import iter_authorized_records

    role_tokens = {
        "system": "<|system|>",
        "user": "<|user|>",
        "assistant": "<|assistant|>",
        "tool": "<|tool_call|>",
    }
    rows = []
    for row in iter_authorized_records(
        manifest,
        categories={"study_guides", "verified_trajectories"},
        splits={"train"},
        division_id=division_id,
    ):
        if isinstance(row.get("messages"), list):
            messages = row["messages"]
        else:
            title = str(row.get("title") or "").strip()
            if not title:
                continue
            objectives = row.get("learning_objectives", [])
            if not isinstance(objectives, list):
                objectives = [str(objectives)]
            answer_parts = [
                (
                    "Learning objectives",
                    "\n".join(f"- {x}" for x in objectives if str(x).strip()),
                ),
                ("Core concepts", str(row.get("core_concepts") or "").strip()),
                ("Worked examples", str(row.get("worked_examples") or "").strip()),
                ("Common pitfalls", str(row.get("common_pitfalls") or "").strip()),
            ]
            answer = "\n\n".join(
                f"{heading}:\n{value}" for heading, value in answer_parts if value
            )
            if not answer:
                continue
            messages = [
                {
                    "role": "system",
                    "content": "Teach only from the supplied clean-room lesson; do not invent unsupported facts.",
                },
                {
                    "role": "user",
                    "content": f"Teach me {title}. Explain the objectives, concepts, examples and pitfalls.",
                },
                {"role": "assistant", "content": answer},
            ]
        ids, labels = [], []
        for message in messages:
            role = message.get("role")
            if role not in role_tokens:
                continue
            segment = (
                tokenizer.encode(role_tokens[role])
                + tokenizer.encode(str(message.get("content") or ""))
                + [tokenizer.eos_token_id]
            )
            ids.extend(segment)
            labels.extend(
                segment if role in {"assistant", "tool"} else [-100] * len(segment)
            )
        ids, labels = ids[:max_length], labels[:max_length]
        if any(item != -100 for item in labels):
            rows.append((ids, labels))

    class SFTDataset(Dataset):
        def __len__(self):
            return len(rows)

        def __getitem__(self, index):
            ids, labels = rows[index]
            return {
                "input_ids": torch.tensor(ids, dtype=torch.long),
                "labels": torch.tensor(labels, dtype=torch.long),
            }

    if not rows:
        raise ValueError("no authorized SFT rows with assistant targets")
    return SFTDataset()


def _dpo_pairs(
    manifest: dict[str, Any],
    tokenizer: LocalByteTokenizer,
    max_length: int,
    division_id: str,
):
    try:
        from .guardrails import iter_authorized_records
    except ImportError:
        from guardrails import iter_authorized_records
    pairs = []
    required = (
        "prompt",
        "chosen",
        "rejected",
        "sandbox_run_id",
        "rejected_sandbox_run_id",
        "grader_version",
        "test_suite_sha256",
        "rubric_sha256",
        "grader_attestation_sha256",
        "rejected_grader_attestation_sha256",
    )
    for row in iter_authorized_records(
        manifest,
        categories={"verified_preferences"},
        splits={"train"},
        division_id=division_id,
    ):
        if not all(
            isinstance(row.get(key), str) and row[key].strip() for key in required
        ):
            continue
        if (
            row.get("chosen_status") != "LAB_PASSED"
            or row.get("teach_back_verified") is not True
            or row.get("rejected_status") != "LAB_FAILED"
        ):
            continue
        digests = (
            "test_suite_sha256",
            "rubric_sha256",
            "grader_attestation_sha256",
            "rejected_grader_attestation_sha256",
        )
        if any(
            len(row[key]) != 64 or any(c not in "0123456789abcdef" for c in row[key])
            for key in digests
        ):
            continue
        prompt = tokenizer.encode(row["prompt"])[:max_length]
        chosen = tokenizer.encode(row["chosen"])[:max_length]
        rejected = tokenizer.encode(row["rejected"])[:max_length]
        if prompt and chosen and rejected:
            pairs.append((prompt + chosen, prompt + rejected, len(prompt)))
    if not pairs:
        raise ValueError(
            "DPO requires verified LAB_PASSED/teach-back versus LAB_FAILED preference pairs"
        )
    return pairs


def _collate(batch, pad_id: int):
    torch, _, F, _ = _torch_components()
    width = max(item["input_ids"].shape[0] for item in batch)
    ids, labels = [], []
    for item in batch:
        missing = width - item["input_ids"].shape[0]
        ids.append(F.pad(item["input_ids"], (0, missing), value=pad_id))
        labels.append(F.pad(item["labels"], (0, missing), value=-100))
    return {"input_ids": torch.stack(ids), "labels": torch.stack(labels)}


def _log_probability(model, sequences, prompt_lengths, device):
    torch, _, F, _ = _torch_components()
    maximum = max(len(row) for row in sequences)
    ids = torch.full((len(sequences), maximum), 0, dtype=torch.long, device=device)
    masks = torch.zeros((len(sequences), maximum - 1), dtype=torch.bool, device=device)
    for index, row in enumerate(sequences):
        ids[index, : len(row)] = torch.tensor(row, dtype=torch.long, device=device)
        masks[index, max(prompt_lengths[index] - 1, 0) : len(row) - 1] = True
    logits = model(ids)["logits"][:, :-1, :]
    targets = ids[:, 1:]
    token_logp = (
        F.log_softmax(logits.float(), dim=-1)
        .gather(-1, targets.unsqueeze(-1))
        .squeeze(-1)
    )
    return (token_logp * masks).sum(dim=-1)


def _write_status(
    output: Path,
    recipe: dict[str, Any],
    stage: str,
    status: str,
    step: int,
    maximum: int,
):
    payload = {
        "schema": "dreamco.foundry.training_progress.v1",
        "model_id": recipe.get("run_name"),
        "division_id": recipe.get("division_id"),
        "stage": stage,
        "status": status,
        "progress_percent": min(100, int(step / max(maximum, 1) * 100)),
        "global_step": step,
        "max_steps": maximum,
        "training_started": status in {"running", "saving_artifacts", "completed"},
        "weights_updated": step > 0,
        "independent_verification": "NOT_YET_ATTESTED",
        "backend": "dreamco_native_torch",
        "network_access": (
            "denied"
            if recipe.get("_network_isolation_verified") is True
            else "not_verified"
        ),
        "network_isolation_verified": recipe.get("_network_isolation_verified") is True,
    }
    output.mkdir(parents=True, exist_ok=True)
    temporary = output / "run-status.json.tmp"
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output / "run-status.json")


def _training_dataset_evidence(
    manifest: dict[str, Any],
    stages: list[str],
    checkpoint: Path | None,
    division_id: str | None = None,
):
    categories_by_stage = {
        "pretrain": {"study_guides", "verified_trajectories", "general_replay"},
        "sft": {"study_guides", "verified_trajectories"},
        "dpo": {"verified_preferences"},
    }
    categories = set().union(*(categories_by_stage[name] for name in stages))
    if division_id is not None and (
        not isinstance(division_id, str) or not division_id.strip()
    ):
        raise ValueError("division_id must be a non-empty string")
    entries = {
        row["dataset_id"]: {
            "dataset_id": row["dataset_id"],
            "division_id": row.get("division_id"),
            "category": row.get("category"),
            "license_tier": row.get("license_tier"),
            "policy_decision_id": row.get("policy_decision_id"),
            "sha256": str(row["sha256"]).lower(),
        }
        for row in manifest.get("datasets", [])
        if row.get("category") in categories
        and "train" in row.get("splits", [])
        and (division_id is None or row.get("division_id") == division_id)
    }
    if checkpoint is not None:
        previous_path = checkpoint / "checkpoint_manifest.json"
        if previous_path.is_file():
            previous = json.loads(previous_path.read_text(encoding="utf-8"))
            if division_id is not None and previous.get("division_id") != division_id:
                raise PermissionError(
                    "input checkpoint belongs to a different division"
                )
            previous_entries = previous.get("training_dataset_entries", [])
            if division_id is not None and any(
                row.get("division_id") != division_id for row in previous_entries
            ):
                raise PermissionError(
                    "input checkpoint dataset provenance contains another division"
                )
            previous_digest = hashlib.sha256(
                json.dumps(
                    previous_entries, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")
            ).hexdigest()
            if previous.get("training_dataset_sha256") != previous_digest:
                raise ValueError(
                    "input checkpoint training dataset provenance digest is invalid"
                )
            for row in previous_entries:
                existing = entries.get(row["dataset_id"])
                if existing and existing != row:
                    raise ValueError(
                        "training dataset identity, rights, or provenance changed between staged checkpoints"
                    )
                entries[row["dataset_id"]] = row
    ordered = [entries[key] for key in sorted(entries)]
    if not ordered:
        raise ValueError(
            "native scratch checkpoint requires signed training dataset provenance"
        )
    if any(
        len(row["sha256"]) != 64
        or any(char not in "0123456789abcdef" for char in row["sha256"])
        for row in ordered
    ):
        raise ValueError("training dataset provenance contains an invalid SHA-256")
    digest = hashlib.sha256(
        json.dumps(ordered, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return ordered, digest


def _checkpoint_bundle_digest(directory: Path) -> str:
    digest = hashlib.sha256()
    files = sorted(directory.glob("*.safetensors"), key=lambda item: item.name)
    if not files:
        raise FileNotFoundError("checkpoint contains no safetensors weights")
    for weight_file in files:
        digest.update(weight_file.name.encode("utf-8"))
        digest.update(b"\0")
        with weight_file.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        digest.update(b"\0")
    return digest.hexdigest()


def _tokenizer_artifact_digest(directory: Path) -> str:
    """Bind checkpoints to the complete tokenizer artifact, not vocabulary size alone."""
    names = {
        "tokenizer.json",
        "tokenizer_config.json",
        "special_tokens_map.json",
        "added_tokens.json",
        "vocab.json",
        "merges.txt",
        "tokenizer.model",
        "spiece.model",
        "foundry-tokenizer-manifest.json",
    }
    files = sorted(
        (
            item
            for item in directory.rglob("*")
            if item.is_file() and item.name in names
        ),
        key=lambda item: item.relative_to(directory).as_posix(),
    )
    if not files:
        raise ValueError("tokenizer directory has no recognized tokenizer artifacts")
    digest = hashlib.sha256()
    for item in files:
        digest.update(item.relative_to(directory).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(item.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _model_parameter_hashes(model: Any) -> dict[str, str]:
    """Hash each independently named parameter to count actual changed tensors."""
    result = {}
    for name, parameter in sorted(model.named_parameters()):
        value = parameter.detach().cpu().contiguous()
        digest = hashlib.sha256()
        digest.update(str(value.dtype).encode("ascii"))
        digest.update(str(tuple(value.shape)).encode("ascii"))
        digest.update(
            value.reshape(-1).view(__import__("torch").uint8).numpy().tobytes()
        )
        result[name] = digest.hexdigest()
    return result


def _model_state_sha256(model: Any) -> str:
    import torch

    digest = hashlib.sha256()
    for name, tensor in sorted(model.state_dict().items()):
        value = tensor.detach().cpu().contiguous()
        digest.update(name.encode("utf-8"))
        digest.update(str(value.dtype).encode("ascii"))
        digest.update(str(tuple(value.shape)).encode("ascii"))
        digest.update(value.reshape(-1).view(torch.uint8).numpy().tobytes())
    return digest.hexdigest()


def train_local_stage(
    stage: str,
    recipe: dict[str, Any],
    manifest: dict[str, Any],
    tokenizer_path: Path,
    shard_payload: dict[str, Any] | None,
    checkpoint: Path | None,
    output: Path,
) -> Path:
    """Production entry point; unresolved architecture decisions block before optimizer setup."""
    from buddy.models.architecture_contract import require_resolved_architecture

    resolved = require_resolved_architecture()
    resolved_architecture = resolved["architecture"]
    expected_dimensions = {
        "family": "decoder_only_transformer",
        "vocab_size": resolved_architecture["vocab_size"],
        "hidden_size": resolved_architecture["hidden_size"],
        "layers": resolved_architecture["layers"],
        "attention_heads": resolved_architecture["attention_heads"],
        "intermediate_size": resolved_architecture["intermediate_size"],
        "norms_per_layer": resolved_architecture["norms_per_layer"],
    }
    architecture_contract = recipe.get("architecture", {})
    runtime_contract = recipe.get("offline_runtime", {})
    tokenizer_contract = recipe.get("tokenizer", {})
    packing_contract = recipe.get("packing", {})
    independent_contract = recipe.get("independent_model_contract", {})
    resolved_parameter_count = int(resolved["parameter_count"])
    if (
        recipe.get("schema") != "dreamco.foundry.recipe.v3"
        or recipe.get("status") != "OWNER_APPROVED_ARCHITECTURE_NOT_TRAINED"
        or recipe.get("mode") != "scratch"
        or runtime_contract.get("backend") != "native_pytorch"
        or runtime_contract.get("native_runtime_implementation_required") is not False
        or runtime_contract.get("huggingface_dependencies_allowed") is not False
        or runtime_contract.get("network_access_during_optimizer_steps") is not False
        or architecture_contract.get("parameters_target") != resolved_parameter_count
        or architecture_contract.get("parameter_tolerance_fraction") != 0.0
        or any(
            architecture_contract.get(key) != value
            for key, value in expected_dimensions.items()
        )
        or tokenizer_contract.get("vocab_size") != resolved_architecture["vocab_size"]
        or tokenizer_contract.get("division_owned") is not True
        or tokenizer_contract.get("fit_split") != "train"
        or packing_contract.get("sequence_length") != 1024
        or packing_contract.get("cross_division_mixing") is not False
        or independent_contract.get("independent_full_weights") is not True
        or independent_contract.get("shared_trainable_weights") is not False
        or independent_contract.get("adapter_only_is_not_compliant") is not True
    ):
        raise PermissionError(
            "native optimizer steps require the resolved canonical v3 architecture and exact full-weight recipe contract"
        )
    return _train_local_stage_impl(
        stage, recipe, manifest, tokenizer_path, shard_payload, checkpoint, output
    )


def _train_local_stage_impl(
    stage: str,
    recipe: dict[str, Any],
    manifest: dict[str, Any],
    tokenizer_path: Path,
    shard_payload: dict[str, Any] | None,
    checkpoint: Path | None,
    output: Path,
) -> Path:
    """Internal training implementation; tests call this only with synthetic fixtures."""
    from safetensors.torch import load_file, save_file
    from torch.utils.data import DataLoader

    torch, _, F, Model = _torch_components()
    tokenizer_sha256 = _tokenizer_artifact_digest(tokenizer_path)
    declared_tokenizer_sha256 = manifest.get("_tokenizer_sha256")
    if declared_tokenizer_sha256 not in (None, tokenizer_sha256):
        raise ValueError(
            "current tokenizer artifact hash differs from the signed training preparation"
        )
    seed = int(recipe.get("seed", 42))
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    active_stages = list(manifest.get("_active_training_stages", [stage]))
    training_dataset_entries, training_dataset_sha256 = _training_dataset_evidence(
        manifest, active_stages, checkpoint, recipe.get("division_id")
    )
    # Fail on missing or unsigned target-scoped data before touching tokenizer/model artifacts.
    tokenizer = LocalByteTokenizer.from_pretrained(tokenizer_path)
    config = local_model_config(recipe, tokenizer)
    model = Model(config)
    actual_parameters = sum(parameter.numel() for parameter in model.parameters())
    trainable_parameters = sum(
        parameter.numel() for parameter in model.parameters() if parameter.requires_grad
    )
    if trainable_parameters != actual_parameters:
        raise ValueError(
            f"full-weight training requires every parameter to be trainable; {trainable_parameters:,}/{actual_parameters:,} are trainable"
        )
    target_parameters = int(
        recipe.get("architecture", {}).get("parameters_target", 54_342_144)
    )
    architecture = recipe.get("architecture", {})
    tolerance = float(architecture.get("parameter_tolerance_fraction", 0.0))
    if target_parameters <= 0 or not math.isfinite(tolerance) or tolerance != 0.0:
        raise ValueError(
            "native scratch parameter target must use a finite zero tolerance"
        )
    if actual_parameters != target_parameters:
        raise ValueError(
            f"native scratch architecture has {actual_parameters:,} parameters; exactly {target_parameters:,} are required"
        )
    if recipe.get("schema") == "dreamco.foundry.recipe.v2" and not recipe.get(
        "division_id"
    ):
        raise PermissionError("recipe v2 training requires an explicit division_id")
    if checkpoint is not None:
        state_path = checkpoint / "model.safetensors"
        config_path = checkpoint / "config.json"
        if not state_path.is_file() or not config_path.is_file():
            raise FileNotFoundError(
                "native checkpoint requires model.safetensors and config.json"
            )
        prior_config = json.loads(config_path.read_text(encoding="utf-8"))
        prior_manifest_path = checkpoint / "checkpoint_manifest.json"
        if not prior_manifest_path.is_file():
            raise ValueError(
                "native input checkpoint is missing checkpoint_manifest.json"
            )
        prior_manifest = json.loads(prior_manifest_path.read_text(encoding="utf-8"))
        if prior_manifest.get("division_id") != recipe.get("division_id"):
            raise PermissionError(
                "input checkpoint division_id does not match the current recipe"
            )
        if prior_manifest.get("checkpoint_sha256") != _checkpoint_bundle_digest(
            checkpoint
        ):
            raise ValueError(
                "native input checkpoint weights do not match its checkpoint manifest"
            )
        if (
            prior_manifest.get("weights_sha256")
            != hashlib.sha256(state_path.read_bytes()).hexdigest()
        ):
            raise ValueError(
                "native input checkpoint raw weight hash does not match its manifest"
            )
        if prior_manifest.get("tokenizer_sha256") != tokenizer_sha256:
            raise ValueError(
                "input checkpoint tokenizer hash differs; retokenization and a new checkpoint are required"
            )
        if prior_config.get("backend") != "dreamco_native_torch":
            raise ValueError(
                "input checkpoint is not a DreamCo-native local checkpoint"
            )
        architecture_keys = (
            "vocab_size",
            "hidden_size",
            "intermediate_size",
            "num_hidden_layers",
            "num_attention_heads",
            "max_position_embeddings",
            "rope_theta",
        )
        if any(prior_config.get(key) != config.get(key) for key in architecture_keys):
            raise ValueError(
                "input checkpoint architecture is incompatible with the current recipe/tokenizer"
            )
        model.load_state_dict(load_file(str(state_path), device="cpu"), strict=True)

    before_weights_sha256 = _model_state_sha256(model)
    before_parameter_hashes = _model_parameter_hashes(model)
    training_losses: list[float] = []
    assistant_and_tool_target_tokens = None
    device = (
        "mps"
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available()
        else ("cuda" if torch.cuda.is_available() else "cpu")
    )
    model.to(device)
    stage_cfg = recipe.get(stage, {})
    batch_size = max(1, int(stage_cfg.get("batch_size", 1)))
    epochs = max(1, int(stage_cfg.get("epochs", 1)))
    accumulation = max(1, int(stage_cfg.get("grad_accum_steps", 1)))
    learning_rate = float(stage_cfg.get("learning_rate", 1e-4))
    maximum_steps = int(stage_cfg.get("max_steps", 0) or 0)
    if not math.isfinite(learning_rate) or learning_rate <= 0:
        raise ValueError("learning_rate must be finite and positive")

    validation_dataset = None
    validation_loss = None
    if stage == "pretrain":
        if not shard_payload:
            raise PermissionError(
                "native pretraining requires verified signed token shards"
            )
        entries = shard_payload.get("train")
        if isinstance(entries, dict):
            entries = [entries]
        paths = [
            Path(row["_resolved_path"])
            for row in (entries or [])
            if row.get("_resolved_path")
        ]
        dataset = _packed_dataset(paths, int(recipe["packing"]["sequence_length"]))
        validation_entries = shard_payload.get("validation")
        if isinstance(validation_entries, dict):
            validation_entries = [validation_entries]
        validation_paths = [
            Path(row["_resolved_path"])
            for row in (validation_entries or [])
            if row.get("_resolved_path")
        ]
        if validation_paths:
            validation_dataset = _packed_dataset(
                validation_paths, int(recipe["packing"]["sequence_length"])
            )
    elif stage == "sft":
        dataset = _sft_dataset(
            manifest,
            tokenizer,
            int(stage_cfg.get("max_seq_length", 2048)),
            recipe.get("division_id"),
        )
        assistant_and_tool_target_tokens = sum(
            int((dataset[index]["labels"] != -100).sum().item())
            for index in range(len(dataset))
        )
    elif stage == "dpo":
        pairs = _dpo_pairs(
            manifest,
            tokenizer,
            int(stage_cfg.get("max_seq_length", 2048)),
            recipe.get("division_id"),
        )
        reference = copy.deepcopy(model).to(device).eval()
        for parameter in reference.parameters():
            parameter.requires_grad_(False)
        model.train()
        optimizer = torch.optim.AdamW(
            model.parameters(),
            lr=learning_rate,
            weight_decay=float(stage_cfg.get("weight_decay", 0.01)),
        )
        step = 0
        beta = float(stage_cfg.get("beta", 0.1))
        if not math.isfinite(beta) or beta <= 0:
            raise ValueError("DPO beta must be finite and positive")
        for epoch in range(epochs):
            for offset in range(0, len(pairs), batch_size):
                batch = pairs[offset : offset + batch_size]
                chosen = [row[0] for row in batch]
                rejected = [row[1] for row in batch]
                prompts = [row[2] for row in batch]
                policy_chosen = _log_probability(model, chosen, prompts, device)
                policy_rejected = _log_probability(model, rejected, prompts, device)
                with torch.no_grad():
                    ref_chosen = _log_probability(reference, chosen, prompts, device)
                    ref_rejected = _log_probability(
                        reference, rejected, prompts, device
                    )
                loss = -F.logsigmoid(
                    beta
                    * ((policy_chosen - policy_rejected) - (ref_chosen - ref_rejected))
                ).mean()
                if not torch.isfinite(loss).item():
                    raise ValueError(
                        "DPO loss became non-finite; optimizer update aborted"
                    )
                training_losses.append(float(loss.detach().cpu()))
                loss.backward()
                torch.nn.utils.clip_grad_norm_(
                    model.parameters(), float(stage_cfg.get("max_grad_norm", 1.0))
                )
                optimizer.step()
                optimizer.zero_grad(set_to_none=True)
                step += 1
                _write_status(
                    output,
                    recipe,
                    stage,
                    "running",
                    step,
                    maximum_steps or len(pairs) * epochs,
                )
                if maximum_steps and step >= maximum_steps:
                    break
            if maximum_steps and step >= maximum_steps:
                break
        dataset = None
    else:
        raise ValueError(f"unsupported native stage: {stage}")

    if stage != "dpo":
        loader = DataLoader(
            dataset,
            batch_size=batch_size,
            shuffle=True,
            collate_fn=lambda batch: _collate(batch, tokenizer.pad_token_id),
        )
        optimizer = torch.optim.AdamW(
            model.parameters(),
            lr=learning_rate,
            weight_decay=float(stage_cfg.get("weight_decay", 0.01)),
        )
        model.train()
        step = 0
        optimizer.zero_grad(set_to_none=True)
        for epoch in range(epochs):
            for batch_index, batch in enumerate(loader):
                batch = {key: value.to(device) for key, value in batch.items()}
                raw_loss = model(batch["input_ids"], batch["labels"])["loss"]
                if not torch.isfinite(raw_loss).item():
                    raise ValueError(
                        "training loss became non-finite; optimizer update aborted"
                    )
                training_losses.append(float(raw_loss.detach().cpu()))
                loss = raw_loss / accumulation
                loss.backward()
                if (batch_index + 1) % accumulation == 0:
                    torch.nn.utils.clip_grad_norm_(
                        model.parameters(), float(stage_cfg.get("max_grad_norm", 1.0))
                    )
                    optimizer.step()
                    optimizer.zero_grad(set_to_none=True)
                    step += 1
                    _write_status(
                        output,
                        recipe,
                        stage,
                        "running",
                        step,
                        maximum_steps or len(loader) * epochs,
                    )
                    if maximum_steps and step >= maximum_steps:
                        break
            if len(loader) % accumulation and not (
                maximum_steps and step >= maximum_steps
            ):
                torch.nn.utils.clip_grad_norm_(
                    model.parameters(), float(stage_cfg.get("max_grad_norm", 1.0))
                )
                optimizer.step()
                optimizer.zero_grad(set_to_none=True)
                step += 1
                _write_status(
                    output,
                    recipe,
                    stage,
                    "running",
                    step,
                    maximum_steps or len(loader) * epochs,
                )
            if maximum_steps and step >= maximum_steps:
                break

    if validation_dataset is not None:
        model.eval()
        validation_loader = DataLoader(
            validation_dataset,
            batch_size=batch_size,
            shuffle=False,
            collate_fn=lambda batch: _collate(batch, tokenizer.pad_token_id),
        )
        losses = []
        with torch.inference_mode():
            for batch in validation_loader:
                batch = {key: value.to(device) for key, value in batch.items()}
                losses.append(
                    float(model(batch["input_ids"], batch["labels"])["loss"].item())
                )
        validation_loss = sum(losses) / len(losses) if losses else None

    after_weights_sha256 = _model_state_sha256(model)
    after_parameter_hashes = _model_parameter_hashes(model)
    changed_parameter_names = sorted(
        name
        for name, digest in before_parameter_hashes.items()
        if after_parameter_hashes.get(name) != digest
    )
    parameter_sizes = {
        name: parameter.numel() for name, parameter in model.named_parameters()
    }
    changed_parameter_count = sum(
        parameter_sizes[name] for name in changed_parameter_names
    )
    if step <= 0:
        raise ValueError(
            "native scratch stage completed without a positive optimizer-step count"
        )
    if before_weights_sha256 == after_weights_sha256:
        raise ValueError("native scratch stage did not change any model tensor")
    if changed_parameter_count <= 0 or not changed_parameter_names:
        raise ValueError("native scratch stage changed no model parameters")
    if any(
        not torch.isfinite(parameter).all().item() for parameter in model.parameters()
    ):
        raise ValueError("native scratch stage produced non-finite model weights")
    if not training_losses or any(
        not math.isfinite(value) for value in training_losses
    ):
        raise ValueError(
            "native scratch stage has missing or non-finite training loss evidence"
        )
    if validation_loss is not None and not math.isfinite(validation_loss):
        raise ValueError("native scratch validation loss is non-finite")
    optimizer_state = optimizer.state_dict()
    if not optimizer_state or not optimizer_state.get("state"):
        raise ValueError("native scratch stage has no optimizer update state")
    output.mkdir(parents=True, exist_ok=True)
    optimizer_path = output / "optimizer_state.pt"
    torch.save(optimizer_state, optimizer_path)
    optimizer_state_sha256 = hashlib.sha256(optimizer_path.read_bytes()).hexdigest()
    loss_curve_path = output / "loss_curve.json"
    loss_curve_payload = {
        "schema": "dreamco.foundry.loss_curve.v1",
        "stage": stage,
        "training_loss_per_batch": training_losses,
        "validation_loss": validation_loss,
        "training_loss_points": len(training_losses),
    }
    loss_curve_path.write_text(
        json.dumps(loss_curve_payload, indent=2) + "\n", encoding="utf-8"
    )
    loss_curve_sha256 = hashlib.sha256(loss_curve_path.read_bytes()).hexdigest()
    training_code_sha256 = {
        "local_scratch_trainer.py": hashlib.sha256(
            Path(__file__).read_bytes()
        ).hexdigest(),
        "train_weights.py": hashlib.sha256(
            Path(__file__).with_name("train_weights.py").read_bytes()
        ).hexdigest(),
        "guardrails.py": hashlib.sha256(
            Path(__file__).with_name("guardrails.py").read_bytes()
        ).hexdigest(),
    }
    runtime_versions = {
        "python": platform.python_version(),
        "torch": str(torch.__version__),
        "cryptography": importlib.metadata.version("cryptography"),
    }
    hardware = {
        "device": device,
        "device_name": (
            torch.cuda.get_device_name(0)
            if device == "cuda"
            else (platform.processor() or platform.machine())
        ),
        "platform": platform.platform(),
        "torch_version": str(torch.__version__),
        "cuda_version": str(torch.version.cuda) if torch.version.cuda else None,
    }
    _write_status(
        output, recipe, stage, "saving_artifacts", step, maximum_steps or max(step, 1)
    )
    save_file(
        {
            key: value.detach().cpu().contiguous()
            for key, value in model.state_dict().items()
        },
        str(output / "model.safetensors"),
    )
    (output / "config.json").write_text(
        json.dumps(config, indent=2) + "\n", encoding="utf-8"
    )
    tokenizer.save_pretrained(output)
    digest = hashlib.sha256()
    for weight_file in sorted(output.glob("*.safetensors"), key=lambda item: item.name):
        digest.update(weight_file.name.encode("utf-8"))
        digest.update(b"\0")
        with weight_file.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        digest.update(b"\0")
    checkpoint_digest = digest.hexdigest()
    summary = {
        "schema": "dreamco.foundry.checkpoint.v1",
        "backend": "dreamco_native_torch",
        "stage": stage,
        "checkpoint_dir": str(output),
        "checkpoint_sha256": checkpoint_digest,
        "weights_sha256": hashlib.sha256(
            (output / "model.safetensors").read_bytes()
        ).hexdigest(),
        "source_manifest_sha256": manifest.get("_source_manifest_sha256"),
        "training_dataset_sha256": training_dataset_sha256,
        "training_dataset_entries": training_dataset_entries,
        "recipe_sha256": manifest.get("_recipe_sha256"),
        "tokenizer_sha256": tokenizer_sha256,
        "authorization_reference_sha256": manifest.get(
            "_authorization_reference_sha256"
        ),
        "run_name": recipe.get("run_name"),
        "division_id": recipe.get("division_id"),
        "test_fixture_only": recipe.get("test_fixture_only") is True
        or manifest.get("_test_fixture_only") is True,
        "canonical_masterbot": recipe.get("canonical_masterbot") is True,
        "production_eligible": recipe.get("production_eligible") is True
        and recipe.get("test_fixture_only") is not True,
        "training_status": (
            "TEST_FIXTURE_ONLY_NOT_PRODUCTION"
            if recipe.get("test_fixture_only") is True
            or manifest.get("_test_fixture_only") is True
            else "UNVERIFIED_NOT_PRODUCTION_READY"
        ),
        "training_split": "train",
        "holdout_used_for_training": False,
        "weight_updates_started": True,
        "network_access": (
            "denied"
            if manifest.get("_network_isolation_verified") is True
            else "not_verified"
        ),
        "network_isolation_verified": manifest.get("_network_isolation_verified")
        is True,
        "huggingface_dependency": False,
        "independent_verification": "NOT_YET_ATTESTED",
        "parameter_count": sum(parameter.numel() for parameter in model.parameters()),
        "parameter_target": target_parameters,
        "parameter_tolerance": tolerance,
        "before_weights_sha256": before_weights_sha256,
        "after_weights_sha256": after_weights_sha256,
        "optimizer_steps": int(step),
        "training_loss": sum(training_losses) / len(training_losses),
        "training_loss_points": len(training_losses),
        "loss_curve_path": str(loss_curve_path),
        "loss_curve_sha256": loss_curve_sha256,
        "changed_parameter_count": changed_parameter_count,
        "changed_parameter_names": changed_parameter_names,
        "assistant_only_token_metrics": {
            "assistant_and_tool_target_tokens": assistant_and_tool_target_tokens,
            "non_assistant_tokens_masked": stage == "sft",
            "loss_scope": (
                "assistant_and_tool_only" if stage == "sft" else "all_training_tokens"
            ),
        },
        "optimizer": "AdamW",
        "scheduler": "none",
        "learning_rate": learning_rate,
        "estimated_cost_usd": manifest.get("_estimated_cost_usd"),
        "actual_cost_usd": None,
        "estimated_gpu_hours": manifest.get("_estimated_gpu_hours"),
        "hardware": hardware,
        "training_code_sha256": training_code_sha256,
        "runtime_versions": runtime_versions,
        "optimizer_state_path": str(optimizer_path),
        "optimizer_state_sha256": optimizer_state_sha256,
        "seed": seed,
        "device": device,
        "validation_loss": validation_loss,
        "validation_split": "validation" if validation_dataset is not None else None,
    }
    (output / "checkpoint_manifest.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    _write_status(
        output, recipe, stage, "completed", step, maximum_steps or max(step, 1)
    )
    return output


def load_local_checkpoint(
    checkpoint: Path, tokenizer_path: Path, expected_division_id: str | None = None
):
    """Load a DreamCo-native checkpoint without importing any HF package."""
    from safetensors.torch import load_file

    tokenizer = LocalByteTokenizer.from_pretrained(tokenizer_path)
    config_path = checkpoint / "config.json"
    weights_path = checkpoint / "model.safetensors"
    manifest_path = checkpoint / "checkpoint_manifest.json"
    if (
        not config_path.is_file()
        or not weights_path.is_file()
        or not manifest_path.is_file()
    ):
        raise FileNotFoundError(
            "native checkpoint requires config.json, model.safetensors and checkpoint_manifest.json"
        )
    config = json.loads(config_path.read_text(encoding="utf-8"))
    checkpoint_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    checkpoint_division_id = checkpoint_manifest.get("division_id")
    if (
        not isinstance(checkpoint_division_id, str)
        or not checkpoint_division_id.strip()
    ):
        raise ValueError("native checkpoint manifest must contain a division_id")
    if (
        expected_division_id is not None
        and checkpoint_division_id != expected_division_id
    ):
        raise PermissionError(
            "native checkpoint division_id does not match the requested lane"
        )
    training_entries = checkpoint_manifest.get("training_dataset_entries", [])
    if not training_entries or any(
        row.get("division_id") != checkpoint_division_id for row in training_entries
    ):
        raise PermissionError(
            "native checkpoint dataset provenance is not division-isolated"
        )
    required_lineage = {
        "dataset_id",
        "division_id",
        "category",
        "license_tier",
        "policy_decision_id",
        "sha256",
    }
    allowed_categories = {
        "study_guides",
        "verified_trajectories",
        "general_replay",
        "verified_preferences",
    }
    allowed_licenses = {"PUBLIC_DOMAIN", "PERMISSIVE_COMMERCIAL", "DREAMCO_ORIGINAL"}
    if any(
        not required_lineage.issubset(row)
        or row.get("category") not in allowed_categories
        or row.get("license_tier") not in allowed_licenses
        or not isinstance(row.get("policy_decision_id"), str)
        or not row["policy_decision_id"].strip()
        or not isinstance(row.get("sha256"), str)
        or not re.fullmatch(r"[0-9a-f]{64}", row["sha256"])
        for row in training_entries
    ):
        raise PermissionError(
            "native checkpoint dataset provenance is missing license or policy lineage"
        )
    expected_dataset_digest = hashlib.sha256(
        json.dumps(training_entries, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
    ).hexdigest()
    if checkpoint_manifest.get("training_dataset_sha256") != expected_dataset_digest:
        raise ValueError("native checkpoint dataset provenance digest is invalid")
    if checkpoint_manifest.get("checkpoint_sha256") != _checkpoint_bundle_digest(
        checkpoint
    ):
        raise ValueError(
            "native checkpoint weights do not match checkpoint_manifest.json"
        )
    if (
        checkpoint_manifest.get("weights_sha256")
        != hashlib.sha256(weights_path.read_bytes()).hexdigest()
    ):
        raise ValueError(
            "native checkpoint raw weight hash does not match checkpoint_manifest.json"
        )
    if checkpoint_manifest.get("tokenizer_sha256") != _tokenizer_artifact_digest(
        tokenizer_path
    ):
        raise ValueError(
            "native checkpoint tokenizer SHA-256 does not match the supplied tokenizer artifact"
        )
    if (
        config.get("backend") != "dreamco_native_torch"
        or config.get("huggingface_dependency") is not False
    ):
        raise ValueError("checkpoint does not attest the DreamCo-native local backend")
    if int(config.get("vocab_size", -1)) != len(tokenizer):
        raise ValueError("checkpoint vocabulary does not match the local tokenizer")
    _, _, _, Model = _torch_components()
    model = Model(config)
    model.load_state_dict(load_file(str(weights_path), device="cpu"), strict=True)
    return model, tokenizer
