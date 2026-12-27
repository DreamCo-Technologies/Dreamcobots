"""Optional local CPU ONNX embedder; never downloads a model at runtime."""
from __future__ import annotations

from pathlib import Path
from typing import Sequence


class SentenceTransformerOnnxEmbedder:
    """Load a pre-downloaded Sentence-Transformers model through its ONNX backend.

    The model directory and revision are explicit inputs. local_files_only=True
    prevents hidden network downloads; inference runs on CPU by default.
    """

    def __init__(self, model_path: str, *, model_id: str, revision: str,
                 device: str = "cpu", model_factory=None):
        path = Path(model_path).expanduser().resolve()
        if not path.is_dir():
            raise FileNotFoundError(f"local embedding model directory not found: {path}")
        if not model_id.strip() or not revision.strip():
            raise ValueError("embedding model ID and immutable revision are required")
        if device != "cpu":
            raise ValueError("the default local embedder supports CPU only")
        if model_factory is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:
                raise RuntimeError(
                    "Install the optional buddy-cache-onnx dependencies to enable local embeddings"
                ) from exc
            model_factory = SentenceTransformer
        self.model_id = model_id
        self.revision = revision
        self.device = device
        self.model = model_factory(
            str(path), backend="onnx", device=device, local_files_only=True
        )

    def __call__(self, text: str) -> Sequence[float]:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("embedding input must be non-empty text")
        vector = self.model.encode(
            text, normalize_embeddings=True, convert_to_numpy=True,
            show_progress_bar=False,
        )
        values = tuple(float(value) for value in vector.tolist())
        if not values:
            raise ValueError("embedding model returned an empty vector")
        return values


def create_local_semantic_cache(db_path: str, model_path: str, *, model_id: str,
                                revision: str, **cache_options):
    """Construct the SQLite cache with a local ONNX embedder and return both."""
    from buddy_semantic_cache import IntelligentTokenCache

    embedder = SentenceTransformerOnnxEmbedder(
        model_path, model_id=model_id, revision=revision
    )
    cache = IntelligentTokenCache(db_path, embed_fn=embedder, **cache_options)
    return cache, embedder
