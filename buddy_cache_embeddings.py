"""Offline, local-only ONNX and Sentence-Transformers embedding adapters."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Sequence
from pathlib import Path


class LocalONNXEmbedder:
    """Run a local Hugging Face tokenizer + ONNX sentence encoder without network access.

    The model directory must already contain tokenizer assets and an ONNX graph.
    Token-level outputs are attention-mask mean pooled and L2 normalized.
    """

    def __init__(
        self,
        model_dir: str | Path,
        *,
        model_file: str = "model.onnx",
        max_length: int = 512,
        intra_op_threads: int = 1,
    ):
        self.model_dir = Path(model_dir).expanduser().resolve(strict=True)
        graph = (self.model_dir / model_file).resolve(strict=True)
        if not graph.is_file() or not graph.is_relative_to(self.model_dir):
            raise ValueError(
                "ONNX graph must be a file inside the local model directory"
            )
        if (
            type(max_length) is not int
            or max_length < 8
            or type(intra_op_threads) is not int
            or intra_op_threads < 1
        ):
            raise ValueError("invalid ONNX runtime limits")
        try:
            import onnxruntime as ort
            import transformers
            from transformers import AutoTokenizer
        except ImportError as exc:
            raise RuntimeError(
                "Install the optional cache dependencies: onnxruntime and transformers"
            ) from exc
        self.tokenizer = AutoTokenizer.from_pretrained(
            str(self.model_dir), local_files_only=True, trust_remote_code=False
        )
        self.session = ort.InferenceSession(
            str(graph),
            providers=["CPUExecutionProvider"],
            sess_options=self._session_options(ort, intra_op_threads),
        )
        self.inputs = {item.name for item in self.session.get_inputs()}
        self.model_id = "onnx:" + self.model_dir.name
        self.model_revision = self._revision(
            self.model_dir,
            {
                "model_file": str(graph.relative_to(self.model_dir)),
                "max_length": max_length,
                "pooling": "attention-mask-mean-l2-v1",
                "provider": "CPUExecutionProvider",
                "transformers_version": getattr(transformers, "__version__", "unknown"),
                "onnxruntime_version": getattr(ort, "__version__", "unknown"),
            },
        )
        self.max_length = max_length

    @staticmethod
    def _session_options(ort, threads):
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        return options

    @staticmethod
    def _revision(model_dir: Path, config: dict | None = None) -> str:
        digest = hashlib.sha256()
        digest.update(
            json.dumps(config or {}, sort_keys=True, separators=(",", ":")).encode(
                "utf-8"
            )
        )
        for path in sorted(item for item in model_dir.rglob("*") if item.is_file()):
            relative = path.relative_to(model_dir)
            if any(part.startswith(".") for part in relative.parts):
                continue
            digest.update(str(relative).encode("utf-8"))
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
        return digest.hexdigest()

    def __call__(self, text: str) -> Sequence[float]:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("embedding input must be non-empty text")
        import numpy as np

        encoded = self.tokenizer(
            text,
            return_tensors="np",
            truncation=True,
            max_length=self.max_length,
            padding=False,
        )
        feed = {key: value for key, value in encoded.items() if key in self.inputs}
        outputs = self.session.run(None, feed)
        if not outputs:
            raise RuntimeError("ONNX model returned no embeddings")
        vectors = np.asarray(outputs[0], dtype=np.float32)
        if vectors.ndim == 3:
            mask = encoded.get("attention_mask")
            if mask is None:
                pooled = vectors.mean(axis=1)
            else:
                weights = np.asarray(mask, dtype=np.float32)[..., None]
                pooled = (vectors * weights).sum(axis=1) / np.maximum(
                    weights.sum(axis=1), 1.0
                )
            vectors = pooled
        if vectors.ndim != 2 or vectors.shape[0] != 1:
            raise RuntimeError(
                "ONNX model must return one sentence embedding per input"
            )
        vector = vectors[0]
        norm = float(np.linalg.norm(vector))
        if not math.isfinite(norm) or norm <= 0:
            raise RuntimeError(
                "ONNX model returned an invalid zero/non-finite embedding"
            )
        return (vector / norm).astype(np.float32).tolist()


class LocalSentenceTransformerEmbedder:
    """Sentence-Transformers adapter restricted to an existing local model snapshot."""

    def __init__(
        self,
        model_dir: str | Path,
        *,
        backend: str = "onnx",
        device: str = "cpu",
        max_seq_length: int = 512,
    ):
        self.model_dir = Path(model_dir).expanduser().resolve(strict=True)
        if (
            not self.model_dir.is_dir()
            or backend not in {"onnx", "torch"}
            or not isinstance(device, str)
            or not device.strip()
            or type(max_seq_length) is not int
            or max_seq_length < 8
        ):
            raise ValueError(
                "a local model directory, supported backend/device, and valid sequence length are required"
            )
        try:
            import sentence_transformers
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "Install the optional sentence-transformers dependency to use this adapter"
            ) from exc
        # local_files_only prevents an accidental Hub download or paid/cloud dependency.
        model_kwargs = (
            {"provider": "CPUExecutionProvider", "export": False}
            if backend == "onnx"
            else {}
        )
        self.model = SentenceTransformer(
            str(self.model_dir),
            device=device,
            backend=backend,
            local_files_only=True,
            trust_remote_code=False,
            processor_kwargs={"local_files_only": True, "trust_remote_code": False},
            model_kwargs=model_kwargs,
        )
        self.model.max_seq_length = max_seq_length
        self.model_id = "sentence-transformers:" + self.model_dir.name
        self.model_revision = self._directory_revision(
            self.model_dir,
            {
                "backend": backend,
                "device": device,
                "max_seq_length": max_seq_length,
                "normalize_embeddings": True,
                "local_files_only": True,
                "trust_remote_code": False,
                "provider": "CPUExecutionProvider" if backend == "onnx" else None,
                "export": False if backend == "onnx" else None,
                "sentence_transformers_version": getattr(
                    sentence_transformers, "__version__", "unknown"
                ),
            },
        )

    @staticmethod
    def _directory_revision(root: Path, config: dict | None = None) -> str:
        digest = hashlib.sha256()
        digest.update(
            json.dumps(config or {}, sort_keys=True, separators=(",", ":")).encode(
                "utf-8"
            )
        )
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            if any(part.startswith(".") for part in path.relative_to(root).parts):
                continue
            digest.update(str(path.relative_to(root)).encode())
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
        return digest.hexdigest()

    def __call__(self, text: str) -> Sequence[float]:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("embedding input must be non-empty text")
        vector = self.model.encode(
            [text],
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )[0]
        return vector.tolist()
