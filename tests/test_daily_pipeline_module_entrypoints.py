"""Regression tests for repository-root Python module entrypoints used by daily CI."""
from pathlib import Path
import subprocess
import sys

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "module",
    (
        "tools.dreamco_portfolio_scan",
        "tools.dreamco_portfolio_source_scan",
        "buddy.bootcamp.portfolio_repair_intake",
    ),
)
def test_daily_pipeline_cli_modules_resolve_repository_packages(module: str) -> None:
    completed = subprocess.run(
        [sys.executable, "-m", module, "--help"],
        cwd=REPOSITORY_ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert completed.returncode == 0, (
        f"{module} failed as a module entrypoint: "
        f"stdout={completed.stdout!r}; stderr={completed.stderr!r}"
    )
    assert "usage:" in completed.stdout.lower()
