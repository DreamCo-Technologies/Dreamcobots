from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pytest

from scripts.prepare_moss_tts_nano import inventory


def test_inventory_records_model_kind_and_sha256(tmp_path):
    root = tmp_path / "models"
    root.mkdir()
    artifact = root / "weights.onnx"
    artifact.write_bytes(b"immutable test weights")
    rows = inventory(root, "tts")
    assert rows == [{
        "kind": "tts",
        "path": "models/weights.onnx",
        "sha256": hashlib.sha256(b"immutable test weights").hexdigest(),
    }]


def test_inventory_rejects_symlink_artifacts(tmp_path):
    root = tmp_path / "models"
    root.mkdir()
    target = tmp_path / "outside.onnx"
    target.write_bytes(b"outside")
    (root / "weights.onnx").symlink_to(target)
    with pytest.raises(RuntimeError, match="symlink"):
        inventory(root, "tts")
