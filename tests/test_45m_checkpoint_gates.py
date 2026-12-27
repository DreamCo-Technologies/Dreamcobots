from __future__ import annotations

import hashlib
import json
import struct
import tempfile
import unittest
from pathlib import Path

from tools.verify_45m_checkpoints import EXPECTED_PARAMETERS, safetensors_parameter_count, validate_division


def write_safetensors(path: Path, parameter_count: int = EXPECTED_PARAMETERS) -> None:
    header = {"weight": {"dtype": "U8", "shape": [parameter_count], "data_offsets": [0, parameter_count]}}
    encoded = json.dumps(header, separators=(",", ":")).encode()
    prefix = struct.pack("<Q", len(encoded)) + encoded
    with path.open("wb") as stream:
        stream.write(prefix)
        stream.truncate(len(prefix) + parameter_count)


def write_tokenizer(path: Path, merge_count: int = 31_732) -> None:
    special = [
        "<|pad|>", "<|bos|>", "<|eos|>", "<|unk|>", "<|system|>", "<|user|>",
        "<|assistant|>", "<|tool_call|>", "<|division_id|>", "<|sandbox_stdout|>",
        "<|teach_back|>", "<|rubric_pass|>",
    ]
    merges = []
    learned = {}
    for index in range(merge_count):
        left = bytes([index // 256])
        right = bytes([index % 256])
        token_hex = (left + right).hex()
        merges.append({
            "left_hex": left.hex(),
            "right_hex": right.hex(),
            "token_hex": token_hex,
            "frequency": 2,
        })
        learned[token_hex] = 268 + index
    path.write_text(json.dumps({
        "schema": "dreamco.local_byte_tokenizer.v3",
        "vocab_size": 268 + merge_count,
        "special_tokens": {token: index for index, token in enumerate(special)},
        "byte_offset": 12,
        "byte_fallback": True,
        "algorithm": "deterministic_byte_level_bpe",
        "merges": merges,
        "learned_tokens": learned,
        "tokenizer_learned_from_corpus": True,
    }))


class CheckpointGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.directory = self.root / "buddy-dreamcyber-54m"
        self.directory.mkdir()
        write_safetensors(self.directory / "model.safetensors")
        (self.directory / "tokenizer.json").write_text(json.dumps({
            "version": "1.0", "model": {"type": "WordLevel", "vocab": {"[UNK]": 0, "hello": 1}}
        }))
        checkpoint_hash = hashlib.sha256((self.directory / "model.safetensors").read_bytes()).hexdigest()
        tokenizer_hash = hashlib.sha256((self.directory / "tokenizer.json").read_bytes()).hexdigest()
        (self.directory / "evidence_stamp.json").write_text(json.dumps({
            "steps_completed": 100,
            "parameter_count": EXPECTED_PARAMETERS,
            "training_run_id": "run-test-001",
            "dataset_manifest_sha256": "a" * 64,
            "training_config_sha256": "b" * 64,
            "checkpoint_sha256": checkpoint_hash,
            "tokenizer_sha256": tokenizer_hash,
            "loss_history": [3.2, 2.1, 1.4]
        }))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_valid_artifacts_are_structurally_verified(self) -> None:
        result = validate_division(self.directory, "dreamcyber")
        self.assertTrue(result["status"].startswith("STRUCTURALLY_VERIFIED"))

    def test_accepts_corpus_trained_native_byte_bpe_v3(self) -> None:
        special = [
            "<|pad|>", "<|bos|>", "<|eos|>", "<|unk|>", "<|system|>", "<|user|>",
            "<|assistant|>", "<|tool_call|>", "<|division_id|>", "<|sandbox_stdout|>",
            "<|teach_back|>", "<|rubric_pass|>",
        ]
        merges = []
        learned = {}
        left = bytes([0])
        for index in range(244):
            right = bytes([index + 1])
            merged = left + right
            token_hex = merged.hex()
            merges.append({
                "left_hex": left.hex(), "right_hex": right.hex(),
                "token_hex": token_hex, "frequency": 2,
            })
            learned[token_hex] = 268 + index
            left = merged
        tokenizer_path = self.directory / "tokenizer.json"
        tokenizer_path.write_text(json.dumps({
            "schema": "dreamco.local_byte_tokenizer.v3",
            "vocab_size": 512,
            "special_tokens": {token: index for index, token in enumerate(special)},
            "byte_offset": 12,
            "byte_fallback": True,
            "algorithm": "deterministic_byte_level_bpe",
            "merges": merges,
            "learned_tokens": learned,
            "tokenizer_learned_from_corpus": True,
        }))
        evidence_path = self.directory / "evidence_stamp.json"
        evidence = json.loads(evidence_path.read_text())
        evidence["tokenizer_sha256"] = hashlib.sha256(tokenizer_path.read_bytes()).hexdigest()
        evidence_path.write_text(json.dumps(evidence))
        result = validate_division(self.directory, "dreamcyber")
        self.assertTrue(result["status"].startswith("STRUCTURALLY_VERIFIED"))

    def test_rejects_native_byte_bpe_with_missing_merges(self) -> None:
        tokenizer_path = self.directory / "tokenizer.json"
        tokenizer_path.write_text(json.dumps({
            "schema": "dreamco.local_byte_tokenizer.v3",
            "vocab_size": 512,
            "special_tokens": {f"<|token_{index}|>": index for index in range(12)},
            "byte_offset": 12,
            "byte_fallback": True,
            "merges": [],
            "learned_tokens": {},
            "tokenizer_learned_from_corpus": True,
        }))
        evidence_path = self.directory / "evidence_stamp.json"
        evidence = json.loads(evidence_path.read_text())
        evidence["tokenizer_sha256"] = hashlib.sha256(tokenizer_path.read_bytes()).hexdigest()
        evidence_path.write_text(json.dumps(evidence))
        with self.assertRaisesRegex(ValueError, "learned 512-token v3"):
            validate_division(self.directory, "dreamcyber")

    def test_rejects_fewer_than_100_steps(self) -> None:
        path = self.directory / "evidence_stamp.json"
        evidence = json.loads(path.read_text())
        evidence["steps_completed"] = 99
        path.write_text(json.dumps(evidence))
        with self.assertRaisesRegex(ValueError, "steps_completed"):
            validate_division(self.directory, "dreamcyber")

    def test_rejects_non_convergent_loss(self) -> None:
        path = self.directory / "evidence_stamp.json"
        evidence = json.loads(path.read_text())
        evidence["loss_history"] = [1.0, 1.0]
        path.write_text(json.dumps(evidence))
        with self.assertRaisesRegex(ValueError, "convergence"):
            validate_division(self.directory, "dreamcyber")

    def test_rejects_checkpoint_hash_mismatch(self) -> None:
        checkpoint = self.directory / "model.safetensors"
        with checkpoint.open("r+b") as stream:
            stream.seek(-1, 2)
            stream.write(bytes([2]))
        with self.assertRaisesRegex(ValueError, "checkpoint_sha256"):
            validate_division(self.directory, "dreamcyber")

    def test_rejects_wrong_parameter_count(self) -> None:
        checkpoint = self.directory / "model.safetensors"
        write_safetensors(checkpoint, 123)
        stamp_path = self.directory / "evidence_stamp.json"
        evidence = json.loads(stamp_path.read_text())
        evidence["checkpoint_sha256"] = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
        stamp_path.write_text(json.dumps(evidence))
        with self.assertRaisesRegex(ValueError, "parameter count"):
            validate_division(self.directory, "dreamcyber")


if __name__ == "__main__":
    unittest.main()
