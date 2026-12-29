from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def test_reverse_engineering_inspects_without_executing_source(tmp_path: Path) -> None:
    root = tmp_path / "source"
    output = tmp_path / "evidence"
    root.mkdir()
    sentinel = tmp_path / "must-not-exist"
    fixture = (
        "from pathlib import Path\n"
        f"Path({str(sentinel)!r}).write_text('executed')\n"
        "def calculate(value):\n"
        "    return value + 1\n"
    )
    (root / "sample.py").write_text(fixture, encoding="utf-8")
    external = tmp_path / "outside.py"
    external.write_text('raise RuntimeError("must not be inspected")\n', encoding="utf-8")
    (root / "external.py").symlink_to(external)

    script = Path(__file__).resolve().parents[1] / "scripts" / "re_inspect.py"
    result = subprocess.run(
        [sys.executable, str(script), "--root", str(root), "--output", str(output)],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert not sentinel.exists(), "inspection must never execute inspected source"
    assert (output / "ast.txt").stat().st_size > 0
    assert (output / "bytecode.txt").stat().st_size > 0
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["file_count"] == 1, "symlinks escaping the source root must be excluded"
    assert manifest["files"][0]["path"] == "sample.py"
    assert len(manifest["files"][0]["sha256"]) == 64


def test_reverse_engineering_reports_missing_root(tmp_path: Path) -> None:
    script = Path(__file__).resolve().parents[1] / "scripts" / "re_inspect.py"
    output = tmp_path / "evidence"
    result = subprocess.run(
        [sys.executable, str(script), "--root", str(tmp_path / "absent"), "--output", str(output)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert not (output / "manifest.json").exists()
