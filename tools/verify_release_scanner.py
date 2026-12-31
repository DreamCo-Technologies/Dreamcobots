"""Prove the pinned release scanner detects synthetic secrets; no network."""

from __future__ import annotations

import argparse
import json
import random
import string
import subprocess
import tempfile
from pathlib import Path

VERSION = "8.25.1"


def verify(executable: str, config: Path) -> None:
    version = subprocess.check_output([executable, "version"], text=True).strip()
    if version.removeprefix("v") != VERSION:
        raise RuntimeError("release scanner version mismatch")
    config = config.resolve(strict=True)
    rng = random.Random(1947)  # synthetic, never an actual provider credential
    alphabet = string.ascii_letters + string.digits
    generic = "".join(rng.choice(string.hexdigits[:16]) for _ in range(64))
    provider = "gh" + "p_" + "".join(rng.choice(alphabet) for _ in range(36))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        fixture = root / "website/data/buddy-technology-radar.json"
        fixture.parent.mkdir(parents=True)
        fixture.write_text(json.dumps({"api_key": generic}))
        (root / "probe-provider.json").write_text(json.dumps({"token": provider}))
        report = root / "report.json"
        result = subprocess.run(
            [
                executable,
                "detect",
                "--config",
                str(config),
                "--source",
                ".",
                "--no-git",
                "--redact=100",
                "--report-format",
                "json",
                "--report-path",
                str(report),
                "--no-banner",
            ],
            cwd=root,
            capture_output=True,
            check=False,
        )
        if result.returncode != 1:
            raise RuntimeError("synthetic secret probe was not detected")
        findings = json.loads(report.read_text(encoding="utf-8"))
        matches = {(item["File"], item["RuleID"]) for item in findings}
        if not {
            ("website/data/buddy-technology-radar.json", "generic-api-key"),
            ("probe-provider.json", "github-pat"),
        }.issubset(matches):
            raise RuntimeError("synthetic probe did not exercise both required rules")
    print("Pinned release scanner detected synthetic generic and provider credentials.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executable", default="gitleaks")
    parser.add_argument(
        "--config", type=Path, default=Path("tools/release-gitleaks.toml")
    )
    args = parser.parse_args()
    verify(args.executable, args.config)


if __name__ == "__main__":
    main()
