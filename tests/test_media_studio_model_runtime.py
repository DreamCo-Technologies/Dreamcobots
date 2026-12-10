from importlib.util import find_spec
from pathlib import Path


def test_model_runtime_uses_the_canonical_media_studio_package():
    module = find_spec("media_studio.core.model_runtime")
    checkpoint_loader = find_spec("media_studio.core.checkpoint_loader")

    assert module is not None
    assert checkpoint_loader is not None

    source = Path("media_studio/core/model_runtime.py").read_text(encoding="utf-8")
    assert "from media_studio.core.checkpoint_loader import" in source
    assert "from core.checkpoint_loader import" not in source
