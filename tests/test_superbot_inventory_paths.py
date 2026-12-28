"""Inventory must not absorb temporary tests, caches, or external symlinks."""

import subprocess
from pathlib import Path

from tools.build_superbot_repository_inventory import inventory_paths


def test_inventory_uses_tracked_files_only(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    for name in ("tracked.py", "untracked.py", "__pycache__/tracked.pyc"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("synthetic fixture")
    (tmp_path / "linked").symlink_to(Path("/outside"))
    subprocess.run(
        ["git", "add", "-f", "tracked.py", "__pycache__/tracked.pyc", "linked"],
        cwd=tmp_path,
        check=True,
    )
    assert [path.name for path in inventory_paths(tmp_path)] == ["tracked.py"]
