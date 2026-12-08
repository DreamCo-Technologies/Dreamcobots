"""Diagnose pytest collection using the current Python interpreter.

This is a local, read-only preflight. It never installs packages, edits project
files, deletes caches, or treats a failed collection as a passing test run.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

ROOT = Path(__file__).resolve().parents[1]


def build_command(path: str = "tests") -> list[str]:
    """Build the same interpreter-bound collection command used by the preflight."""
    return [
        sys.executable,
        "-m",
        "pytest",
        "--collect-only",
        "-q",
        "-p",
        "no:cacheprovider",
        f"--rootdir={ROOT}",
        path,
    ]


def classify_exit_code(code: int, output: str) -> str:
    if code == 0:
        return "COLLECTION_OK"
    if code == 5:
        return "NO_TESTS_COLLECTED"
    lowered = output.lower()
    if "unrecognized arguments" in lowered or "error: usage:" in lowered:
        return "INVALID_PYTEST_ARGUMENTS_OR_PLUGIN_CONFIGURATION"
    if "modulenotfounderror" in lowered or "importerror" in lowered:
        return "IMPORT_OR_DEPENDENCY_ERROR"
    if "error collecting" in lowered or "syntaxerror" in lowered:
        return "TEST_COLLECTION_ERROR"
    return "PYTEST_INTERNAL_OR_CONFIGURATION_ERROR"


def run_preflight(path: str = "tests", timeout: int = 180) -> dict[str, object]:
    target = (ROOT / path).resolve()
    if ROOT not in target.parents and target != ROOT:
        raise ValueError("Test path must remain inside the repository.")
    if not target.exists():
        return {
            "status": "TEST_PATH_MISSING",
            "exit_code": 2,
            "command": build_command(path),
            "output": f"Test path does not exist: {target}",
            "python": sys.executable,
            "pytest_version": None,
        }

    version = subprocess.run(
        [sys.executable, "-m", "pytest", "--version"],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
        check=False,
    )
    command = build_command(path)
    try:
        result = subprocess.run(
            command,
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            check=False,
        )
        output = result.stdout
        code = result.returncode
    except subprocess.TimeoutExpired as exc:
        output = (exc.stdout or "")
        if isinstance(output, bytes):
            output = output.decode("utf-8", errors="replace")
        output += f"\nCollection timed out after {timeout} seconds."
        code = 124

    return {
        "status": classify_exit_code(code, output),
        "exit_code": code,
        "command": command,
        "python": sys.executable,
        "pytest_version": version.stdout.strip(),
        "working_directory": str(ROOT),
        "target": str(target),
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "output": output,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--path", default="tests", help="test path relative to repository root")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--json-out", type=Path, help="optional local JSON report destination")
    args = parser.parse_args(argv)

    try:
        report = run_preflight(args.path, args.timeout)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Preflight could not run: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

    rendered = json.dumps(report, indent=2, sort_keys=True)
    print(rendered)
    if args.json_out:
        destination = args.json_out.resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(rendered + "\n", encoding="utf-8")
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
