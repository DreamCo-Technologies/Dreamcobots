"""Build a tokenizer from signed, commercially cleared train records.

The default scratch backend learns deterministic byte-level BPE merges from
the signed train split while retaining complete UTF-8 byte fallback. It has no
Hugging Face or remote-service dependency. Hugging Face interoperability is
an explicit optional backend.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from .guardrails import (
        iter_authorized_records,
        require_model_authorization,
        require_network_namespace_isolation,
        verify_signed_manifest,
    )
    from .local_byte_tokenizer import SPECIAL_TOKENS as LOCAL_SPECIAL_TOKENS
    from .local_byte_tokenizer import LocalByteTokenizer
    from .run_ticket import verify_run_ticket
except ImportError:
    from guardrails import (
        iter_authorized_records,
        require_model_authorization,
        require_network_namespace_isolation,
        verify_signed_manifest,
    )
    from local_byte_tokenizer import SPECIAL_TOKENS as LOCAL_SPECIAL_TOKENS
    from local_byte_tokenizer import LocalByteTokenizer
    from run_ticket import verify_run_ticket

SPECIAL_TOKENS = LOCAL_SPECIAL_TOKENS


def corpus(manifest, division_id=None, split="train"):
    """Yield byte-preserved text from exactly the requested split; deduplicate exact content."""
    seen = set()
    categories = (
        {"holdout_benchmarks"}
        if split == "holdout"
        else {"study_guides", "verified_trajectories", "general_replay"}
    )
    for row in iter_authorized_records(
        manifest, categories=categories, splits={split}, division_id=division_id
    ):
        fields = [
            row.get("title", ""),
            row.get("core_concepts", ""),
            row.get("worked_examples", ""),
            row.get("content", ""),
        ]
        objectives = row.get("learning_objectives", [])
        if isinstance(objectives, list):
            fields.extend(str(value) for value in objectives)
        candidates = ["\n\n".join(str(value) for value in fields if value)]
        for message in row.get("messages", []):
            if message.get("role") in {"assistant", "tool"} and message.get("content"):
                candidates.append(str(message["content"]))
        for candidate in candidates:
            if not candidate.strip():
                continue
            digest = hashlib.sha256(candidate.encode("utf-8")).digest()
            if digest in seen:
                continue
            seen.add(digest)
            yield candidate


def _bounded_training_corpus(manifest, division_id, max_token_budget):
    """Use UTF-8 bytes as a conservative upper bound for the signed token budget."""
    if (
        isinstance(max_token_budget, bool)
        or not isinstance(max_token_budget, int)
        or max_token_budget < 1
    ):
        raise ValueError("max-token-budget must be a positive integer")
    stats = {"records": 0, "utf8_bytes": 0}

    def rows():
        for text in corpus(manifest, division_id, split="train"):
            remaining = max_token_budget - stats["utf8_bytes"]
            if remaining <= 0:
                break
            raw = text.encode("utf-8")[:remaining]
            text = raw.decode("utf-8", errors="ignore")
            if not text:
                break
            stats["records"] += 1
            stats["utf8_bytes"] += len(text.encode("utf-8"))
            yield text
            if stats["utf8_bytes"] >= max_token_budget:
                break

    return rows(), stats


def _evaluate_holdout(tokenizer, manifest, division_id, max_token_budget):
    """Evaluate BPE coverage on the private holdout without fitting on it."""
    records = byte_count = token_count = unknown_count = 0
    for text in corpus(manifest, division_id, split="holdout"):
        encoded_bytes = len(text.encode("utf-8"))
        byte_count += encoded_bytes
        if byte_count > max_token_budget:
            raise ValueError(
                "private holdout exceeds the signed tokenizer evaluation budget"
            )
        encoded = tokenizer.encode(text)
        records += 1
        token_count += len(encoded)
        unknown_count += sum(token_id == tokenizer.unk_token_id for token_id in encoded)
    if records < 1 or byte_count < 1 or token_count < 1:
        raise ValueError("signed private holdout contains no tokenizer evaluation text")
    return {
        "records": records,
        "utf8_bytes": byte_count,
        "token_count": token_count,
        "tokens_per_byte": token_count / byte_count,
        "bytes_per_token": byte_count / token_count,
        "unknown_token_count": unknown_count,
        "holdout_used_for_training": False,
        "complete": True,
    }


def _dataset_lineage(manifest, division_id, categories):
    rows = []
    for item in manifest.get("datasets", []):
        if (
            item.get("division_id") != division_id
            or item.get("category") not in categories
        ):
            continue
        rows.append(
            {
                "dataset_id": item["dataset_id"],
                "category": item["category"],
                "sha256": item["sha256"],
                "license_tier": item["license_tier"],
                "policy_decision_id": item["policy_decision_id"],
            }
        )
    return sorted(rows, key=lambda row: row["dataset_id"])


def _tokenizer_file_hashes(directory: Path) -> dict[str, str]:
    names = {
        "tokenizer.json",
        "tokenizer_config.json",
        "special_tokens_map.json",
        "added_tokens.json",
        "vocab.json",
        "merges.txt",
        "tokenizer.model",
        "spiece.model",
    }
    files = sorted(
        (
            path
            for path in directory.rglob("*")
            if path.is_file() and path.name in names
        ),
        key=lambda path: path.relative_to(directory).as_posix(),
    )
    if not files:
        raise ValueError("tokenizer output contains no recognized tokenizer files")
    hashes = {}
    for path in files:
        relative = path.relative_to(directory).as_posix()
        hashes[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


def _artifact_digest(file_hashes: dict[str, str]) -> str:
    payload = json.dumps(file_hashes, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _training_code_hashes() -> dict[str, str]:
    paths = {
        "train_tokenizer.py": Path(__file__).resolve(),
        "local_byte_tokenizer.py": Path(__file__)
        .with_name("local_byte_tokenizer.py")
        .resolve(),
        "byte_bpe_trainer.py": ROOT / "buddy" / "learning" / "byte_bpe_trainer.py",
    }
    return {
        name: hashlib.sha256(path.read_bytes()).hexdigest()
        for name, path in paths.items()
    }


def _runtime_versions() -> dict[str, str]:
    return {
        "python": platform.python_version(),
        "cryptography": importlib.metadata.version("cryptography"),
    }


def main():
    parser = argparse.ArgumentParser(
        description="DreamCo signed-data tokenizer trainer"
    )
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--signature", type=Path, required=True)
    parser.add_argument("--public-key", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=["scratch", "extend"], default="scratch")
    parser.add_argument(
        "--backend",
        choices=["local_byte", "huggingface"],
        default="local_byte",
        help="local_byte is dependency-free; huggingface is optional interoperability",
    )
    parser.add_argument("--vocab-size", type=int, default=512)
    parser.add_argument("--base-model")
    parser.add_argument("--base-revision")
    parser.add_argument("--run-ticket", type=Path, required=True)
    parser.add_argument("--run-ticket-signature", type=Path, required=True)
    parser.add_argument("--run-ticket-public-key", type=Path, required=True)
    parser.add_argument("--expected-commit-sha", required=True)
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--division-id", required=True)
    parser.add_argument("--backbone-id", required=True)
    parser.add_argument("--backbone-revision", required=True)
    parser.add_argument("--max-token-budget", type=int, required=True)
    args = parser.parse_args()
    require_network_namespace_isolation()
    if args.backend == "local_byte":
        if args.mode != "scratch":
            raise ValueError(
                "the native byte tokenizer supports scratch mode only; use the optional Hugging Face backend for extension"
            )
        if args.vocab_size < len(LOCAL_SPECIAL_TOKENS) + 256 or args.vocab_size > 65536:
            raise ValueError(
                "vocab-size must be between the special-token/byte minimum and 65536"
            )
        manifest = verify_signed_manifest(
            args.manifest, args.signature, args.public_key, verify_dataset_hashes=False
        )
        verify_run_ticket(
            args.run_ticket,
            args.run_ticket_signature,
            args.run_ticket_public_key,
            args.manifest,
            Path(__file__).resolve().parents[2]
            / "config"
            / "buddy-teacher-permissions.json",
            expected_run_mode="tokenizer_build",
            expected_model_id=args.model_id,
            expected_division_id=args.division_id,
            expected_backbone_id=args.backbone_id,
            expected_backbone_revision=args.backbone_revision,
            expected_commit_sha=args.expected_commit_sha,
            max_token_budget=args.max_token_budget,
        )
        args.output.mkdir(parents=True, exist_ok=True)
        train_rows, train_stats = _bounded_training_corpus(
            manifest, args.division_id, args.max_token_budget
        )
        from buddy.learning.byte_bpe_trainer import train_byte_bpe

        learned = train_byte_bpe(
            (text.encode("utf-8") for text in train_rows),
            vocab_size=args.vocab_size - len(LOCAL_SPECIAL_TOKENS),
        )
        expected_byte_vocab = args.vocab_size - len(LOCAL_SPECIAL_TOKENS)
        if learned["vocab_size"] != expected_byte_vocab:
            raise ValueError(
                f"signed train corpus learned {learned['vocab_size']} byte-BPE entries; "
                f"exactly {expected_byte_vocab} are required"
            )
        tokenizer = LocalByteTokenizer(args.vocab_size, merges=learned["merges"])
        tokenizer.save_pretrained(args.output)
        holdout = _evaluate_holdout(
            tokenizer, manifest, args.division_id, args.max_token_budget
        )
        tokenizer_path = args.output / "tokenizer.json"
        tokenizer_files = _tokenizer_file_hashes(args.output)
        training_lineage = _dataset_lineage(
            manifest,
            args.division_id,
            {"study_guides", "verified_trajectories", "general_replay"},
        )
        holdout_lineage = _dataset_lineage(
            manifest, args.division_id, {"holdout_benchmarks"}
        )
        if not training_lineage or not holdout_lineage:
            raise ValueError(
                "tokenizer artifact requires signed training and separate holdout dataset lineage"
            )
        metadata = {
            "schema": "dreamco.foundry.tokenizer_artifact.v1",
            "backend": "dreamco_local_byte",
            "algorithm": "deterministic_byte_level_bpe_with_byte_fallback",
            "algorithm_version": "1.0.0",
            "mode": "scratch",
            "vocab_size": len(tokenizer),
            "division_id": args.division_id,
            "source_manifest_sha256": hashlib.sha256(
                args.manifest.read_bytes()
            ).hexdigest(),
            "training_splits": ["train"],
            "excluded_splits": ["validation", "holdout"],
            "normalization": {
                "corpus": "preserve_original_utf8_case_and_whitespace_exact_dedup",
                "tokenizer": "identity",
            },
            "policy_decisions": sorted(
                {
                    item["policy_decision_id"]
                    for item in manifest["datasets"]
                    if item.get("division_id") == args.division_id
                }
            ),
            "training_dataset_lineage": training_lineage,
            "holdout_dataset_lineage": holdout_lineage,
            "training_split_manifest_sha256": hashlib.sha256(
                json.dumps(
                    training_lineage, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")
            ).hexdigest(),
            "holdout_split_manifest_sha256": hashlib.sha256(
                json.dumps(
                    holdout_lineage, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")
            ).hexdigest(),
            "special_tokens": LOCAL_SPECIAL_TOKENS,
            "special_tokens_sha256": hashlib.sha256(
                json.dumps(LOCAL_SPECIAL_TOKENS, separators=(",", ":")).encode("utf-8")
            ).hexdigest(),
            "learned_token_count": len(learned["merges"]),
            "learned_token_ids": list(
                range(len(LOCAL_SPECIAL_TOKENS) + 256, len(tokenizer))
            ),
            "trainable_token_ids": list(range(len(tokenizer))),
            "mean_initialize_new_embeddings": False,
            "tokenizer_learned_from_corpus": True,
            "training_corpus_records": train_stats["records"],
            "training_corpus_utf8_bytes": train_stats["utf8_bytes"],
            "signed_token_budget": args.max_token_budget,
            "budget_unit": "utf8_bytes_conservative_upper_bound_for_token_count",
            "seed": None,
            "seed_policy": "not_applicable_deterministic_bpe_pair_frequency_then_lexical_tie_break_v1",
            "training_code_sha256": _training_code_hashes(),
            "runtime_versions": _runtime_versions(),
            "holdout_evaluation": holdout,
            "tokenizer_sha256": tokenizer_files.get("tokenizer.json"),
            "tokenizer_files_sha256": tokenizer_files,
            "tokenizer_artifact_sha256": _artifact_digest(tokenizer_files),
            "rollback_policy": {
                "previous_signed_artifacts_are_immutable": True,
                "restore_by_tokenizer_artifact_sha256": True,
                "retokenize_all_bound_datasets": True,
                "invalidate_incompatible_checkpoints": True,
            },
            "network_access": "denied",
            "network_isolation_verified": True,
            "huggingface_dependency": False,
        }
        if train_stats["records"] < 1 or not learned["merges"]:
            raise ValueError(
                "signed local tokenizer corpus did not produce learned BPE merges"
            )
        (args.output / "foundry-tokenizer-manifest.json").write_text(
            json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "status": "LOCAL_BYTE_BPE_TOKENIZER_TRAINED",
                    "vocab_size": len(tokenizer),
                    "learned_token_count": len(learned["merges"]),
                    "training_corpus_records": train_stats["records"],
                    "holdout_evaluation": holdout,
                    "tokenizer_sha256": metadata["tokenizer_sha256"],
                    "network_access": "denied",
                    "huggingface_dependency": False,
                },
                sort_keys=True,
            )
        )
        return
    if args.vocab_size < 256:
        raise ValueError("vocab-size must be at least 256")
    manifest = verify_signed_manifest(
        args.manifest, args.signature, args.public_key, verify_dataset_hashes=False
    )
    verify_run_ticket(
        args.run_ticket,
        args.run_ticket_signature,
        args.run_ticket_public_key,
        args.manifest,
        Path(__file__).resolve().parents[2]
        / "config"
        / "buddy-teacher-permissions.json",
        expected_run_mode="tokenizer_build",
        expected_model_id=args.model_id,
        expected_division_id=args.division_id,
        expected_backbone_id=args.backbone_id,
        expected_backbone_revision=args.backbone_revision,
        expected_commit_sha=args.expected_commit_sha,
        max_token_budget=args.max_token_budget,
    )
    args.output.mkdir(parents=True, exist_ok=True)

    if args.mode == "scratch":
        from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers
        from transformers import PreTrainedTokenizerFast

        tokenizer = Tokenizer(models.BPE(unk_token="<|unk|>"))
        tokenizer.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
        tokenizer.decoder = decoders.ByteLevel()
        trainer = trainers.BpeTrainer(
            vocab_size=args.vocab_size,
            min_frequency=2,
            special_tokens=SPECIAL_TOKENS,
            initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
        )
        tokenizer.train_from_iterator(
            corpus(manifest, args.division_id), trainer=trainer
        )
        hf_tokenizer = PreTrainedTokenizerFast(
            tokenizer_object=tokenizer,
            unk_token="<|unk|>",
            pad_token="<|pad|>",
            bos_token="<|bos|>",
            eos_token="<|eos|>",
            additional_special_tokens=SPECIAL_TOKENS[4:],
        )
    else:
        if (
            not args.base_model
            or not isinstance(args.base_revision, str)
            or not re.fullmatch(r"[0-9a-f]{40}", args.base_revision)
        ):
            raise PermissionError(
                "tokenizer extension requires a base model and exact reviewed 40-character commit SHA"
            )
        require_model_authorization(manifest, args.base_model, args.base_revision)
        from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers
        from transformers import AutoTokenizer

        base_tokenizer = AutoTokenizer.from_pretrained(
            args.base_model,
            revision=args.base_revision,
            trust_remote_code=False,
            use_fast=True,
            local_files_only=True,
        )
        if not base_tokenizer.is_fast:
            raise ValueError(
                "base tokenizer must be fast to preserve its existing vocabulary IDs"
            )
        # Learn domain BPE pieces separately, then append only missing tokens.
        # This preserves every existing base-token ID and embedding row.
        domain_tokenizer = Tokenizer(models.BPE(unk_token="<|unk|>"))
        domain_tokenizer.pre_tokenizer = pre_tokenizers.ByteLevel(
            add_prefix_space=False
        )
        domain_tokenizer.decoder = decoders.ByteLevel()
        domain_trainer = trainers.BpeTrainer(
            vocab_size=args.vocab_size,
            min_frequency=2,
            special_tokens=SPECIAL_TOKENS,
            initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
        )
        domain_tokenizer.train_from_iterator(
            corpus(manifest, args.division_id), trainer=domain_trainer
        )
        base_vocab = base_tokenizer.get_vocab()
        added_special_tokens = [
            token for token in SPECIAL_TOKENS if token not in base_vocab
        ]
        domain_vocab = domain_tokenizer.get_vocab()
        domain_tokens = []
        seen_domain_tokens = set()
        for token, _ in sorted(domain_vocab.items(), key=lambda pair: pair[1]):
            # ByteLevel BPE uses Ġ for a leading space. Store the plain lexical
            # token so the base tokenizer can match it after whitespace handling.
            candidate = token.removeprefix("Ġ")
            if (
                len(candidate) < 2
                or candidate in SPECIAL_TOKENS
                or not re.fullmatch(r"[A-Za-z0-9_./:+#@*()\\-]+", candidate)
            ):
                continue
            if candidate not in base_vocab and candidate not in seen_domain_tokens:
                domain_tokens.append(candidate)
                seen_domain_tokens.add(candidate)
        if domain_tokens:
            base_tokenizer.add_tokens(domain_tokens)
        base_tokenizer.add_special_tokens(
            {
                "additional_special_tokens": [
                    token
                    for token in SPECIAL_TOKENS
                    if token
                    not in {
                        base_tokenizer.pad_token,
                        base_tokenizer.bos_token,
                        base_tokenizer.eos_token,
                        base_tokenizer.unk_token,
                    }
                ]
            }
        )
        if base_tokenizer.pad_token is None:
            base_tokenizer.add_special_tokens({"pad_token": "<|pad|>"})
        hf_tokenizer = base_tokenizer
        added_domain_tokens = domain_tokens

    hf_tokenizer.save_pretrained(args.output)
    added_domain_tokens = locals().get("added_domain_tokens", [])
    added_special_tokens = locals().get("added_special_tokens", [])
    trainable_tokens = added_domain_tokens + added_special_tokens
    metadata = {
        "schema": "dreamco.foundry.tokenizer_artifact.v1",
        "mode": args.mode,
        "vocab_size": len(hf_tokenizer),
        "base_model": args.base_model if args.mode == "extend" else None,
        "base_revision": args.base_revision if args.mode == "extend" else None,
        "source_manifest_sha256": hashlib.sha256(
            args.manifest.read_bytes()
        ).hexdigest(),
        "training_splits": ["train"],
        "excluded_splits": ["validation", "holdout"],
        "policy_decisions": sorted(
            {
                item["policy_decision_id"]
                for item in manifest["datasets"]
                if item.get("division_id") == args.division_id
            }
        ),
        "special_tokens": SPECIAL_TOKENS,
        "added_domain_tokens": added_domain_tokens,
        "added_special_tokens": added_special_tokens,
        "trainable_token_ids": sorted(
            {
                int(hf_tokenizer.convert_tokens_to_ids(token))
                for token in trainable_tokens
                if hf_tokenizer.convert_tokens_to_ids(token) is not None
            }
        ),
        "mean_initialize_new_embeddings": args.mode == "extend",
    }
    (args.output / "foundry-tokenizer-manifest.json").write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
