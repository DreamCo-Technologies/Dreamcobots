"""Single-cycle offline verification entry point; never opens a persistent loop."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--skip-tests", action="store_true")
    parser.add_argument("--skip-lint", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    os.environ["OFFLINE_MODE"] = "1"
    os.environ["PYTHONPATH"] = str(root)
    checks = []
    commands = [
        ("nested_manifest_audit", [sys.executable, "scripts/scan_nested_divisions.py", "--root", str(root)]),
        ("bot_manifest_dry_run", [sys.executable, "scripts/run_all_bots.py", "--root", str(root), "--dry-run"]),
    ]
    if not args.skip_lint:
        commands.append(("ruff", [sys.executable, "-m", "ruff", "check", str(root)]))
    if not args.skip_tests:
        commands.append(("pytest", [sys.executable, "-m", "pytest", "-v", str(root / "tests")]))
    for name, command in commands:
        completed = subprocess.run(command, cwd=root, env=os.environ.copy(), text=True,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
        checks.append({"name": name, "command": command, "exit_code": completed.returncode,
                       "output_tail": completed.stdout[-12000:]})
    report = {"schema": "dreamco.offline_verification.v1",
              "timestamp": datetime.now(timezone.utc).isoformat(),
              "network_mode": "disabled_for_remote_adapters",
              "checks": checks,
              "exit_code": 0 if all(item["exit_code"] == 0 for item in checks) else 1}
    output = root / "logs" / "buddy_offline_verification.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
