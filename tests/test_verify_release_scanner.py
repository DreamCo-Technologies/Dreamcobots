"""The release scanner check must fail when the scanner misses a secret."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from tools import verify_release_scanner as release_scanner

BOTH = [
    {
        "File": "website/data/buddy-technology-radar.json",
        "RuleID": "generic-api-key",
    },
    {"File": "probe-provider.json", "RuleID": "github-pat"},
]


def fake_scanner(tmp_path: Path, version: str, findings: list, code: int) -> str:
    script = tmp_path / "scanner"
    script.write_text(
        f"#!{sys.executable}\n"
        "import sys\n"
        "from pathlib import Path\n"
        "if sys.argv[1] == 'version':\n"
        f"    print({version!r})\n"
        "    raise SystemExit(0)\n"
        "report = Path(sys.argv[sys.argv.index('--report-path') + 1])\n"
        f"report.write_text({json.dumps(findings)!r}, encoding='utf-8')\n"
        f"raise SystemExit({code})\n",
        encoding="utf-8",
    )
    script.chmod(0o755)
    return str(script)


@pytest.fixture
def config(tmp_path: Path) -> Path:
    path = tmp_path / "config.toml"
    path.write_text("", encoding="utf-8")
    return path


def test_accepts_a_scanner_that_finds_both_secrets(tmp_path, config):
    scanner = fake_scanner(tmp_path, f"v{release_scanner.VERSION}", BOTH, 1)
    release_scanner.verify(scanner, config)


@pytest.mark.parametrize(
    ("version", "findings", "code", "message"),
    [
        ("0.0.1", BOTH, 1, "version mismatch"),
        (release_scanner.VERSION, [], 0, "was not detected"),
        (release_scanner.VERSION, BOTH[:1], 1, "both required rules"),
    ],
)
def test_rejects_a_scanner_that_cannot_be_trusted(
    tmp_path, config, version, findings, code, message
):
    scanner = fake_scanner(tmp_path, version, findings, code)
    with pytest.raises(RuntimeError, match=message):
        release_scanner.verify(scanner, config)
