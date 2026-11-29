"""Opt-in causal pretraining, supervised fine-tuning and DPO weight training.

No data is downloaded. Every run verifies an Ed25519-signed dataset manifest,
checks every dataset hash and deterministic split, and requires an explicit
weight-update authorization reference before optimizer steps can begin.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
from pathlib import Path
from typing import Any

try:
    from .guardrails import assert_training_split, iter_authorized_records, require_model_authorization, verify_signed_manifest, verify_signed_shard_manifest
except ImportError:  # direct script invocation from this directory
    from guardrails import assert_training_split, iter_authorized_records, require_model_authorization, verify_signed_manifest, verify_signed_shard_manifest



def tokenizer_digest(path: Path) -> str:
    names={"tokenizer.json","tokenizer_config.json","special_tokens_map.json",
           "added_tokens.json","vocab.json","merges.txt","tokenizer.model",
           "spiece.model","foundry-tokenizer-manifest.json"}
    files=sorted((item for item in path.rglob("*") if item.is_file() and item.name in names),
                 key=lambda item:item.relative_to(path).as_posix())
    if not files:
        raise ValueError("tokenizer directory has no recognized tokenizer artifacts")
    digest=hashlib.sha256()
    for item in files:
        digest.update(item.relative_to(path).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(item.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()

def safetensors_digest(folder: Path) -> str | None:
    """Hash a stable, unambiguous ordered list of weight filenames and bytes."""
    files = sorted(folder.glob("*.safetensors"), key=lambda item: item.name)
    if not files:
        return None
    digest = hashlib.sha256()
    for item in files:
        digest.update(item.name.encode("utf-8"))
        digest.update(b"\0")
        with item.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        digest.update(b"\0")
    return digest.hexdigest()


def load_recipe(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        recipe = json.loads(text)
    else:
        import yaml
        recipe = yaml.safe_load(text)
    if not isinstance(recipe, dict) or recipe.get("schema") != "dreamco.foundry.recipe.v1":
        raise ValueError("unsupported or missing DreamCo Foundry recipe schema")
    if not recipe.get("artifact_dir"):
        raise ValueError("recipe must declare artifact_dir")
    return recipe


def validated_preferences(records: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Only use verified lab-pass/teach-back responses against lab-failed responses."""
    result = []
    for row in records:
        if not all(isinstance(row.get(key), str) and row[key].strip()
                   for key in ("prompt", "chosen", "rejected")):
            continue
        chosen_ok = (
            row.get("chosen_status") == "LAB_PASSED"
            and row.get("teach_back_verified") is True
        )
        rejected_ok = row.get("rejected_status") == "LAB_FAILED"
        evidence_fields = (
            "sandbox_run_id", "rejected_sandbox_run_id", "grader_version",
            "test_suite_sha256", "rubric_sha256",
            "grader_attestation_sha256", "rejected_grader_attestation_sha256",
        )
        evidence_ok = all(
            isinstance(row.get(key), str) and row[key].strip()
            for key in evidence_fields
        )
        digest_fields = (
            "test_suite_sha256", "rubric_sha256",
            "grader_attestation_sha256", "rejected_grader_attestation_sha256",
        )
        evidence_ok = evidence_ok and all(
            len(row[key]) == 64 and all(char in "0123456789abcdef" for char in row[key])
            for key in digest_fields
        )
        if chosen_ok and rejected_ok and evidence_ok:
            result.append({
                "prompt": row["prompt"],
                "chosen": row["chosen"],
                "rejected": row["rejected"],
            })
    return result


def study_guide_sft_rows(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert signed clean-room lessons into user/assistant teaching examples."""
    rows = []
    for row in records:
        title = str(row.get("title") or "").strip()
        if not title:
            continue
        objectives = row.get("learning_objectives", [])
        if not isinstance(objectives, list):
            objectives = [str(objectives)]
        objectives_text = "\n".join(
            f"- {str(item).strip()}" for item in objectives if str(item).strip()
        )
        sections = [
            ("Learning objectives", objectives_text),
            ("Core concepts", str(row.get("core_concepts") or "").strip()),
            ("Worked examples", str(row.get("worked_examples") or "").strip()),
            ("Common pitfalls", str(row.get("common_pitfalls") or "").strip()),
        ]
        answer = "\n\n".join(
            f"{heading}:\n{content}" for heading, content in sections if content
        )
        if not answer:
            continue
        rows.append({"messages": [
            {
                "role": "system",
                "content": "You are Buddy, a careful technical instructor. Teach only from the supplied clean-room lesson and do not invent unsupported facts.",
            },
            {
                "role": "user",
                "content": f"Teach me {title}. Explain the objectives, core concepts, worked examples, and common pitfalls.",
            },
            {"role": "assistant", "content": answer},
        ]})
    return rows


def sft_rows(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for row in records:
        messages = row.get("messages")
        if not isinstance(messages, list) or not messages:
            continue
        if not any(
            isinstance(message, dict)
            and message.get("role") in {"assistant", "tool"}
            and isinstance(message.get("content"), str)
            and message["content"].strip()
            for message in messages
        ):
            continue
        rows.append({"messages": messages})
    return rows


def _load_runtime():
    try:
        import torch
        from torch.utils.data import Dataset
        from transformers import (
            AutoModelForCausalLM, AutoTokenizer, LlamaConfig, LlamaForCausalLM,
            Trainer, TrainingArguments,
        )
    except ImportError as exc:
        raise RuntimeError(
            "Install stages/05_model_foundry/requirements-foundry.txt to execute training"
        ) from exc
    return torch, Dataset, AutoModelForCausalLM, AutoTokenizer, LlamaConfig, LlamaForCausalLM, Trainer, TrainingArguments



def validate_parameter_count(actual: int, target: int, tolerance: float = 0.01) -> None:
    """Reject scratch architectures whose parameter count drifts beyond the recipe tolerance."""
    if target <= 0 or not 0 < tolerance <= 0.1:
        raise ValueError("parameter target and tolerance must be positive and bounded")
    if abs(actual - target) / target > tolerance:
        raise ValueError(
            f"scratch architecture has {actual:,} parameters; target is {target:,} "
            f"({tolerance:.1%} tolerance)"
        )

def _load_model(recipe: dict[str, Any], tokenizer, checkpoint: Path | None = None, manifest: dict[str, Any] | None = None):
    torch, _, AutoModelForCausalLM, _, LlamaConfig, LlamaForCausalLM, _, _ = _load_runtime()
    runtime = recipe.get("runtime", {})
    quantization = runtime.get("quantization", "none")
    load_kwargs = {"trust_remote_code": False, "use_safetensors": True, "torch_dtype": "auto"}
    if quantization not in {"none", "4bit"}:
        raise ValueError("runtime.quantization must be 'none' or '4bit'")
    if quantization == "4bit":
        if recipe.get("mode") == "scratch" or recipe.get("architecture", {}).get("adapter") != "lora":
            raise ValueError("4-bit QLoRA requires an open-weight base model and architecture.adapter='lora'")
        if not torch.cuda.is_available():
            raise RuntimeError("QLoRA requires a CUDA GPU worker; CPU fallback is not supported")
        try:
            from transformers import BitsAndBytesConfig
        except ImportError as exc:
            raise RuntimeError("QLoRA requires a Transformers build with BitsAndBytesConfig and bitsandbytes") from exc
        compute_dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        load_kwargs.update({
            "quantization_config": BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type=str(runtime.get("bnb_4bit_quant_type", "nf4")),
                bnb_4bit_use_double_quant=bool(runtime.get("bnb_4bit_use_double_quant", True)),
                bnb_4bit_compute_dtype=compute_dtype,
            ),
            "device_map": "auto",
        })
    if checkpoint and (checkpoint / "adapter_config.json").exists():
        base = recipe.get("base_model", {})
        model_id, revision = base.get("id"), base.get("revision")
        if not model_id or not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
            raise PermissionError("loading a LoRA checkpoint requires the pinned base model revision")
        require_model_authorization(manifest or {}, model_id, revision)
        base_model = AutoModelForCausalLM.from_pretrained(
            model_id, revision=revision, **load_kwargs,
        )
        if len(tokenizer) != base_model.get_input_embeddings().weight.shape[0]:
            base_model.resize_token_embeddings(len(tokenizer), mean_resizing=True)
        from peft import PeftModel
        model = PeftModel.from_pretrained(base_model, checkpoint, is_trainable=True)
    elif checkpoint:
        model = AutoModelForCausalLM.from_pretrained(
            checkpoint, trust_remote_code=False, use_safetensors=True
        )
    elif recipe.get("mode") == "scratch":
        arch = recipe.get("architecture", {})
        config = LlamaConfig(
            vocab_size=len(tokenizer),
            hidden_size=int(arch.get("hidden_size", 512)),
            intermediate_size=int(arch.get("intermediate_size", 1376)),
            num_hidden_layers=int(arch.get("layers", 8)),
            num_attention_heads=int(arch.get("attention_heads", 8)),
            max_position_embeddings=int(recipe.get("packing", {}).get("sequence_length", 1024)),
            tie_word_embeddings=True,
            bos_token_id=tokenizer.bos_token_id,
            eos_token_id=tokenizer.eos_token_id,
            pad_token_id=tokenizer.pad_token_id,
        )
        model = LlamaForCausalLM(config)
        target = int(arch.get("parameters_target", 45_000_000))
        actual = sum(parameter.numel() for parameter in model.parameters())
        validate_parameter_count(actual, target, tolerance=0.01)
        print(f"Initialized scratch model with {actual:,} parameters (target {target:,})")
    else:
        base = recipe.get("base_model", {})
        model_id = base.get("id")
        revision = base.get("revision")
        if not model_id or not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
            raise PermissionError("open-weight base model requires an exact 40-character reviewed commit SHA")
        require_model_authorization(manifest or {}, model_id, revision)
        model = AutoModelForCausalLM.from_pretrained(
            model_id, revision=revision, **load_kwargs,
        )
        if len(tokenizer) != model.get_input_embeddings().weight.shape[0]:
            model.resize_token_embeddings(len(tokenizer), mean_resizing=True)
    return model


class _PackedDataset:
    def __new__(cls, shard_paths: list[Path], sequence_length: int):
        torch, Dataset, *_ = _load_runtime()
        import numpy as np

        class DatasetImpl(Dataset):
            def __init__(self):
                self.sequence_length = sequence_length
                self.maps = [np.memmap(path, dtype=np.uint32, mode="r") for path in shard_paths]
                self.lengths = [len(item) // sequence_length for item in self.maps]
                self.total = sum(self.lengths)
                if not self.total:
                    raise ValueError("no complete packed training sequences were found")

            def __len__(self):
                return self.total

            def __getitem__(self, index):
                for array, count in zip(self.maps, self.lengths):
                    if index < count:
                        start = index * self.sequence_length
                        ids = torch.tensor(array[start:start + self.sequence_length].astype("int64"))
                        return {"input_ids": ids, "labels": ids.clone(), "attention_mask": torch.ones_like(ids)}
                    index -= count
                raise IndexError(index)
        return DatasetImpl()


def _sft_dataset(rows, tokenizer, max_length: int):
    torch, Dataset, *_ = _load_runtime()
    items = []
    role_tokens = {
        "system": "<|system|>", "user": "<|user|>",
        "assistant": "<|assistant|>", "tool": "<|tool_call|>",
    }
    for row in rows:
        input_ids, labels = [], []
        for message in row["messages"]:
            role = message.get("role")
            if role not in role_tokens:
                continue
            marker = tokenizer.encode(role_tokens[role], add_special_tokens=False)
            body = tokenizer.encode(str(message.get("content", "")), add_special_tokens=False)
            segment = marker + body
            if tokenizer.eos_token_id is not None:
                segment.append(tokenizer.eos_token_id)
            input_ids.extend(segment)
            labels.extend(segment if role in {"assistant", "tool"} else [-100] * len(segment))
        input_ids, labels = input_ids[:max_length], labels[:max_length]
        if any(value != -100 for value in labels):
            items.append((input_ids, labels))
    if not items:
        raise ValueError("no SFT examples contain assistant/tool targets after loss masking")

    class DatasetImpl(Dataset):
        def __len__(self):
            return len(items)

        def __getitem__(self, index):
            ids, target = items[index]
            tensor = torch.tensor(ids, dtype=torch.long)
            return {
                "input_ids": tensor,
                "labels": torch.tensor(target, dtype=torch.long),
                "attention_mask": torch.ones_like(tensor),
            }
    return DatasetImpl()


def _collate(batch, tokenizer):
    import torch
    pad_id = tokenizer.pad_token_id
    if pad_id is None:
        pad_id = tokenizer.eos_token_id
    width = max(item["input_ids"].shape[0] for item in batch)
    ids, labels, masks = [], [], []
    for item in batch:
        n = width - item["input_ids"].shape[0]
        ids.append(torch.nn.functional.pad(item["input_ids"], (0, n), value=pad_id))
        labels.append(torch.nn.functional.pad(item["labels"], (0, n), value=-100))
        masks.append(torch.nn.functional.pad(item["attention_mask"], (0, n), value=0))
    return {
        "input_ids": torch.stack(ids),
        "labels": torch.stack(labels),
        "attention_mask": torch.stack(masks),
    }


def _training_args(output: Path, stage_cfg: dict[str, Any], recipe: dict[str, Any], *, eval_enabled=False):
    _, _, _, _, _, _, _, TrainingArguments = _load_runtime()
    return TrainingArguments(
        output_dir=str(output),
        num_train_epochs=float(stage_cfg.get("epochs", 1)),
        per_device_train_batch_size=int(stage_cfg.get("batch_size", 1)),
        gradient_accumulation_steps=int(stage_cfg.get("grad_accum_steps", 1)),
        learning_rate=float(stage_cfg.get("learning_rate", 1e-4)),
        warmup_ratio=float(stage_cfg.get("warmup_ratio", 0.03)),
        weight_decay=float(stage_cfg.get("weight_decay", 0.01)),
        logging_steps=10,
        optim=stage_cfg.get("optimizer", recipe.get("runtime", {}).get("optimizer", "adamw_torch")),
        gradient_checkpointing=bool(stage_cfg.get("gradient_checkpointing", recipe.get("runtime", {}).get("gradient_checkpointing", True))),
        torch_compile=bool(stage_cfg.get("torch_compile", recipe.get("runtime", {}).get("torch_compile", False))),
        dataloader_num_workers=int(stage_cfg.get("dataloader_num_workers", recipe.get("runtime", {}).get("dataloader_num_workers", 0))),
        save_strategy="epoch",
        eval_strategy="epoch" if eval_enabled else "no",
        report_to="none",
        seed=int(recipe.get("seed", 42)),
        remove_unused_columns=False,
        save_safetensors=True,
    )


def execute_stage(stage: str, recipe: dict[str, Any], manifest: dict[str, Any],
                  tokenizer_path: Path, shard_dir: Path | None, checkpoint: Path | None,
                  output: Path, shard_payload: dict[str, Any] | None = None) -> Path:
    torch, _, AutoModelForCausalLM, AutoTokenizer, _, _, Trainer, _ = _load_runtime()
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_path, trust_remote_code=False)
    model = _load_model(recipe, tokenizer, checkpoint, manifest)
    adapter = recipe.get("architecture", {}).get("adapter")
    if adapter == "lora" and stage in {"pretrain", "sft", "dpo"} and not hasattr(model, "peft_config"):
        try:
            from peft import LoraConfig, get_peft_model
        except ImportError as exc:
            raise RuntimeError("LoRA recipe requires peft") from exc
        tokenizer_manifest_path = tokenizer_path / "foundry-tokenizer-manifest.json"
        tokenizer_manifest = json.loads(tokenizer_manifest_path.read_text(encoding="utf-8")) if tokenizer_manifest_path.exists() else {}
        trainable_token_ids = tokenizer_manifest.get("trainable_token_ids", [])
        lora_kwargs = {
            "r": int(recipe["architecture"].get("rank", 16)),
            "lora_alpha": int(recipe["architecture"].get("alpha", 32)),
            "lora_dropout": float(recipe["architecture"].get("dropout", 0.05)),
            "bias": "none", "task_type": "CAUSAL_LM",
            "use_dora": bool(recipe["architecture"].get("use_dora", False)),
            "target_modules": ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
        }
        if trainable_token_ids:
            lora_kwargs["trainable_token_indices"] = {
                "embed_tokens": trainable_token_ids,
                "lm_head": trainable_token_ids,
            }
        if getattr(model, "is_loaded_in_4bit", False):
            try:
                from peft import prepare_model_for_kbit_training
            except ImportError as exc:
                raise RuntimeError("QLoRA requires PEFT prepare_model_for_kbit_training") from exc
            model = prepare_model_for_kbit_training(
                model,
                use_gradient_checkpointing=bool(recipe.get("runtime", {}).get("gradient_checkpointing", True)),
            )
        try:
            lora_config = LoraConfig(**lora_kwargs)
        except TypeError as exc:
            if trainable_token_ids:
                raise RuntimeError("installed PEFT lacks sparse trainable-token support; refusing to freeze new domain embeddings") from exc
            raise
        model = get_peft_model(model, lora_config)

    output.mkdir(parents=True, exist_ok=True)
    if stage == "pretrain":
        if shard_dir is None:
            raise ValueError("pretrain requires --token-shards pointing to pack_tokens.py output")
        if not shard_payload:
            raise PermissionError("pretraining requires a verified signed train-shard entry")
        train_entries = shard_payload.get("train")
        if isinstance(train_entries, dict):
            train_entries = [train_entries]
        if not isinstance(train_entries, list) or not train_entries or any(
            not item.get("_resolved_path") for item in train_entries
        ):
            raise PermissionError("pretraining requires verified signed train-shard entries")
        shard_paths = [Path(item["_resolved_path"]) for item in train_entries]
        if any(not path.is_file() for path in shard_paths):
            raise FileNotFoundError("one or more verified train shards are missing")
        dataset = _PackedDataset(shard_paths, int(recipe["packing"]["sequence_length"]))
        validation_entries = shard_payload.get("validation")
        if isinstance(validation_entries, dict):
            validation_entries = [validation_entries]
        validation_paths = [
            Path(item["_resolved_path"]) for item in (validation_entries or [])
            if item.get("_resolved_path")
        ]
        validation_dataset = (
            _PackedDataset(validation_paths, int(recipe["packing"]["sequence_length"]))
            if validation_paths else None
        )
        cfg = recipe.get("pretrain", {})
        trainer = Trainer(
            model=model, args=_training_args(output, cfg, recipe, eval_enabled=validation_dataset is not None),
            train_dataset=dataset, eval_dataset=validation_dataset,
            data_collator=lambda batch: _collate(batch, tokenizer),
        )
    elif stage == "sft":
        guide_records = list(iter_authorized_records(manifest, categories={"study_guides"}, splits={"train"}))
        trajectory_records = list(iter_authorized_records(manifest, categories={"verified_trajectories"}, splits={"train"}))
        rows = study_guide_sft_rows(guide_records) + sft_rows(trajectory_records)
        dataset = _sft_dataset(rows, tokenizer, int(recipe.get("sft", {}).get("max_seq_length", 2048)))
        cfg = recipe.get("sft", {})
        trainer = Trainer(
            model=model, args=_training_args(output, cfg, recipe),
            train_dataset=dataset, data_collator=lambda batch: _collate(batch, tokenizer),
        )
    else:
        records = list(iter_authorized_records(manifest, categories={"verified_preferences"}, splits={"train"}))
        pairs = validated_preferences(records)
        if not pairs:
            raise ValueError("DPO requires chosen LAB_PASSED + TEACH_BACK_VERIFIED and rejected LAB_FAILED pairs")
        try:
            from datasets import Dataset as HFDataset
            from trl import DPOConfig, DPOTrainer
        except ImportError as exc:
            raise RuntimeError("DPO stage requires datasets and trl") from exc
        cfg = recipe.get("dpo", {})
        args = DPOConfig(
            output_dir=str(output),
            num_train_epochs=float(cfg.get("epochs", 1)),
            per_device_train_batch_size=int(cfg.get("batch_size", 1)),
            gradient_accumulation_steps=int(cfg.get("grad_accum_steps", 1)),
            learning_rate=float(cfg.get("learning_rate", 5e-6)),
            beta=float(cfg.get("beta", 0.1)),
            logging_steps=10, save_strategy="epoch", report_to="none",
            seed=int(recipe.get("seed", 42)),
        )
        trainer = DPOTrainer(
            model=model, args=args, train_dataset=HFDataset.from_list(pairs),
            processing_class=tokenizer,
        )
    from transformers import TrainerCallback

    class FoundryProgressCallback(TrainerCallback):
        def __init__(self):
            self.status_path = output / "run-status.json"

        def write_status(self, status: str, progress: int, state=None, *, weights_updated=False):
            payload = {
                "schema": "dreamco.foundry.run_status.v1",
                "run_id": os.getenv("GITHUB_RUN_ID"),
                "run_url": (
                    f"{os.getenv('GITHUB_SERVER_URL', 'https://github.com')}/"
                    f"{os.getenv('GITHUB_REPOSITORY', '')}/actions/runs/{os.getenv('GITHUB_RUN_ID', '')}"
                    if os.getenv("GITHUB_RUN_ID") and os.getenv("GITHUB_REPOSITORY") else None
                ),
                "artifacts": ([
                    {
                        "name": "Training checkpoint and progress artifacts",
                        "url": (
                            f"{os.getenv('GITHUB_SERVER_URL', 'https://github.com')}/"
                            f"{os.getenv('GITHUB_REPOSITORY')}/actions/runs/{os.getenv('GITHUB_RUN_ID')}"
                        ),
                    }
                ] if os.getenv("GITHUB_RUN_ID") and os.getenv("GITHUB_REPOSITORY") else []),
                "stage": stage,
                "division_id": recipe.get("division_id"),
                "status": status,
                "progress_percent": max(0, min(100, int(progress))),
                "global_step": int(getattr(state, "global_step", 0) or 0),
                "max_steps": int(getattr(state, "max_steps", 0) or 0),
                "training_started": True,
                "weights_updated": bool(weights_updated),
                "independent_verification": "NOT_YET_ATTESTED",
            }
            temporary = self.status_path.with_suffix(".tmp")
            temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            temporary.replace(self.status_path)

        def on_train_begin(self, args, state, control, **kwargs):
            self.write_status("running", 0, state)

        def on_step_end(self, args, state, control, **kwargs):
            maximum = max(int(getattr(state, "max_steps", 0) or 0), 1)
            progress = min(95, int(int(state.global_step) / maximum * 95))
            self.write_status("running", progress, state)

        def on_train_end(self, args, state, control, **kwargs):
            self.write_status("saving_artifacts", 96, state)

    progress_callback = FoundryProgressCallback()
    trainer.add_callback(progress_callback)
    try:
        trainer.train()
        trainer.save_model(str(output))
        tokenizer.save_pretrained(output)
    except Exception:
        progress_callback.write_status("failed", 0, weights_updated=False)
        raise
    tokenizer_manifest_source = tokenizer_path / "foundry-tokenizer-manifest.json"
    if tokenizer_manifest_source.is_file():
        shutil.copy2(tokenizer_manifest_source, output / tokenizer_manifest_source.name)
    summary = {
        "schema": "dreamco.foundry.checkpoint.v1",
        "stage": stage,
        "checkpoint_dir": str(output),
        "checkpoint_sha256": safetensors_digest(output),
        "adapter_config_sha256": (
            hashlib.sha256((output / "adapter_config.json").read_bytes()).hexdigest()
            if (output / "adapter_config.json").is_file() else None
        ),
        "source_manifest_sha256": manifest.get("_source_manifest_sha256"),
        "recipe_sha256": manifest.get("_recipe_sha256"),
        "tokenizer_sha256": manifest.get("_tokenizer_sha256"),
        "shard_manifest_sha256": manifest.get("_shard_manifest_sha256"),
        "authorization_reference_sha256": manifest.get("_authorization_reference_sha256"),
        "base_model_id": manifest.get("_base_model_id"),
        "base_model_revision": manifest.get("_base_model_revision"),
        "license_evidence_id": manifest.get("_base_model_license_evidence_id"),
        "run_name": recipe.get("run_name"),
        "division_id": recipe.get("division_id"),
        "training_split": "train",
        "holdout_used_for_training": False,
        "weight_updates_started": True,
    }
    (output / "checkpoint_manifest.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    progress_callback.write_status("completed", 100, weights_updated=True)
    return output


def main():
    parser = argparse.ArgumentParser(description="DreamCo opt-in PT/CPT, SFT and DPO weight trainer")
    parser.add_argument("--stage", choices=["pretrain", "sft", "dpo", "all"], required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--signature", type=Path, required=True)
    parser.add_argument("--public-key", type=Path, required=True)
    parser.add_argument("--recipe", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--token-shards", type=Path)
    parser.add_argument("--shard-manifest", type=Path)
    parser.add_argument("--shard-signature", type=Path)
    parser.add_argument("--input-checkpoint", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--execute", action="store_true", help="actually run optimizer steps")
    parser.add_argument("--authorize-weight-updates", action="store_true")
    parser.add_argument("--authorization-reference")
    args = parser.parse_args()

    recipe = load_recipe(args.recipe)
    manifest = verify_signed_manifest(args.manifest, args.signature, args.public_key, verify_dataset_hashes=False)
    manifest["_recipe_sha256"] = hashlib.sha256(args.recipe.read_bytes()).hexdigest()
    manifest["_tokenizer_sha256"] = tokenizer_digest(args.tokenizer)
    manifest["_shard_manifest_sha256"] = (
        hashlib.sha256(args.shard_manifest.read_bytes()).hexdigest()
        if args.shard_manifest and args.shard_manifest.is_file() else None
    )
    if recipe.get("mode") != "scratch":
        base = recipe.get("base_model", {})
        model_auth = require_model_authorization(manifest, base.get("id"), base.get("revision"))
        manifest["_base_model_id"] = base.get("id")
        manifest["_base_model_revision"] = base.get("revision")
        manifest["_base_model_license_evidence_id"] = model_auth["license_evidence_id"]
    stages = (
        [name for name in ("pretrain", "sft", "dpo") if recipe.get(name, {}).get("enabled", True)]
        if args.stage == "all" else [args.stage]
    )
    if not stages:
        raise ValueError("recipe has no enabled training stages")
    categories = {
        "pretrain": {"study_guides", "verified_trajectories", "general_replay"},
        "sft": {"study_guides", "verified_trajectories"},
        "dpo": {"verified_preferences"},
    }
    counts = {
        stage: sum(1 for _ in iter_authorized_records(manifest, categories=categories[stage], splits={"train"}))
        for stage in stages
    }
    if any(counts[stage] == 0 for stage in stages):
        raise ValueError(f"no signed, authorized train records for requested stages: {counts}")
    shard_payload = None
    if "pretrain" in stages:
        if not args.shard_manifest or not args.shard_signature or not args.token_shards:
            raise PermissionError("pretraining requires a policy-signed shard manifest and --token-shards directory")
        shard_payload = verify_signed_shard_manifest(
            args.shard_manifest, args.shard_signature, args.manifest, args.signature, args.public_key
        )
        if shard_payload.get("sequence_length") != int(recipe["packing"]["sequence_length"]):
            raise ValueError("signed token-shard sequence_length does not match the selected training recipe")
        if args.token_shards.resolve() != args.shard_manifest.parent.resolve():
            raise PermissionError("--token-shards must be the directory containing the verified signed shard manifest")
        train_entries = shard_payload.get("train")
        if isinstance(train_entries, dict):
            train_entries = [train_entries]
        validation_entries = shard_payload.get("validation")
        if isinstance(validation_entries, dict):
            validation_entries = [validation_entries]
        all_shard_entries = list(train_entries or []) + list(validation_entries or [])
        if not train_entries:
            raise ValueError("signed shard manifest has no train shard")
        shard_limit = int(recipe["packing"].get("shard_size_tokens", 5_000_000))
        if int(shard_payload.get("shard_size_tokens", 0)) != shard_limit:
            raise ValueError("signed shard manifest shard_size_tokens does not match the recipe")
        if any(int(item.get("tokens", 0)) > shard_limit for item in all_shard_entries):
            raise ValueError("signed token shard exceeds the recipe shard_size_tokens limit")

    if not args.execute:
        summary = {
            "schema": "dreamco.foundry.training_preflight.v1",
            "stages": stages, "authorized_train_records": counts,
            "excluded_splits": ["validation", "holdout"],
            "weight_updates_started": False,
            "next_step": "Review the signed dataset and recipe, then pass --execute, --authorize-weight-updates and an approval reference.",
        }
        print(json.dumps(summary, sort_keys=True))
        return
    if not args.authorize_weight_updates or not args.authorization_reference:
        raise PermissionError("optimizer steps require --authorize-weight-updates and --authorization-reference")
    if not args.authorization_reference.strip():
        raise PermissionError("authorization reference must be non-empty")
    manifest["_authorization_reference_sha256"] = hashlib.sha256(
        args.authorization_reference.strip().encode("utf-8")
    ).hexdigest()

    active = args.input_checkpoint
    if stages[0] in {"sft", "dpo"} and active is None:
        previous = "pretrain" if stages[0] == "sft" else "sft"
        candidate = Path(recipe["artifact_dir"]) / "checkpoints" / previous
        if candidate.exists():
            active = candidate
        elif stages[0] == "sft" and recipe.get("mode") != "scratch":
            # Open-weight SFT-only recipes may attach a fresh adapter directly to
            # the pinned, signed-authorized base model without a CPT checkpoint.
            active = None
        else:
            raise ValueError(f"{stages[0]} requires --input-checkpoint or an existing {previous} checkpoint")
    for stage in stages:
        if args.output and len(stages) > 1:
            target = args.output / stage
        else:
            target = args.output or (Path(recipe["artifact_dir"]) / "checkpoints" / stage)
        active = execute_stage(stage, recipe, manifest, args.tokenizer, args.token_shards, active, target, shard_payload=shard_payload)
    print(json.dumps({"stages_completed": stages, "final_checkpoint": str(active)}, sort_keys=True))


if __name__ == "__main__":
    main()
