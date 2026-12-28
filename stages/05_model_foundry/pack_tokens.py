"""Pack signed training and validation records into separate uint32 token shards."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

try:
    from .guardrails import (
        assert_training_split,
        iter_authorized_records,
        require_division_tokenizer,
        require_network_namespace_isolation,
        verify_signed_manifest,
    )
except ImportError:
    from guardrails import (
        assert_training_split,
        iter_authorized_records,
        require_division_tokenizer,
        require_network_namespace_isolation,
        verify_signed_manifest,
    )

try:
    from .run_ticket import verify_run_ticket
except ImportError:
    from run_ticket import verify_run_ticket


def _record_text(row):
    text = row.get("content") or row.get("text") or row.get("title", "")
    if row.get("messages"):
        text = "\n".join(
            f"{'<|tool_call|>' if message.get('role') == 'tool' else '<|' + message.get('role', 'user') + '|>'} {message.get('content', '')}"
            for message in row["messages"]
        )
    text = str(text)
    return text if text.strip() else ""


def _budget_sequence_counts(
    available_train, available_validation, sequence_length, max_token_budget
):
    """Fit train and validation sequences under one signed total token budget."""
    if (
        sequence_length <= 0
        or max_token_budget < 2 * sequence_length
        or available_train < 1
        or available_validation < 1
    ):
        raise ValueError(
            "token budget must fit at least one train and one validation sequence"
        )
    maximum_sequences = max_token_budget // sequence_length
    train_sequences = min(available_train, maximum_sequences - 1)
    validation_sequences = min(
        available_validation, maximum_sequences - train_sequences
    )
    if train_sequences < 1 or validation_sequences < 1:
        raise ValueError(
            "signed token budget cannot fit required train and validation sequences"
        )
    return train_sequences, validation_sequences


def _active_category_weights(pools, configured_weights):
    """Renormalize the configured mixture over categories with usable train tokens."""
    active = {
        name: float(weight)
        for name, weight in configured_weights.items()
        if pools.get(name)
    }
    if not active:
        raise ValueError("no authorized training category contains usable tokens")
    if any(not math.isfinite(weight) or weight <= 0 for weight in active.values()):
        raise ValueError("category weights must be finite and positive")
    total = sum(active.values())
    return {name: weight * 100.0 / total for name, weight in active.items()}


def _token_pool(records, tokenizer):
    """Tokenize byte-identical examples once; preserve source case and whitespace."""
    tokens = []
    seen = set()
    for row in records:
        text = _record_text(row)
        if not text:
            continue
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        if digest in seen:
            continue
        seen.add(digest)
        encoded = tokenizer.encode(text, add_special_tokens=False)
        if encoded:
            tokens.extend(encoded)
            tokens.append(tokenizer.eos_token_id)
    return tokens


def _write_shard(
    tokens, output: Path, prefix: str, sequence_length: int, shard_index: int = 0
):
    import numpy as np

    usable = (len(tokens) // sequence_length) * sequence_length
    if usable == 0:
        return None
    path = output / f"{prefix}-{shard_index:05d}.bin"
    np.asarray(tokens[:usable], dtype=np.uint32).tofile(path)
    sequence_count = int(usable // sequence_length)
    index_path = path.with_suffix(".idx")
    index = {
        "schema": "dreamco.foundry.token_shard_index.v1",
        "bin_file": path.name,
        "dtype": "uint32",
        "sequence_length": int(sequence_length),
        "sequence_count": sequence_count,
        "token_count": int(usable),
        "offset_unit": "tokens",
        "first_token_offset": 0,
        "sequence_stride_tokens": int(sequence_length),
    }
    index_path.write_text(
        json.dumps(index, sort_keys=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    return {
        "file": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "index_file": index_path.name,
        "index_sha256": hashlib.sha256(index_path.read_bytes()).hexdigest(),
        "tokens": int(usable),
        "sequences": sequence_count,
    }


def main():
    parser = argparse.ArgumentParser(description="Pack signed DreamCo training data")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--signature", type=Path, required=True)
    parser.add_argument("--public-key", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sequence-length", type=int, default=1024)
    parser.add_argument("--shard-size-tokens", type=int, default=5_000_000)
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
    if args.sequence_length < 8:
        raise ValueError("sequence length must be >= 8")
    if args.shard_size_tokens < args.sequence_length:
        raise ValueError("shard size must be at least one complete sequence")
    sequences_per_shard = max(1, args.shard_size_tokens // args.sequence_length)
    import numpy as np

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
        expected_run_mode="token_packing",
        expected_model_id=args.model_id,
        expected_division_id=args.division_id,
        expected_backbone_id=args.backbone_id,
        expected_backbone_revision=args.backbone_revision,
        expected_commit_sha=args.expected_commit_sha,
        max_token_budget=args.max_token_budget,
    )
    tokenizer_json = args.tokenizer / "tokenizer.json"
    tokenizer_schema = (
        json.loads(tokenizer_json.read_text(encoding="utf-8")).get("schema")
        if tokenizer_json.is_file()
        else None
    )
    if tokenizer_schema in {
        "dreamco.local_byte_tokenizer.v2",
        "dreamco.local_byte_tokenizer.v3",
    }:
        try:
            from .local_byte_tokenizer import LocalByteTokenizer
        except ImportError:
            from local_byte_tokenizer import LocalByteTokenizer
        tokenizer = LocalByteTokenizer.from_pretrained(args.tokenizer)
    else:
        try:
            from transformers import AutoTokenizer
        except ImportError as exc:
            raise RuntimeError(
                "non-native tokenizer artifact requires optional Transformers; use DreamCo local byte tokenizer for offline packing"
            ) from exc
        tokenizer = AutoTokenizer.from_pretrained(
            args.tokenizer, trust_remote_code=False, local_files_only=True
        )
    require_division_tokenizer(args.tokenizer, args.division_id)
    if tokenizer.eos_token_id is None:
        raise ValueError("tokenizer must define EOS")
    args.output.mkdir(parents=True, exist_ok=True)

    configured_weights = {
        "study_guides": 60,
        "verified_trajectories": 25,
        "general_replay": 15,
    }
    pools = {}
    for category in configured_weights:
        rows = list(
            iter_authorized_records(
                manifest,
                categories={category},
                splits={"train"},
                division_id=args.division_id,
            )
        )
        if not rows:
            continue
        assert_training_split(rows)
        tokens = _token_pool(rows, tokenizer)
        if tokens:
            pools[category] = tokens
    weights = _active_category_weights(pools, configured_weights)

    # Preserve configured proportions among categories actually available to this lane.
    raw = {
        category: args.sequence_length * weight / 100
        for category, weight in weights.items()
    }
    per_sequence = {category: int(value) for category, value in raw.items()}
    remainder = args.sequence_length - sum(per_sequence.values())
    for category in sorted(
        weights, key=lambda key: raw[key] - per_sequence[key], reverse=True
    )[:remainder]:
        per_sequence[category] += 1
    available_train_sequences = min(
        len(pools[category]) // per_sequence[category] for category in weights
    )
    if available_train_sequences < 1:
        available = {category: len(pools[category]) for category in weights}
        raise ValueError(
            f"not enough unique tokens for one complete category-balanced sequence; "
            f"available={available}, required={per_sequence}"
        )

    validation_rows = []
    for category in weights:
        validation_rows.extend(
            iter_authorized_records(
                manifest,
                categories={category},
                splits={"validation"},
                division_id=args.division_id,
            )
        )
    validation_tokens = _token_pool(validation_rows, tokenizer)
    available_validation_sequences = len(validation_tokens) // args.sequence_length
    sequence_count, validation_sequence_count = _budget_sequence_counts(
        available_train_sequences,
        available_validation_sequences,
        args.sequence_length,
        args.max_token_budget,
    )

    train_shards = []
    cursors = {category: 0 for category in weights}
    for shard_index, first_sequence in enumerate(
        range(0, sequence_count, sequences_per_shard)
    ):
        shard_sequences = min(sequences_per_shard, sequence_count - first_sequence)
        shard_tokens = np.empty(shard_sequences * args.sequence_length, dtype=np.uint32)
        position = 0
        for _ in range(shard_sequences):
            for category in weights:
                pool = pools[category]
                cursor = cursors[category]
                count = per_sequence[category]
                for offset in range(count):
                    shard_tokens[position + offset] = pool[
                        (cursor + offset) % len(pool)
                    ]
                position += count
                cursors[category] = (cursor + count) % len(pool)
        entry = _write_shard(
            shard_tokens, args.output, "train", args.sequence_length, shard_index
        )
        if entry is None:
            raise ValueError("not enough authorized tokens to form a training shard")
        train_shards.append(entry)

    # Validation is a separate evaluation-only shard, never mixed into train data.
    validation_shards = []
    for shard_index, first_sequence in enumerate(
        range(0, validation_sequence_count, sequences_per_shard)
    ):
        start_token = first_sequence * args.sequence_length
        end_token = (
            min(validation_sequence_count, first_sequence + sequences_per_shard)
            * args.sequence_length
        )
        entry = _write_shard(
            validation_tokens[start_token:end_token],
            args.output,
            "validation",
            args.sequence_length,
            shard_index,
        )
        if entry is not None:
            validation_shards.append(entry)
    training_tokens = sum(item["tokens"] for item in train_shards)
    validation_tokens_count = sum(item["tokens"] for item in validation_shards)
    total_tokens = training_tokens + validation_tokens_count
    if total_tokens > args.max_token_budget:
        raise ValueError(
            "packed train and validation tokens exceed the signed total token budget"
        )

    report = {
        "schema": "dreamco.foundry.token_shards.v1",
        "sequence_length": args.sequence_length,
        "division_id": args.division_id,
        "shard_size_tokens": args.shard_size_tokens,
        "dtype": "uint32",
        "training_splits": ["train"],
        "validation_splits": ["validation"] if validation_shards else [],
        "excluded_splits": ["test", "holdout"],
        "configured_mix_percent": configured_weights,
        "mix_percent": {key: round(value, 4) for key, value in weights.items()},
        "excluded_categories": [
            key for key in configured_weights if key not in weights
        ],
        "max_token_budget": args.max_token_budget,
        "training_tokens": training_tokens,
        "validation_tokens": validation_tokens_count,
        "total_tokens": total_tokens,
        "train": train_shards,
        "validation": validation_shards,
        "source_manifest_sha256": hashlib.sha256(
            args.manifest.read_bytes()
        ).hexdigest(),
        "network_access": "denied",
        "network_isolation_verified": True,
    }
    (args.output / "manifest.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
