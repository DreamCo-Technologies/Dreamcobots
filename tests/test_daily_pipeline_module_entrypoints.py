import subprocess
import sys
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
MODULES = (
    "tools.dreamco_portfolio_scan",
    "tools.dreamco_portfolio_source_scan",
    "buddy.bootcamp.portfolio_repair_intake",
)


@pytest.mark.parametrize("module", MODULES)
def test_daily_pipeline_module_entrypoint_imports(module):
    result = subprocess.run(
        [sys.executable, "-m", module, "--help"],
        cwd=REPOSITORY_ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "usage:" in result.stdout.lower()
