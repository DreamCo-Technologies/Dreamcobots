"""Local UTF-8 byte-fallback tokenizer with optional corpus-trained BPE merges.

Schema v2 remains readable for existing checkpoints. Schema v3 keeps the same
special-token and byte IDs, while the reserved vocabulary slots become real
byte-pair-merge tokens learned only from the authorized training split.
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
SCHEMA_V2 = "dreamco.local_byte_tokenizer.v2"
SCHEMA_V3 = "dreamco.local_byte_tokenizer.v3"


class LocalByteTokenizer:
    def __init__(self, vocab_size: int = 512, merges: list[dict] | None = None):
        minimum = len(SPECIAL_TOKENS) + 256
        if not isinstance(vocab_size, int) or isinstance(vocab_size, bool) or vocab_size < minimum or vocab_size > 65536:
            raise ValueError(f"vocab_size must be between {minimum} and 65536")
        self.vocab_size = vocab_size
        self.special_to_id = {token: index for index, token in enumerate(SPECIAL_TOKENS)}
        self.byte_offset = len(SPECIAL_TOKENS)
        reserved_count = vocab_size - minimum
        self.pad_token_id = self.special_to_id["<|pad|>"]
        self.bos_token_id = self.special_to_id["<|bos|>"]
        self.eos_token_id = self.special_to_id["<|eos|>"]
        self.unk_token_id = self.special_to_id["<|unk|>"]
        self.merges = []
        self.learned_to_id = {}
        self.learned_by_id = {}
        if merges is None:
            self.reserved_to_id = {
                f"<|domain_token_{index:05d}|>": minimum + index
                for index in range(reserved_count)
            }
        else:
            if not isinstance(merges, list) or len(merges) != reserved_count:
                raise ValueError(f"trained BPE must provide exactly {reserved_count} merge records")
            available = {bytes([value]).hex() for value in range(256)}
            normalized = []
            for index, raw in enumerate(merges):
                if not isinstance(raw, dict):
                    raise ValueError("BPE merge records must be objects")
                left_hex, right_hex, token_hex = (raw.get("left_hex"), raw.get("right_hex"), raw.get("token_hex"))
                frequency = raw.get("frequency")
                if not all(isinstance(value, str) and value for value in (left_hex, right_hex, token_hex)):
                    raise ValueError("BPE merge token hex fields are required")
                try:
                    left, right, merged = bytes.fromhex(left_hex), bytes.fromhex(right_hex), bytes.fromhex(token_hex)
                except ValueError as exc:
                    raise ValueError("BPE merge contains invalid hexadecimal bytes") from exc
                if not left or not right or merged != left + right:
                    raise ValueError("BPE merge token must be the concatenation of its left and right tokens")
                if left_hex not in available or right_hex not in available or token_hex in available:
                    raise ValueError("BPE merge order is invalid or contains a duplicate token")
                if type(frequency) is not int or frequency < 2:
                    raise ValueError("BPE merge frequency must be an integer >= 2")
                token_id = minimum + index
                self.learned_to_id[token_hex] = token_id
                self.learned_by_id[token_id] = merged
                available.add(token_hex)
                normalized.append({
                    "left_hex": left_hex,
                    "right_hex": right_hex,
                    "token_hex": token_hex,
                    "frequency": frequency,
                })
            self.merges = normalized
            self.reserved_to_id = {}

    def __len__(self) -> int:
        return self.vocab_size

    def _encode_bpe_segment(self, text: str) -> list[int]:
        pieces = [bytes([value]) for value in text.encode("utf-8")]
        for merge in self.merges:
            left = bytes.fromhex(merge["left_hex"])
            right = bytes.fromhex(merge["right_hex"])
            merged = bytes.fromhex(merge["token_hex"])
            output = []
            index = 0
            while index < len(pieces):
                if index + 1 < len(pieces) and pieces[index] == left and pieces[index + 1] == right:
                    output.append(merged)
                    index += 2
                else:
                    output.append(pieces[index])
                    index += 1
            pieces = output
        token_ids = []
        for piece in pieces:
            if len(piece) == 1:
                token_ids.append(self.byte_offset + piece[0])
            else:
                token_id = self.learned_to_id.get(piece.hex())
                if token_id is None:
                    raise ValueError("BPE encoding produced a token absent from the trained vocabulary")
                token_ids.append(token_id)
        return token_ids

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
            segment = text[index:next_token]
            if self.merges:
                result.extend(self._encode_bpe_segment(segment))
            else:
                result.extend(self.byte_offset + value for value in segment.encode("utf-8"))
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
            elif token_id in self.learned_by_id:
                chunks.append(self.learned_by_id[token_id])
            elif token_id in reserved_by_id:
                if not skip_special_tokens:
                    chunks.append(reserved_by_id[token_id].encode("utf-8"))
            else:
                raise ValueError(f"token ID outside tokenizer vocabulary: {token_id}")
        return b"".join(chunks).decode("utf-8", errors="replace")

    def save_pretrained(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        if self.merges:
            payload = {
                "schema": SCHEMA_V3,
                "vocab_size": self.vocab_size,
                "special_tokens": self.special_to_id,
                "byte_offset": self.byte_offset,
                "byte_fallback": True,
                "normalization": "identity",
                "algorithm": "deterministic_byte_level_bpe",
                "merges": self.merges,
                "learned_tokens": self.learned_to_id,
                "tokenizer_learned_from_corpus": True,
            }
        else:
            payload = {
                "schema": SCHEMA_V2,
                "vocab_size": self.vocab_size,
                "special_tokens": self.special_to_id,
                "reserved_tokens": self.reserved_to_id,
                "byte_offset": self.byte_offset,
                "byte_fallback": True,
                "normalization": "identity",
            }
        (directory / "tokenizer.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        (directory / "tokenizer_config.json").write_text(json.dumps({
            "schema": payload["schema"],
            "tokenizer_class": "DreamCoLocalByteTokenizer",
            "model_max_length": 1_000_000_000,
            "padding_side": "right",
        }, indent=2) + "\n", encoding="utf-8")

    @classmethod
    def from_pretrained(cls, directory: Path) -> "LocalByteTokenizer":
        path = directory / "tokenizer.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("schema") == SCHEMA_V3:
            tokenizer = cls(int(payload["vocab_size"]), merges=payload.get("merges"))
            if (payload.get("special_tokens") != tokenizer.special_to_id
                    or payload.get("byte_offset") != tokenizer.byte_offset
                    or payload.get("learned_tokens") != tokenizer.learned_to_id
                    or payload.get("tokenizer_learned_from_corpus") is not True):
                raise ValueError("trained BPE vocabulary IDs do not match the local tokenizer implementation")
            return tokenizer
        if payload.get("schema") != SCHEMA_V2:
            raise ValueError("tokenizer.json is not a supported DreamCo local byte tokenizer")
        tokenizer = cls(int(payload["vocab_size"]))
        if (payload.get("special_tokens") != tokenizer.special_to_id
                or payload.get("reserved_tokens") != tokenizer.reserved_to_id
                or payload.get("byte_offset") != tokenizer.byte_offset):
            raise ValueError("local tokenizer vocabulary IDs do not match this implementation")
        return tokenizer
