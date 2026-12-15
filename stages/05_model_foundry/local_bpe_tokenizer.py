"""Local, byte-fallback BPE tokenizer artifact adapter.

Training uses the Rust-backed tokenizers library locally; encoding, decoding,
checkpoint save/load, and packing do not contact a model hub or remote service.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Iterable

SCHEMA = "dreamco.local_bpe_tokenizer.v1"
MANIFEST = "foundry-tokenizer-manifest.json"
CONFIG = "tokenizer_config.json"
TOKENIZER = "tokenizer.json"


class LocalBPETokenizer:
    def __init__(self, tokenizer, directory: Path | None = None):
        self._tokenizer = tokenizer
        self._directory = directory
        self.vocab_size = tokenizer.get_vocab_size(with_added_tokens=True)
        self.pad_token_id = self._special_id("<|pad|>")
        self.bos_token_id = self._special_id("<|bos|>")
        self.eos_token_id = self._special_id("<|eos|>")
        self.unk_token_id = self._special_id("<|unk|>")

    def _special_id(self, token: str) -> int:
        token_id = self._tokenizer.token_to_id(token)
        if token_id is None:
            raise ValueError(f"trained BPE tokenizer is missing required special token {token}")
        return int(token_id)

    def __len__(self) -> int:
        return self.vocab_size

    def encode(self, text: str, add_special_tokens: bool = False) -> list[int]:
        if not isinstance(text, str):
            raise TypeError("tokenizer input must be text")
        ids = list(self._tokenizer.encode(text, add_special_tokens=False).ids)
        return [self.bos_token_id, *ids, self.eos_token_id] if add_special_tokens else ids

    def decode(self, ids: Iterable[int], skip_special_tokens: bool = False) -> str:
        return self._tokenizer.decode([int(value) for value in ids], skip_special_tokens=skip_special_tokens)

    @classmethod
    def from_pretrained(cls, directory: Path) -> "LocalBPETokenizer":
        from tokenizers import Tokenizer

        directory = Path(directory)
        manifest_path = directory / MANIFEST
        config_path = directory / CONFIG
        tokenizer_path = directory / TOKENIZER
        if not all(path.is_file() for path in (manifest_path, config_path, tokenizer_path)):
            raise FileNotFoundError("local BPE artifact requires tokenizer.json, tokenizer_config.json and foundry-tokenizer-manifest.json")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        config = json.loads(config_path.read_text(encoding="utf-8"))
        if manifest.get("backend") != "dreamco_local_bpe" or manifest.get("schema") != "dreamco.foundry.tokenizer_artifact.v1":
            raise ValueError("tokenizer manifest is not a DreamCo local BPE artifact")
        if config.get("schema") != SCHEMA:
            raise ValueError("tokenizer config schema is not supported")
        expected = manifest.get("tokenizer_sha256")
        actual = hashlib.sha256(tokenizer_path.read_bytes()).hexdigest()
        if expected != actual:
            raise ValueError("trained BPE tokenizer SHA-256 does not match its manifest")
        tokenizer = Tokenizer.from_file(str(tokenizer_path))
        instance = cls(tokenizer, directory)
        if len(instance) != manifest.get("vocab_size"):
            raise ValueError("trained BPE vocabulary size does not match its manifest")
        return instance

    def save_pretrained(self, directory: Path) -> None:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        tokenizer_path = directory / TOKENIZER
        self._tokenizer.save(str(tokenizer_path))
        if self._directory is not None:
            for name in (CONFIG, MANIFEST):
                source = self._directory / name
                if source.is_file():
                    (directory / name).write_bytes(source.read_bytes())
            manifest_path = directory / MANIFEST
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["tokenizer_sha256"] = hashlib.sha256(tokenizer_path.read_bytes()).hexdigest()
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        else:
            config = {
                "schema": SCHEMA,
                "tokenizer_class": "DreamCoLocalBPETokenizer",
                "model_max_length": 1_000_000_000,
                "padding_side": "right",
            }
            (directory / CONFIG).write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
