import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from buddy_cache_embeddings import LocalONNXEmbedder, LocalSentenceTransformerEmbedder


class FakeVector(list):
    def tolist(self):
        return list(self)


class FakeSentenceTransformer:
    def __init__(self, model_path, **kwargs):
        self.model_path = model_path
        self.kwargs = kwargs
        self.max_seq_length = None

    def encode(self, texts, **kwargs):
        assert kwargs["convert_to_numpy"] is True
        assert kwargs["normalize_embeddings"] is True
        return [FakeVector([0.6, 0.8])]


class LocalEmbeddingTests(unittest.TestCase):
    def test_sentence_transformer_uses_local_snapshot_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "config.json").write_text('{"model_type":"bert"}')
            fake = types.SimpleNamespace(SentenceTransformer=FakeSentenceTransformer)
            with patch.dict("sys.modules", {"sentence_transformers": fake}):
                embedder = LocalSentenceTransformerEmbedder(root, backend="onnx")
            self.assertEqual(embedder("account recovery"), [0.6, 0.8])
            self.assertTrue(embedder.model.kwargs["local_files_only"])
            self.assertFalse(embedder.model.kwargs["trust_remote_code"])
            self.assertTrue(
                embedder.model.kwargs["processor_kwargs"]["local_files_only"]
            )
            self.assertEqual(
                embedder.model.kwargs["model_kwargs"],
                {"provider": "CPUExecutionProvider", "export": False},
            )
            self.assertEqual(embedder.model.kwargs["backend"], "onnx")
            self.assertEqual(len(embedder.model_revision), 64)

    def test_sentence_transformer_rejects_nonlocal_or_invalid_backend(self):
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(ValueError):
            LocalSentenceTransformerEmbedder(directory, backend="remote")

    def test_onnx_revision_covers_tokenizer_assets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "model.onnx").write_bytes(b"onnx-graph")
            tokenizer = root / "tokenizer.json"
            tokenizer.write_text('{"vocab":{"account":1}}', encoding="utf-8")
            first = LocalONNXEmbedder._revision(root)
            tokenizer.write_text('{"vocab":{"account":2}}', encoding="utf-8")
            second = LocalONNXEmbedder._revision(root)
            self.assertNotEqual(first, second)

    def test_embedding_revision_includes_runtime_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "model.onnx").write_bytes(b"onnx")
            first = LocalONNXEmbedder._revision(
                root, {"max_length": 512, "pooling": "masked-mean"}
            )
            second = LocalONNXEmbedder._revision(
                root, {"max_length": 256, "pooling": "masked-mean"}
            )
            self.assertNotEqual(first, second)
            self.assertEqual(len(first), 64)

    def test_sentence_transformer_rejects_invalid_sequence_length(self):
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(ValueError):
            LocalSentenceTransformerEmbedder(directory, max_seq_length=True)

    def test_onnx_embedder_rejects_invalid_runtime_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "model.onnx").write_bytes(b"onnx")
            with self.assertRaises(ValueError):
                LocalONNXEmbedder(directory, max_length=True)

    def test_onnx_embedder_requires_an_existing_local_graph(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            self.assertRaises(FileNotFoundError),
        ):
            LocalONNXEmbedder(directory)


if __name__ == "__main__":
    unittest.main()
