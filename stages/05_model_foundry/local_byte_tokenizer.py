"""Dependency-free byte tokenizer for fully local DreamCo scratch experiments.

The fixed byte alphabet guarantees UTF-8 coverage. Remaining vocabulary slots are
explicit reserved domain tokens, so every model output ID has a deterministic
round-trip representation instead of silently decoding as unknown.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

SPECIAL_TOKENS = [
    "<|pad|>", "<|bos|>", "<|eos|>", "<|unk|>", "<|system|>", "<|user|>",
    "<|assistant|>", "<|tool_call|>", "<|division_id|>", "<|sandbox_stdout|>",
    "<|teach_back|>", "<|rubric_pass|>",
]
SCHEMA = "dreamco.local_byte_tokenizer.v2"


class LocalByteTokenizer:
    def __init__(self, vocab_size: int = 512):
        minimum = len(SPECIAL_TOKENS) + 256
        if not isinstance(vocab_size, int) or isinstance(vocab_size, bool) or vocab_size < minimum or vocab_size > 65536:
            raise ValueError(f"vocab_size must be between {minimum} and 65536")
        self.vocab_size = vocab_size
        self.special_to_id = {token: index for index, token in enumerate(SPECIAL_TOKENS)}
        self.byte_offset = len(SPECIAL_TOKENS)
        reserved_count = vocab_size - minimum
        self.reserved_to_id = {
            f"<|domain_token_{index:05d}|>": minimum + index
            for index in range(reserved_count)
        }
        self.pad_token_id = self.special_to_id["<|pad|>"]
        self.bos_token_id = self.special_to_id["<|bos|>"]
        self.eos_token_id = self.special_to_id["<|eos|>"]
        self.unk_token_id = self.special_to_id["<|unk|>"]

    def __len__(self) -> int:
        return self.vocab_size

    def encode(self, text: str, add_special_tokens: bool = False) -> list[int]:
        if not isinstance(text, str):
            raise TypeError("tokenizer input must be text")
        result: list[int] = []
        token_to_id = {**self.special_to_id, **self.reserved_to_id}
        tokens = sorted(token_to_id, key=len, reverse=True)
        index = 0
        while index < len(text):
            match = next((token for token in tokens if text.startswith(token, index)), None)
            if match is not None:
                result.append(token_to_id[match])
                index += len(match)
                continue
            next_token = min(
                (position for token in tokens if (position := text.find(token, index)) >= 0),
                default=len(text),
            )
            result.extend(self.byte_offset + value for value in text[index:next_token].encode("utf-8"))
            index = next_token
        if add_special_tokens:
            return [self.bos_token_id, *result, self.eos_token_id]
        return result

    def decode(self, ids: Iterable[int], skip_special_tokens: bool = False) -> str:
        chunks: list[bytes] = []
        special_by_id = {value: key for key, value in self.special_to_id.items()}
        reserved_by_id = {value: key for key, value in self.reserved_to_id.items()}
        for raw in ids:
            token_id = int(raw)
            if token_id in special_by_id:
                if not skip_special_tokens:
                    chunks.append(special_by_id[token_id].encode("utf-8"))
            elif self.byte_offset <= token_id < self.byte_offset + 256:
                chunks.append(bytes([token_id - self.byte_offset]))
            elif token_id in reserved_by_id:
                if not skip_special_tokens:
                    chunks.append(reserved_by_id[token_id].encode("utf-8"))
            else:
                raise ValueError(f"token ID outside tokenizer vocabulary: {token_id}")
        return b"".join(chunks).decode("utf-8", errors="replace")

    def save_pretrained(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": SCHEMA,
            "vocab_size": self.vocab_size,
            "special_tokens": self.special_to_id,
            "reserved_tokens": self.reserved_to_id,
            "byte_offset": self.byte_offset,
            "byte_fallback": True,
            "normalization": "identity",
        }
        (directory / "tokenizer.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        (directory / "tokenizer_config.json").write_text(json.dumps({
            "schema": SCHEMA, "tokenizer_class": "DreamCoLocalByteTokenizer",
            "model_max_length": 1_000_000_000, "padding_side": "right",
        }, indent=2) + "\n", encoding="utf-8")

    @classmethod
    def from_pretrained(cls, directory: Path):
        manifest_path = directory / "foundry-tokenizer-manifest.json"
        if manifest_path.is_file():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest.get("backend") == "dreamco_local_bpe":
                try:
                    from .local_bpe_tokenizer import LocalBPETokenizer
                except ImportError:
                    from local_bpe_tokenizer import LocalBPETokenizer
                return LocalBPETokenizer.from_pretrained(directory)
        path = directory / "tokenizer.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("schema") != SCHEMA:
            raise ValueError("tokenizer.json is not a DreamCo local byte tokenizer")
        tokenizer = cls(int(payload["vocab_size"]))
        if (payload.get("special_tokens") != tokenizer.special_to_id
                or payload.get("reserved_tokens") != tokenizer.reserved_to_id
                or payload.get("byte_offset") != tokenizer.byte_offset):
            raise ValueError("local tokenizer vocabulary IDs do not match this implementation")
        return tokenizer
