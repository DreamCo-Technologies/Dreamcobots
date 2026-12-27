import tempfile
import unittest
from pathlib import Path

from buddy_local_embedder import SentenceTransformerOnnxEmbedder


class FakeSentenceTransformer:
    def __init__(self, model_path, **kwargs):
        self.model_path = model_path
        self.kwargs = kwargs
    def encode(self, text, **kwargs):
        return [0.6, 0.8]


class LocalOnnxEmbedderTests(unittest.TestCase):
    def test_loads_local_model_in_onnx_cpu_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            embedder = SentenceTransformerOnnxEmbedder(
                directory, model_id="local-mini", revision="sha256:abc",
                model_factory=FakeSentenceTransformer,
            )
            self.assertEqual(embedder("account recovery"), (0.6, 0.8))
            self.assertEqual(embedder.model.kwargs["backend"], "onnx")
            self.assertEqual(embedder.model.kwargs["device"], "cpu")
            self.assertTrue(embedder.model.kwargs["local_files_only"])

    def test_missing_local_model_fails_without_download(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = str(Path(directory) / "missing")
            with self.assertRaises(FileNotFoundError):
                SentenceTransformerOnnxEmbedder(
                    missing, model_id="local-mini", revision="sha256:abc",
                    model_factory=FakeSentenceTransformer,
                )


if __name__ == "__main__":
    unittest.main()
