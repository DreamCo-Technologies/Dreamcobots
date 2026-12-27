import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from buddy_cache_embeddings import LocalONNXEmbedder, LocalSentenceTransformerEmbedder


class FakeSentenceTransformer:
    def __init__(self, model_path, **kwargs):
        self.model_path = model_path
        self.kwargs = kwargs
        self.max_seq_length = None
    def encode(self, texts, **kwargs):
        return [[0.6, 0.8]]


class LocalEmbeddingTests(unittest.TestCase):
    def test_sentence_transformer_uses_local_snapshot_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "config.json").write_text('{"model_type":"bert"}')
            fake = types.SimpleNamespace(SentenceTransformer=FakeSentenceTransformer)
            with patch.dict("sys.modules", {"sentence_transformers": fake}):
                embedder = LocalSentenceTransformerEmbedder(root, backend="onnx")
            self.assertEqual(embedder("account recovery"), [0.6, 0.8])
            self.assertTrue(embedder.model.kwargs["model_kwargs"]["local_files_only"])
            self.assertEqual(embedder.model.kwargs["backend"], "onnx")
            self.assertEqual(len(embedder.model_revision), 64)

    def test_sentence_transformer_rejects_nonlocal_or_invalid_backend(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                LocalSentenceTransformerEmbedder(directory, backend="remote")

    def test_onnx_embedder_requires_an_existing_local_graph(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                LocalONNXEmbedder(directory)


if __name__ == "__main__":
    unittest.main()
