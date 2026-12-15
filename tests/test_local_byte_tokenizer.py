import importlib.util
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "stages/05_model_foundry/local_byte_tokenizer.py"
spec = importlib.util.spec_from_file_location("dreamco_local_byte_tokenizer", MODULE)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
LocalByteTokenizer = module.LocalByteTokenizer


class LocalByteTokenizerTests(unittest.TestCase):
    def test_utf8_round_trip_and_special_tokens(self):
        tokenizer = LocalByteTokenizer(32000)
        text = "Hello, 世界! <|assistant|> teach-back"
        ids = tokenizer.encode(text)
        self.assertEqual(tokenizer.decode(ids), text)
        self.assertIn(tokenizer.special_to_id["<|assistant|>"], ids)
        self.assertEqual(tokenizer.encode("Buddy", add_special_tokens=True)[0], tokenizer.bos_token_id)
        self.assertEqual(tokenizer.encode("Buddy", add_special_tokens=True)[-1], tokenizer.eos_token_id)

    def test_saved_artifact_reloads_with_identical_ids(self):
        tokenizer = LocalByteTokenizer(4096)
        with tempfile.TemporaryDirectory() as tmp:
            tokenizer.save_pretrained(Path(tmp))
            loaded = LocalByteTokenizer.from_pretrained(Path(tmp))
            self.assertEqual(len(loaded), 4096)
            self.assertEqual(loaded.encode("DreamCo <|tool_call|> <|domain_token_00000|>"), tokenizer.encode("DreamCo <|tool_call|> <|domain_token_00000|>"))

    def test_reserved_vocabulary_tokens_round_trip(self):
        tokenizer = LocalByteTokenizer(512)
        token = "<|domain_token_00243|>"
        self.assertEqual(tokenizer.decode(tokenizer.encode(token)), token)
        self.assertEqual(len(tokenizer.reserved_to_id), 244)

    def test_rejects_vocab_smaller_than_special_tokens_and_byte_alphabet(self):
        with self.assertRaises(ValueError):
            LocalByteTokenizer(128)


    def test_scratch_tokenizer_defaults_to_native_backend(self):
        trainer = (MODULE.parents[0] / "train_tokenizer.py").read_text(encoding="utf-8")
        self.assertIn('choices=["local_bpe", "local_byte", "huggingface"], default="local_bpe"', trainer)
        self.assertIn('default=512', trainer)
        self.assertIn("require_network_namespace_isolation", trainer)
        self.assertIn('"tokenizer_learned_from_corpus": True', trainer)
        self.assertIn('"backend": "dreamco_local_bpe"', trainer)

    def test_packer_loads_native_artifact_before_optional_transformers(self):
        packer = (MODULE.parents[0] / "pack_tokens.py").read_text(encoding="utf-8")
        self.assertIn('tokenizer_schema == "dreamco.local_byte_tokenizer.v2"', packer)
        self.assertIn("from transformers import AutoTokenizer", packer)
        self.assertIn("LocalByteTokenizer.from_pretrained(args.tokenizer)", packer)

    def test_implementation_has_no_hugging_face_or_tokenizers_imports(self):
        source = MODULE.read_text(encoding="utf-8")
        imports = "\\n".join(line.strip() for line in source.splitlines() if line.strip().startswith(("import ", "from ")))
        for forbidden in ("transformers", "huggingface_hub", "tokenizers"):
            self.assertNotIn(forbidden, imports.lower())


if __name__ == "__main__":
    unittest.main()
