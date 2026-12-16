"""Evidence-first DoRA + assistant-only fine-tuning strategy.

This module implements a standalone PyTorch DoRA linear adapter and a strict
assistant-only fine-tuning (AFT) collator. It does not download models, datasets,
or execute arbitrary user code. Callers must supply a verified base model and
already-tokenized, receipt-bound records.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

import torch
from torch import Tensor, nn
from torch.nn import functional as F

from training_college.core import MetricResult, TrainerStrategy, TrainingContractError, VerifiedDataSplitBinding

_SCHEMA = "dreamco.training_college.dora_aft.v1"
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_ALLOWED_ROLES = {"system", "user", "assistant_header", "assistant", "tool"}


def _require_sha256(value: str, label: str) -> str:
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise TrainingContractError(f"{label} must be a lowercase SHA-256 digest")
    return value


def _tensor_sha256(tensor: Tensor) -> str:
    value = tensor.detach().to(device="cpu").contiguous()
    # A contiguous view may still have a non-zero storage offset. Clone only
    # that case so the hashed storage contains exactly this tensor's bytes.
    storage = value.untyped_storage()
    expected_bytes = value.numel() * value.element_size()
    if value.storage_offset() != 0 or storage.nbytes() != expected_bytes:
        value = value.clone(memory_format=torch.contiguous_format)
    raw = value.reshape(-1).view(torch.uint8)
    digest = hashlib.sha256()
    digest.update(str(value.dtype).encode("ascii"))
    digest.update(json.dumps(list(value.shape), separators=(",", ":")).encode("ascii"))
    # Stream small CPU chunks: no NumPy dependency and no multi-gigabyte Python list.
    chunk_size = 1 << 20
    for start in range(0, raw.numel(), chunk_size):
        digest.update(bytes(raw[start:start + chunk_size].tolist()))
    return digest.hexdigest()


def frozen_base_fingerprint(model: nn.Module) -> str:
    """Hash every frozen non-adapter parameter and buffer, including name, shape and dtype."""
    digest = hashlib.sha256()
    found = False
    for name, parameter in sorted(model.named_parameters()):
        if parameter.requires_grad:
            continue
        found = True
        digest.update(("parameter:" + name).encode("utf-8"))
        digest.update(_tensor_sha256(parameter).encode("ascii"))
    for name, buffer in sorted(model.named_buffers()):
        found = True
        digest.update(("buffer:" + name).encode("utf-8"))
        digest.update(_tensor_sha256(buffer).encode("ascii"))
    if not found:
        raise TrainingContractError("base model has no frozen parameters")
    return digest.hexdigest()


@dataclass(frozen=True)
class TokenizedConversation:
    record_id: str
    dataset_id: str
    split_id: str
    tokenizer_sha256: str
    input_ids: tuple[int, ...]
    attention_mask: tuple[int, ...]
    role_spans: tuple[Mapping[str, Any], ...]

    @classmethod
    def from_mapping(cls, row: Mapping[str, Any]) -> "TokenizedConversation":
        try:
            item = cls(
                record_id=row["record_id"],
                dataset_id=row["dataset_id"],
                split_id=row["split_id"],
                tokenizer_sha256=row["tokenizer_sha256"],
                input_ids=tuple(row["input_ids"]),
                attention_mask=tuple(row["attention_mask"]),
                role_spans=tuple(row["role_spans"]),
            )
        except (KeyError, TypeError) as exc:
            raise TrainingContractError("AFT records require IDs, tokenizer hash, input_ids, attention_mask and role_spans") from exc
        item.validate()
        return item

    def validate(self) -> None:
        for value, label in ((self.record_id, "record_id"), (self.dataset_id, "dataset_id"), (self.split_id, "split_id")):
            if not isinstance(value, str) or not value.strip():
                raise TrainingContractError(f"AFT {label} is required")
        _require_sha256(self.tokenizer_sha256, "tokenizer_sha256")
        if not self.input_ids or len(self.input_ids) != len(self.attention_mask):
            raise TrainingContractError("input_ids and attention_mask must have the same non-zero length")
        if any(isinstance(x, bool) or not isinstance(x, int) or x < 0 for x in self.input_ids):
            raise TrainingContractError("input_ids must contain non-negative integer token IDs")
        if any(isinstance(x, bool) or x not in (0, 1) for x in self.attention_mask):
            raise TrainingContractError("attention_mask must contain only 0/1 values")
        if 1 not in self.attention_mask:
            raise TrainingContractError("conversation has no active tokens")
        seen_padding = False
        for value in self.attention_mask:
            if value == 0:
                seen_padding = True
            elif seen_padding:
                raise TrainingContractError("padding must be a contiguous suffix")
        if not self.role_spans:
            raise TrainingContractError("role_spans are required; caller-provided assistant masks are not accepted")
        cursor = 0
        assistant_tokens = 0
        for span in self.role_spans:
            if not isinstance(span, Mapping):
                raise TrainingContractError("each role span must be a mapping")
            start, end, role = span.get("start"), span.get("end"), span.get("role")
            if isinstance(start, bool) or not isinstance(start, int) or isinstance(end, bool) or not isinstance(end, int):
                raise TrainingContractError("role span offsets must be integers")
            if start != cursor or end <= start or end > len(self.input_ids):
                raise TrainingContractError("role spans must be contiguous, non-overlapping, and cover token positions in order")
            if not isinstance(role, str) or role not in _ALLOWED_ROLES:
                raise TrainingContractError(f"unsupported role span: {role!r}")
            if role == "assistant":
                assistant_tokens += sum(self.attention_mask[start:end])
            cursor = end
        if cursor != len(self.input_ids):
            raise TrainingContractError("role spans must cover every token exactly once")
        if assistant_tokens <= 0:
            raise TrainingContractError("AFT example must contain at least one active assistant target token")


class AFTBatchCollator:
    """Build labels only from exact assistant role spans; keep attention separate."""

    def __init__(self, *, tokenizer_sha256: str, pad_token_id: int, packed_sequences: bool = False):
        self.tokenizer_sha256 = _require_sha256(tokenizer_sha256, "tokenizer_sha256")
        if isinstance(pad_token_id, bool) or not isinstance(pad_token_id, int) or pad_token_id < 0:
            raise TrainingContractError("pad_token_id must be a non-negative integer")
        self.pad_token_id = pad_token_id
        self.packed_sequences = bool(packed_sequences)

    def __call__(self, rows: Sequence[Mapping[str, Any] | TokenizedConversation]) -> dict[str, Any]:
        if not rows:
            raise TrainingContractError("AFT batch cannot be empty")
        records = [row if isinstance(row, TokenizedConversation) else TokenizedConversation.from_mapping(row) for row in rows]
        if len({row.record_id for row in records}) != len(records):
            raise TrainingContractError("AFT batch record IDs must be unique")
        for row in records:
            row.validate()
            if row.tokenizer_sha256 != self.tokenizer_sha256:
                raise TrainingContractError("tokenizer fingerprint mismatch; retokenization is required")
        if self.packed_sequences:
            return self._pack(records)
        max_len = max(len(row.input_ids) for row in records)
        input_rows: list[list[int]] = []
        attention_rows: list[list[int]] = []
        label_rows: list[list[int]] = []
        segment_rows: list[list[int]] = []
        for index, row in enumerate(records):
            length = len(row.input_ids)
            ids = list(row.input_ids) + [self.pad_token_id] * (max_len - length)
            attention = list(row.attention_mask) + [0] * (max_len - length)
            labels = [-100] * max_len
            for span in row.role_spans:
                if span["role"] == "assistant":
                    for position in range(span["start"], span["end"]):
                        if attention[position] == 1:
                            labels[position] = ids[position]
            input_rows.append(ids)
            attention_rows.append(attention)
            label_rows.append(labels)
            segment_rows.append([index] * length + [-1] * (max_len - length))
        batch = self._tensors(input_rows, attention_rows, label_rows, segment_rows, records)
        if int((batch["labels"] != -100).sum().item()) <= 0:
            raise TrainingContractError("AFT batch has no assistant targets after attention masking")
        return batch

    def _pack(self, records: Sequence[TokenizedConversation]) -> dict[str, Any]:
        ids: list[int] = []
        attention: list[int] = []
        labels: list[int] = []
        segments: list[int] = []
        for segment_id, row in enumerate(records):
            offset = len(ids)
            ids.extend(row.input_ids)
            attention.extend(row.attention_mask)
            segments.extend([segment_id] * len(row.input_ids))
            labels.extend([-100] * len(row.input_ids))
            for span in row.role_spans:
                if span["role"] == "assistant":
                    for position in range(span["start"], span["end"]):
                        if row.attention_mask[position] == 1:
                            labels[offset + position] = row.input_ids[position]
        length = len(ids)
        positions = torch.arange(length)
        same_segment = torch.tensor(segments).unsqueeze(0) == torch.tensor(segments).unsqueeze(1)
        causal = positions.unsqueeze(0) <= positions.unsqueeze(1)
        active = torch.tensor(attention, dtype=torch.bool)
        allowed = same_segment & causal & active.unsqueeze(0) & active.unsqueeze(1)
        batch = self._tensors([ids], [attention], [labels], [segments], records)
        batch["causal_attention_mask"] = allowed.unsqueeze(0).unsqueeze(0)
        batch["position_ids"] = torch.tensor([[
            position for row in records for position in range(len(row.input_ids))
        ]], dtype=torch.long)
        batch["packed_sequences"] = True
        if int((batch["labels"] != -100).sum().item()) <= 0:
            raise TrainingContractError("packed AFT batch has no assistant targets")
        return batch

    @staticmethod
    def _tensors(input_rows, attention_rows, label_rows, segment_rows, records):
        return {
            "input_ids": torch.tensor(input_rows, dtype=torch.long),
            "attention_mask": torch.tensor(attention_rows, dtype=torch.long),
            "labels": torch.tensor(label_rows, dtype=torch.long),
            "segment_ids": torch.tensor(segment_rows, dtype=torch.long),
            "position_ids": torch.arange(len(input_rows[0]), dtype=torch.long).repeat(len(input_rows), 1),
            "record_ids": tuple(row.record_id for row in records),
            "dataset_ids": tuple(row.dataset_id for row in records),
            "split_ids": tuple(row.split_id for row in records),
            "tokenizer_sha256": records[0].tokenizer_sha256,
            "packed_sequences": False,
        }


class DoRALinear(nn.Module):
    """Weight-decomposed LoRA linear layer: train magnitude and low-rank direction."""

    def __init__(self, base_layer: nn.Linear, *, rank: int, alpha: float, dropout: float = 0.0, eps: float = 1e-8):
        super().__init__()
        if not isinstance(base_layer, nn.Linear):
            raise TrainingContractError("DoRA currently wraps nn.Linear modules only")
        if isinstance(rank, bool) or not isinstance(rank, int) or rank <= 0 or rank > min(base_layer.in_features, base_layer.out_features):
            raise TrainingContractError("DoRA rank must be positive and no larger than the layer's minimum dimension")
        if isinstance(alpha, bool) or not isinstance(alpha, (int, float)) or not math.isfinite(float(alpha)) or alpha <= 0:
            raise TrainingContractError("DoRA alpha must be finite and positive")
        if isinstance(dropout, bool) or not isinstance(dropout, (int, float)) or not math.isfinite(float(dropout)) or not 0.0 <= dropout < 1.0:
            raise TrainingContractError("DoRA dropout must be in [0, 1)")
        if isinstance(eps, bool) or not isinstance(eps, (int, float)) or eps <= 0 or not math.isfinite(float(eps)):
            raise TrainingContractError("DoRA eps must be finite and positive")
        self.base_layer = base_layer
        for parameter in self.base_layer.parameters():
            parameter.requires_grad_(False)
        self.rank = rank
        self.alpha = float(alpha)
        self.scaling = self.alpha / self.rank
        self.eps = float(eps)
        self.dropout = nn.Dropout(float(dropout))
        weight = base_layer.weight.detach()
        self.lora_A = nn.Parameter(torch.empty(rank, base_layer.in_features, device=weight.device, dtype=weight.dtype))
        self.lora_B = nn.Parameter(torch.zeros(base_layer.out_features, rank, device=weight.device, dtype=weight.dtype))
        nn.init.kaiming_uniform_(self.lora_A, a=math.sqrt(5))
        initial_magnitude = torch.linalg.vector_norm(weight, ord=2, dim=1).clamp_min(self.eps)
        self.magnitude = nn.Parameter(initial_magnitude.clone())

    @property
    def in_features(self) -> int:
        return self.base_layer.in_features

    @property
    def out_features(self) -> int:
        return self.base_layer.out_features

    def effective_weight(self) -> Tensor:
        direction = self.base_layer.weight + (self.lora_B @ self.lora_A) * self.scaling
        norm = torch.linalg.vector_norm(direction, ord=2, dim=1, keepdim=True).clamp_min(self.eps)
        return self.magnitude.unsqueeze(1) * direction / norm

    def forward(self, inputs: Tensor) -> Tensor:
        delta = (self.lora_B @ self.lora_A) * self.scaling
        direction = self.base_layer.weight + delta
        norm = torch.linalg.vector_norm(direction, ord=2, dim=1, keepdim=True).clamp_min(self.eps)
        scale = (self.magnitude.unsqueeze(1) / norm).squeeze(1)
        base_output = F.linear(inputs, self.base_layer.weight, None)
        adapter_output = F.linear(self.dropout(inputs), delta, None)
        scale_shape = (1,) * (inputs.ndim - 1) + (self.out_features,)
        output = (base_output + adapter_output) * scale.view(scale_shape)
        if self.base_layer.bias is not None:
            output = output + self.base_layer.bias
        return output

    def adapter_state(self) -> dict[str, Tensor]:
        return {"lora_A": self.lora_A.detach().clone(), "lora_B": self.lora_B.detach().clone(), "magnitude": self.magnitude.detach().clone()}

    def load_adapter_state(self, state: Mapping[str, Tensor]) -> None:
        expected = {"lora_A": self.lora_A, "lora_B": self.lora_B, "magnitude": self.magnitude}
        if set(state) != set(expected):
            raise TrainingContractError("DoRA adapter state keys do not match the target layer")
        with torch.no_grad():
            for name, parameter in expected.items():
                value = state[name]
                if not isinstance(value, Tensor) or tuple(value.shape) != tuple(parameter.shape):
                    raise TrainingContractError(f"DoRA adapter tensor shape mismatch: {name}")
                if not torch.isfinite(value).all():
                    raise TrainingContractError(f"DoRA adapter tensor is non-finite: {name}")
                parameter.copy_(value.to(device=parameter.device, dtype=parameter.dtype))

    def unload(self) -> nn.Linear:
        return copy.deepcopy(self.base_layer)

    def merge(self, *, sample_input: Tensor | None = None, tolerance: float = 1e-4) -> nn.Linear:
        merged = nn.Linear(self.in_features, self.out_features, bias=self.base_layer.bias is not None,
                           device=self.base_layer.weight.device, dtype=self.base_layer.weight.dtype)
        with torch.no_grad():
            merged.weight.copy_(self.effective_weight())
            if merged.bias is not None:
                merged.bias.copy_(self.base_layer.bias)
        for parameter in merged.parameters():
            parameter.requires_grad_(False)
        probe = sample_input
        if probe is None:
            generator = torch.Generator(device="cpu").manual_seed(7)
            probe = torch.randn(3, self.in_features, generator=generator, dtype=torch.float32).to(
                device=self.base_layer.weight.device, dtype=self.base_layer.weight.dtype
            )
        was_training = self.training
        self.eval()
        try:
            with torch.no_grad():
                before = self(probe)
                after = merged(probe)
        finally:
            self.train(was_training)
        if not torch.allclose(before, after, atol=tolerance, rtol=tolerance):
            raise TrainingContractError("DoRA merged layer failed numerical parity verification")
        return merged


def inject_dora_layers(model: nn.Module, *, target_modules: Sequence[str], rank: int, alpha: float, dropout: float = 0.0) -> tuple[str, ...]:
    if not target_modules or any(not isinstance(name, str) or not name for name in target_modules):
        raise TrainingContractError("explicit DoRA target_modules are required")
    targets = set(target_modules)
    for parameter in model.parameters():
        parameter.requires_grad_(False)
    selected: list[str] = []
    replacements: list[tuple[str, nn.Module, str, nn.Linear]] = []
    for full_name, module in list(model.named_modules()):
        if not full_name or full_name.rsplit(".", 1)[-1] not in targets:
            continue
        if not isinstance(module, nn.Linear):
            raise TrainingContractError(f"DoRA target {full_name} is not nn.Linear")
        parent_name, _, child_name = full_name.rpartition(".")
        parent = model.get_submodule(parent_name) if parent_name else model
        replacements.append((full_name, parent, child_name, module))
    if not replacements:
        raise TrainingContractError("no nn.Linear modules matched the explicit DoRA target_modules")
    for full_name, parent, child_name, module in replacements:
        setattr(parent, child_name, DoRALinear(module, rank=rank, alpha=alpha, dropout=dropout))
        selected.append(full_name)
    return tuple(selected)


def iter_dora_layers(model: nn.Module):
    for name, module in model.named_modules():
        if isinstance(module, DoRALinear):
            yield name, module


def adapter_state_dict(model: nn.Module) -> dict[str, dict[str, Tensor]]:
    rows = {name: module.adapter_state() for name, module in iter_dora_layers(model)}
    if not rows:
        raise TrainingContractError("model contains no DoRA adapter layers")
    return rows


def load_adapter_state_dict(model: nn.Module, state: Mapping[str, Mapping[str, Tensor]]) -> None:
    layers = dict(iter_dora_layers(model))
    if set(state) != set(layers):
        raise TrainingContractError("DoRA checkpoint layer names do not match the target model")
    for name, layer in layers.items():
        layer.load_adapter_state(state[name])


def _replace_dora_layers(model: nn.Module, *, merge: bool) -> nn.Module:
    result = copy.deepcopy(model)
    replacements = []
    for full_name, module in list(result.named_modules()):
        if not full_name or not isinstance(module, DoRALinear):
            continue
        parent_name, _, child_name = full_name.rpartition(".")
        parent = result.get_submodule(parent_name) if parent_name else result
        replacements.append((parent, child_name, module))
    if not replacements:
        raise TrainingContractError("model contains no DoRA adapter layers")
    for parent, child_name, module in replacements:
        setattr(parent, child_name, module.merge() if merge else module.unload())
    return result


class DoRAAFTStrategy(TrainerStrategy):
    """TrainerStrategy adapter for real DoRA updates with assistant-only labels."""

    def __init__(self, *, model: nn.Module, tokenizer_sha256: str, base_model_id: str,
                 base_model_revision: str, target_modules: Sequence[str], rank: int = 8,
                 alpha: float = 16.0, dropout: float = 0.0, pad_token_id: int = 0,
                 learning_rate: float = 1e-4, optimizer_factory: Callable[[Sequence[nn.Parameter]], torch.optim.Optimizer] | None = None,
                 scheduler_factory: Callable[[torch.optim.Optimizer], Any] | None = None, packed_sequences: bool = False):
        if not isinstance(model, nn.Module):
            raise TrainingContractError("a verified torch.nn.Module base model is required")
        if not isinstance(base_model_id, str) or not base_model_id.strip():
            raise TrainingContractError("base_model_id is required")
        if not isinstance(base_model_revision, str) or not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", base_model_revision):
            raise TrainingContractError("base_model_revision must be an immutable full commit SHA-1 or SHA-256")
        _require_sha256(tokenizer_sha256, "tokenizer_sha256")
        if isinstance(learning_rate, bool) or not isinstance(learning_rate, (int, float)) or not math.isfinite(float(learning_rate)) or learning_rate <= 0:
            raise TrainingContractError("learning_rate must be finite and positive")
        super().__init__("dora_aft", "college_2_supervised_peft", {
            "rank": rank, "alpha": float(alpha), "dropout": float(dropout),
            "target_modules": list(target_modules), "learning_rate": float(learning_rate),
            "base_model_id": base_model_id, "base_model_revision": base_model_revision,
            "tokenizer_sha256": tokenizer_sha256, "packed_sequences": bool(packed_sequences),
        })
        self.model = model
        self.target_layer_names = inject_dora_layers(model, target_modules=target_modules, rank=rank, alpha=alpha, dropout=dropout)
        self.collator = AFTBatchCollator(tokenizer_sha256=tokenizer_sha256, pad_token_id=pad_token_id, packed_sequences=packed_sequences)
        self.step_count = 0
        self.last_eval_loss: float | None = None
        self.verified_data_binding: dict[str, Any] | None = None
        self.data_binding_sha256: str | None = None
        self.verified_record_ids: dict[str, frozenset[str]] | None = None
        self.record_binding_sha256: str | None = None
        self.base_fingerprint = frozen_base_fingerprint(model)
        self.base_versions = {"parameter:" + name: parameter._version for name, parameter in model.named_parameters() if not parameter.requires_grad}
        self.base_versions.update({"buffer:" + name: buffer._version for name, buffer in model.named_buffers()})
        self.adapter_parameters = [parameter for parameter in model.parameters() if parameter.requires_grad]
        if not self.adapter_parameters:
            raise TrainingContractError("DoRA injection created no trainable adapter parameters")
        if optimizer_factory is not None and not callable(optimizer_factory):
            raise TrainingContractError("optimizer_factory must be callable")
        self.optimizer = optimizer_factory(self.adapter_parameters) if optimizer_factory else torch.optim.AdamW(self.adapter_parameters, lr=float(learning_rate))
        self.config["optimizer_type"] = type(self.optimizer).__module__ + "." + type(self.optimizer).__qualname__
        if scheduler_factory is not None and not callable(scheduler_factory):
            raise TrainingContractError("scheduler_factory must be callable")
        self.scheduler = scheduler_factory(self.optimizer) if scheduler_factory else None
        self.config["scheduler_type"] = (type(self.scheduler).__module__ + "." + type(self.scheduler).__qualname__) if self.scheduler else None
        optimizer_parameters = [parameter for group in self.optimizer.param_groups for parameter in group["params"]]
        if len({id(x) for x in optimizer_parameters}) != len(optimizer_parameters):
            raise TrainingContractError("optimizer contains duplicate DoRA adapter parameters")
        if {id(x) for x in optimizer_parameters} != {id(x) for x in self.adapter_parameters}:
            raise TrainingContractError("optimizer must contain exactly the DoRA adapter parameters and no frozen base parameters")

    def bind_verified_data_binding(
        self, binding: VerifiedDataSplitBinding, *,
        training_record_ids: Sequence[str], holdout_record_ids: Sequence[str],
    ) -> None:
        if not isinstance(binding, VerifiedDataSplitBinding):
            raise TrainingContractError("DoRA/AFT requires a verified training/private-holdout data binding")
        binding.validate(binding.private_holdout.split_id)
        if self.step_count:
            raise TrainingContractError("cannot change dataset binding after DoRA training has started")

        def normalize_record_ids(values: Sequence[str], label: str) -> frozenset[str]:
            if isinstance(values, (str, bytes)) or not values:
                raise TrainingContractError(f"verified {label} record IDs must be a non-empty sequence")
            normalized = tuple(values)
            if any(not isinstance(value, str) or not value.strip() for value in normalized):
                raise TrainingContractError(f"verified {label} record IDs must be non-empty strings")
            if len(normalized) != len(set(normalized)):
                raise TrainingContractError(f"verified {label} record IDs must be unique")
            return frozenset(normalized)

        train_ids = normalize_record_ids(training_record_ids, "training")
        holdout_ids = normalize_record_ids(holdout_record_ids, "private holdout")
        if train_ids & holdout_ids:
            raise TrainingContractError("verified training and private-holdout record IDs must be disjoint")
        payload = asdict(binding)
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
        record_identity = {
            "training_record_ids_sha256": hashlib.sha256(json.dumps(sorted(train_ids), separators=(",", ":")).encode("utf-8")).hexdigest(),
            "private_holdout_record_ids_sha256": hashlib.sha256(json.dumps(sorted(holdout_ids), separators=(",", ":")).encode("utf-8")).hexdigest(),
        }
        record_digest = hashlib.sha256(json.dumps(record_identity, sort_keys=True).encode("utf-8")).hexdigest()
        if self.data_binding_sha256 is not None and self.data_binding_sha256 != digest:
            raise TrainingContractError("DoRA dataset binding cannot be replaced after it has been set")
        if self.record_binding_sha256 is not None and self.record_binding_sha256 != record_digest:
            raise TrainingContractError("DoRA verified record-set binding cannot be replaced after it has been set")
        self.verified_data_binding = payload
        self.data_binding_sha256 = digest
        self.verified_record_ids = {"training": train_ids, "private_holdout": holdout_ids}
        self.record_binding_sha256 = record_digest

    def _assert_batch_binding(self, batch: Mapping[str, Any], role: str) -> None:
        if self.verified_data_binding is None or self.verified_record_ids is None or self.record_binding_sha256 is None:
            raise TrainingContractError("verified dataset binding and record-set binding must be attached before DoRA training or evaluation")
        key = "training" if role == "training" else "private_holdout"
        expected = self.verified_data_binding[key]
        if set(batch["dataset_ids"]) != {expected["dataset_id"]} or set(batch["split_ids"]) != {expected["split_id"]}:
            raise TrainingContractError(f"DoRA {role} loader is not bound to its verified dataset split")
        batch_record_ids = batch.get("record_ids")
        if not isinstance(batch_record_ids, (tuple, list)) or not batch_record_ids or not set(batch_record_ids).issubset(self.verified_record_ids[key]):
            raise TrainingContractError(f"DoRA {role} loader contains record IDs outside its verified record-set receipt")

    def prepare_data(self, raw_records: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
        return self.collator(raw_records)

    def _forward_loss(self, batch: Mapping[str, Any]) -> tuple[Tensor, int]:
        devices = {parameter.device for parameter in self.model.parameters()}
        if len(devices) != 1:
            raise TrainingContractError("one-device model placement is required by this DoRA strategy; use a distributed backend for model parallelism")
        device = next(iter(devices))
        mask = batch.get("causal_attention_mask", batch["attention_mask"]).to(device)
        input_ids = batch["input_ids"].to(device)
        labels = batch["labels"].to(device)
        model_inputs = {"input_ids": input_ids, "attention_mask": mask}
        if batch.get("packed_sequences"):
            model_inputs["position_ids"] = batch["position_ids"].to(device)
        try:
            output = self.model(**model_inputs)
        except TypeError as exc:
            if batch.get("packed_sequences"):
                raise TrainingContractError("packed AFT requires a model backend that accepts position_ids and 4D block-diagonal attention_mask") from exc
            raise TrainingContractError("causal model backend must accept input_ids and attention_mask") from exc
        logits = output.logits if hasattr(output, "logits") else output["logits"] if isinstance(output, Mapping) else output
        if not isinstance(logits, Tensor) or logits.ndim != 3:
            raise TrainingContractError("causal model must return logits shaped [batch, sequence, vocabulary]")
        if logits.shape[:2] != labels.shape:
            raise TrainingContractError("model logits and AFT labels have incompatible batch/sequence shapes")
        shifted_logits = logits[:, :-1, :].contiguous()
        shifted_labels = labels[:, 1:].contiguous()
        token_count = int((shifted_labels != -100).sum().item())
        if token_count <= 0:
            raise TrainingContractError("AFT causal loss has no assistant targets after next-token shift")
        loss = F.cross_entropy(shifted_logits.view(-1, shifted_logits.shape[-1]), shifted_labels.view(-1), ignore_index=-100, reduction="sum") / token_count
        if not torch.isfinite(loss):
            raise TrainingContractError("AFT loss is non-finite")
        return loss, token_count

    def _verify_frozen_base(self, *, include_fingerprint: bool = False) -> None:
        for name, parameter in self.model.named_parameters():
            key = "parameter:" + name
            if key in self.base_versions and (parameter.requires_grad or parameter._version != self.base_versions[key]):
                raise TrainingContractError(f"frozen base parameter changed during DoRA training: {name}")
        for name, buffer in self.model.named_buffers():
            key = "buffer:" + name
            if key in self.base_versions and buffer._version != self.base_versions[key]:
                raise TrainingContractError(f"frozen base buffer changed during DoRA training: {name}")
        if include_fingerprint and frozen_base_fingerprint(self.model) != self.base_fingerprint:
            raise TrainingContractError("frozen base model fingerprint changed")

    def train_step(self, batch: Mapping[str, Any]) -> Mapping[str, float]:
        self._assert_batch_binding(batch, "training")
        self.model.train()
        before = [parameter.detach().clone() for parameter in self.adapter_parameters]
        self.optimizer.zero_grad(set_to_none=True)
        loss, token_count = self._forward_loss(batch)
        loss.backward()
        for parameter in self.adapter_parameters:
            if parameter.grad is not None and not torch.isfinite(parameter.grad).all():
                self.optimizer.zero_grad(set_to_none=True)
                raise TrainingContractError("DoRA adapter gradient is non-finite")
        self.optimizer.step()
        if any(not torch.isfinite(parameter).all() for parameter in self.adapter_parameters):
            raise TrainingContractError("DoRA adapter parameter became non-finite")
        if self.scheduler is not None:
            self.scheduler.step()
        changed = sum(not torch.equal(old, new.detach()) for old, new in zip(before, self.adapter_parameters))
        if changed <= 0:
            raise TrainingContractError("DoRA optimizer step did not update any adapter parameter")
        self._verify_frozen_base(include_fingerprint=False)
        self.step_count += 1
        return {"loss": float(loss.detach().item()), "tokens_processed": float(token_count),
                "adapter_parameters_updated": float(changed), "optimizer_steps": float(self.step_count)}

    def evaluate(self, holdout_records: Sequence[Mapping[str, Any]], *, suite_id: str, split_id: str) -> MetricResult:
        if not holdout_records:
            raise TrainingContractError("private holdout records are required")
        batch = self.collator(holdout_records)
        self._assert_batch_binding(batch, "holdout")
        was_training = self.model.training
        self.model.eval()
        try:
            with torch.no_grad():
                loss, token_count = self._forward_loss(batch)
            self.last_eval_loss = float(loss.item())
            if self.last_eval_loss > 709.0:
                raise TrainingContractError("assistant-token loss is too large to produce a finite perplexity")
            perplexity = math.exp(self.last_eval_loss)
            return MetricResult("perplexity", perplexity, "minimize", suite_id, split_id, token_count)
        finally:
            self.model.train(was_training)

    def export_checkpoint(self, destination: Path) -> Mapping[str, Any]:
        if self.verified_data_binding is None or self.data_binding_sha256 is None or self.record_binding_sha256 is None:
            raise TrainingContractError("checkpoint export requires a verified dataset binding and record-set receipt")
        self._verify_frozen_base(include_fingerprint=True)
        payload = {
            "schema": _SCHEMA,
            "strategy_id": self.strategy_id,
            "config": self.config,
            "base_model_id": self.config["base_model_id"],
            "base_model_revision": self.config["base_model_revision"],
            "base_fingerprint": self.base_fingerprint,
            "tokenizer_sha256": self.config["tokenizer_sha256"],
            "verified_data_binding": self.verified_data_binding,
            "data_binding_sha256": self.data_binding_sha256,
            "record_binding_sha256": self.record_binding_sha256,
            "step_count": self.step_count,
            "adapter_state": adapter_state_dict(self.model),
            "optimizer_state": self.optimizer.state_dict(),
            "scheduler_state": self.scheduler.state_dict() if self.scheduler is not None else None,
        }
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            with destination.open("xb") as stream:
                torch.save(payload, stream)
        except FileExistsError as exc:
            raise TrainingContractError("DoRA checkpoint destination already exists; refusing to overwrite it") from exc
        checkpoint_sha256 = hashlib.sha256(destination.read_bytes()).hexdigest()
        return {"format": "torch_dora_aft_v1", "step_count": self.step_count,
                "base_fingerprint": self.base_fingerprint, "target_layers": list(self.target_layer_names),
                "sha256": checkpoint_sha256}

    def load_checkpoint(self, source: str | Path, *, expected_sha256: str) -> None:
        path = Path(source)
        if not path.is_file() or path.is_symlink():
            raise TrainingContractError("DoRA checkpoint must be an existing regular file")
        _require_sha256(expected_sha256, "expected checkpoint SHA-256")
        actual_sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual_sha256 != expected_sha256:
            raise TrainingContractError("DoRA checkpoint SHA-256 mismatch")
        payload = torch.load(path, map_location="cpu", weights_only=True)
        if not isinstance(payload, Mapping) or payload.get("schema") != _SCHEMA:
            raise TrainingContractError("unsupported DoRA checkpoint schema")
        self._verify_frozen_base(include_fingerprint=True)
        for key, expected in (("base_model_id", self.config["base_model_id"]),
                              ("base_model_revision", self.config["base_model_revision"]),
                              ("base_fingerprint", self.base_fingerprint),
                              ("tokenizer_sha256", self.config["tokenizer_sha256"])):
            if payload.get(key) != expected:
                raise TrainingContractError(f"DoRA checkpoint {key} does not match the active base model")
        if payload.get("config") != self.config:
            raise TrainingContractError("DoRA checkpoint configuration mismatch")
        if payload.get("verified_data_binding") != self.verified_data_binding or payload.get("data_binding_sha256") != self.data_binding_sha256:
            raise TrainingContractError("DoRA checkpoint dataset binding mismatch")
        if payload.get("record_binding_sha256") != self.record_binding_sha256:
            raise TrainingContractError("DoRA checkpoint verified record-set binding mismatch")
        step_count = payload.get("step_count")
        if isinstance(step_count, bool) or not isinstance(step_count, int) or step_count < 0:
            raise TrainingContractError("invalid checkpoint optimizer step count")
        if not isinstance(payload.get("optimizer_state"), Mapping):
            raise TrainingContractError("checkpoint optimizer state is missing or malformed")
        checkpoint_scheduler_state = payload.get("scheduler_state")
        if self.scheduler is not None and checkpoint_scheduler_state is None:
            raise TrainingContractError("scheduler state missing from checkpoint")
        if self.scheduler is None and checkpoint_scheduler_state is not None:
            raise TrainingContractError("checkpoint contains scheduler state but active strategy has no scheduler")
        load_adapter_state_dict(self.model, payload["adapter_state"])
        self.optimizer.load_state_dict(payload["optimizer_state"])
        if self.scheduler is not None:
            self.scheduler.load_state_dict(checkpoint_scheduler_state)
        self.step_count = step_count
        self._verify_frozen_base(include_fingerprint=True)

    def save_adapter(self, destination: str | Path) -> Mapping[str, Any]:
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if self.record_binding_sha256 is None:
            raise TrainingContractError("adapter export requires a verified record-set binding")
        self._verify_frozen_base(include_fingerprint=True)
        payload = {"schema": _SCHEMA, "base_model_id": self.config["base_model_id"],
                   "base_model_revision": self.config["base_model_revision"],
                   "base_fingerprint": self.base_fingerprint, "tokenizer_sha256": self.config["tokenizer_sha256"],
                   "config": self.config, "record_binding_sha256": self.record_binding_sha256,
                   "adapter_state": adapter_state_dict(self.model)}
        try:
            with destination.open("xb") as stream:
                torch.save(payload, stream)
        except FileExistsError as exc:
            raise TrainingContractError("DoRA adapter destination already exists; refusing to overwrite it") from exc
        return {"path": str(destination), "sha256": hashlib.sha256(destination.read_bytes()).hexdigest()}

    def load_adapter(self, source: str | Path, *, expected_sha256: str) -> None:
        path = Path(source)
        if not path.is_file() or path.is_symlink():
            raise TrainingContractError("DoRA adapter must be an existing regular file")
        _require_sha256(expected_sha256, "expected adapter SHA-256")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected_sha256:
            raise TrainingContractError("DoRA adapter SHA-256 mismatch")
        payload = torch.load(path, map_location="cpu", weights_only=True)
        if not isinstance(payload, Mapping) or payload.get("schema") != _SCHEMA:
            raise TrainingContractError("unsupported DoRA adapter schema")
        if payload.get("base_model_id") != self.config["base_model_id"] or payload.get("base_model_revision") != self.config["base_model_revision"]:
            raise TrainingContractError("adapter base model identity mismatch")
        if payload.get("base_fingerprint") != self.base_fingerprint or payload.get("tokenizer_sha256") != self.config["tokenizer_sha256"]:
            raise TrainingContractError("adapter base or tokenizer fingerprint mismatch")
        if payload.get("record_binding_sha256") != self.record_binding_sha256:
            raise TrainingContractError("adapter verified record-set binding mismatch")
        if payload.get("config") != self.config:
            raise TrainingContractError("adapter configuration mismatch")
        load_adapter_state_dict(self.model, payload["adapter_state"])
        self._verify_frozen_base(include_fingerprint=True)

    def merge_adapter(self) -> nn.Module:
        self._verify_frozen_base(include_fingerprint=True)
        return _replace_dora_layers(self.model, merge=True)

    def unload_adapter(self) -> nn.Module:
        return _replace_dora_layers(self.model, merge=False)


class PEFTDoRABackend:
    """Explicit optional PEFT backend; never silently substitutes for standalone DoRA."""

    @staticmethod
    def wrap(base_model: nn.Module, *, target_modules: Sequence[str], rank: int, alpha: float, dropout: float = 0.0):
        try:
            from peft import LoraConfig, get_peft_model
        except ImportError as exc:
            raise TrainingContractError("PEFT backend requested but peft is not installed") from exc
        config = LoraConfig(r=rank, lora_alpha=alpha, lora_dropout=dropout,
                            target_modules=list(target_modules), bias="none",
                            task_type="CAUSAL_LM", use_dora=True)
        wrapped = get_peft_model(base_model, config)
        trainable = [(name, parameter) for name, parameter in wrapped.named_parameters() if parameter.requires_grad]
        if not trainable:
            raise TrainingContractError("PEFT DoRA backend created no trainable parameters")
        if any(not any(marker in name for marker in ("lora_A", "lora_B", "lora_magnitude_vector")) for name, _ in trainable):
            raise TrainingContractError("PEFT DoRA backend exposed non-adapter trainable parameters")
        return wrapped
