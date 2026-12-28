#!/usr/bin/env python3
"""Beginner-safe Buddy platform environment installer with offline wheelhouse support."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def confined(value: str) -> Path:
    path = (ROOT / value).resolve()
    if path != ROOT and ROOT not in path.parents:
        raise SystemExit(f"Path must stay inside the repository: {value}")
    return path

def main() -> int:
    parser = argparse.ArgumentParser(description="Create and verify Buddy's isolated API environment.")
    parser.add_argument("--requirements", default="requirements-vibe-studio.txt")
    parser.add_argument("--venv", default=".venv-buddy")
    parser.add_argument("--offline", action="store_true", help="Install only from a local wheelhouse.")
    parser.add_argument("--wheelhouse", help="Repository-local wheel directory required by --offline.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    requirements = confined(args.requirements)
    if not requirements.is_file():
        raise SystemExit(f"Requirements file not found: {requirements}")
    environment = confined(args.venv)
    if environment.exists() and not (environment / "pyvenv.cfg").is_file():
        raise SystemExit("Refusing to reuse a path that is not an existing Python virtual environment.")
    wheelhouse = confined(args.wheelhouse) if args.wheelhouse else None
    if args.offline and (wheelhouse is None or not wheelhouse.is_dir()):
        raise SystemExit("--offline requires an existing repository-local --wheelhouse directory.")

    python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    commands = []
    if not environment.exists():
        commands.append([sys.executable, "-m", "venv", str(environment)])
    install = [str(python), "-m", "pip", "install", "-r", str(requirements)]
    if args.offline:
        install.extend(["--no-index", "--find-links", str(wheelhouse)])
    commands.extend([install, [str(python), "-m", "pip", "check"], [str(python), "-m", "pip", "freeze"]])

    if args.dry_run:
        for command in commands:
            print(json.dumps(command))
        return 0

    if not environment.exists():
        venv.EnvBuilder(with_pip=True, clear=False).create(environment)
    output = []
    for command in commands[1:] if commands[0][1:3] == ["-m", "venv"] else commands:
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
        output.append({"command":command,"returncode":result.returncode,
                       "stdout":result.stdout[-8000:],"stderr":result.stderr[-8000:]})
        if result.returncode:
            print(json.dumps(output, indent=2))
            return result.returncode
    freeze = output[-1]["stdout"]
    receipt = {
        "schema":"dreamco.platform_install_receipt.v1",
        "requirements_file":str(requirements.relative_to(ROOT)),
        "requirements_sha256":hashlib.sha256(requirements.read_bytes()).hexdigest(),
        "python":str(python),
        "offline":args.offline,
        "wheelhouse":str(wheelhouse.relative_to(ROOT)) if wheelhouse else None,
        "pip_freeze_sha256":hashlib.sha256(freeze.encode()).hexdigest(),
        "packages":len([line for line in freeze.splitlines() if line.strip()]),
        "pip_check":"PASSED",
    }
    destination=ROOT/"artifacts"/"telemetry"/"buddy_platform_install_receipt.json"
    destination.parent.mkdir(parents=True,exist_ok=True)
    temporary=destination.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    os.replace(temporary,destination)
    print(json.dumps(receipt,indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
