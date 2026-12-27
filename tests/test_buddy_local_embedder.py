import tempfile
import unittest
from pathlib import Path

from buddy_cache_embeddings import LocalONNXEmbedder


class LocalEmbeddingFingerprintTests(unittest.TestCase):
    def test_onnx_revision_covers_graph_and_tokenizer_assets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "model.onnx").write_bytes(b"onnx-graph-v1")
            tokenizer = root / "tokenizer.json"
            tokenizer.write_text('{"vocab":{"hello":1}}', encoding="utf-8")
            first = LocalONNXEmbedder._revision(root)
            tokenizer.write_text('{"vocab":{"hello":2}}', encoding="utf-8")
            second = LocalONNXEmbedder._revision(root)
            self.assertNotEqual(first, second)

    def test_hidden_runtime_files_do_not_change_model_revision(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "model.onnx").write_bytes(b"onnx-graph-v1")
            first = LocalONNXEmbedder._revision(root)
            hidden = root / ".cache"
            hidden.mkdir()
            (hidden / "temporary.bin").write_bytes(b"ephemeral")
            self.assertEqual(first, LocalONNXEmbedder._revision(root))

    def test_missing_local_model_fails_without_download(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing"
            with self.assertRaises(FileNotFoundError):
                LocalONNXEmbedder(missing)


if __name__ == "__main__":
    unittest.main()
