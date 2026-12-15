import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGE_DIR = ROOT / "stages" / "05_model_foundry"
sys.path.insert(0, str(STAGE_DIR))

trainer_spec = importlib.util.spec_from_file_location("dreamco_train_tokenizer", STAGE_DIR / "train_tokenizer.py")
trainer_module = importlib.util.module_from_spec(trainer_spec)
trainer_spec.loader.exec_module(trainer_module)

byte_spec = importlib.util.spec_from_file_location("dreamco_local_byte_tokenizer", STAGE_DIR / "local_byte_tokenizer.py")
byte_module = importlib.util.module_from_spec(byte_spec)
byte_spec.loader.exec_module(byte_module)


class LocalBPETokenizerTests(unittest.TestCase):
    def training_texts(self):
        terms = [
            "dreamco", "buddy", "assistant", "repository", "curriculum",
            "workflow", "tokenizer", "model", "training", "verified",
            "sandbox", "python", "rust", "swift", "numpy", "evidence",
            "division", "benchmark", "checkpoint", "holdout", "optimizer",
            "dataset", "manifest", "consent", "evaluation",
        ]
        rows = []
        for index in range(250):
            a = terms[index % len(terms)]
            b = terms[(index * 7 + 3) % len(terms)]
            c = terms[(index * 11 + 5) % len(terms)]
            d = terms[(index * 13 + 9) % len(terms)]
            rows.append(f"{a} {b} {c} {d} {a} {b} {index:04d}")
        return rows + rows

    def test_bpe_learns_corpus_vocabulary_and_compresses_repeated_text(self):
        tokenizer = trainer_module.train_local_bpe(iter(self.training_texts()), 300)
        self.assertEqual(tokenizer.get_vocab_size(with_added_tokens=True), 300)
        learned = [token for token, token_id in tokenizer.get_vocab().items() if token_id >= 268]
        self.assertGreaterEqual(len(learned), 32)
        text = "dreamco buddy assistant repository tokenizer training"
        encoded = tokenizer.encode(text)
        self.assertLess(len(encoded.ids), len(text.encode("utf-8")))
        self.assertEqual(tokenizer.decode(encoded.ids), text)

    def test_trained_bpe_artifact_loads_through_native_tokenizer_dispatch(self):
        tokenizer = trainer_module.train_local_bpe(iter(self.training_texts()), 300)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tokenizer_path = root / "tokenizer.json"
            tokenizer.save(str(tokenizer_path))
            config = {
                "schema": "dreamco.local_bpe_tokenizer.v1",
                "tokenizer_class": "DreamCoLocalBPETokenizer",
                "special_tokens": trainer_module.SPECIAL_TOKENS,
            }
            (root / "tokenizer_config.json").write_text(json.dumps(config), encoding="utf-8")
            manifest = {
                "schema": "dreamco.foundry.tokenizer_artifact.v1",
                "backend": "dreamco_local_bpe",
                "vocab_size": tokenizer.get_vocab_size(with_added_tokens=True),
                "tokenizer_sha256": hashlib.sha256(tokenizer_path.read_bytes()).hexdigest(),
            }
            (root / "foundry-tokenizer-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            loaded = byte_module.LocalByteTokenizer.from_pretrained(root)
            text = "DreamCo Buddy verified tokenizer training"
            self.assertEqual(loaded.decode(loaded.encode(text)), text)
            self.assertEqual(len(loaded), 300)
            self.assertIsNotNone(loaded.eos_token_id)

    def test_trained_bpe_loader_rejects_tampered_tokenizer_digest(self):
        tokenizer = trainer_module.train_local_bpe(iter(self.training_texts()), 300)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "tokenizer.json"
            tokenizer.save(str(path))
            (root / "tokenizer_config.json").write_text(json.dumps({"schema": "dreamco.local_bpe_tokenizer.v1"}), encoding="utf-8")
            (root / "foundry-tokenizer-manifest.json").write_text(json.dumps({
                "schema": "dreamco.foundry.tokenizer_artifact.v1",
                "backend": "dreamco_local_bpe",
                "vocab_size": 300,
                "tokenizer_sha256": "0" * 64,
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                byte_module.LocalByteTokenizer.from_pretrained(root)


if __name__ == "__main__":
    unittest.main()
