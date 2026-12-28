"""Fail-closed tracked-source screening without logging matched source text."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

PATTERN = (
    r"(sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|BEGIN (RSA|OPENSSH|EC|DSA) PRIVATE KEY)"
)

# Independently reviewed exact source bytes: these are header-only test inputs
# for redaction, not private-key data. A moved, changed or additional match
# requires review again. Keep the source and original regex unchanged.
SYNTHETIC_HEADERS = {
    (
        "tests/test_run_everything_now.py",
        165,
    ): "eb3c4805f95fe624124cb8f8fc247520aac11f4f807f2806f21124942c83ecac",
    (
        "tests/test_system_speed_accuracy_benchmarks.py",
        70,
    ): "70a169fa8a042982ddc74d6e0826f4b89f2376f1ddff93a9a0f26dfa110741d6",
}


def is_reviewed_header(path: str, line: int, source: bytes) -> bool:
    """Bind the reviewed classification to exact path, location, bytes and rule."""
    expected = SYNTHETIC_HEADERS.get((path, line))
    matches = list(re.finditer(PATTERN.encode("ascii"), source))
    return (
        expected is not None
        and len(matches) == 1
        and matches[0].group(2) is not None  # PEM header rule, never token rules
        and hashlib.sha256(source).hexdigest() == expected
    )


def scan(root: Path) -> int:
    """Preserve the existing grep scope; output only redacted paths and locations."""
    try:
        result = subprocess.run(
            [
                "git",
                "grep",
                "-n",
                "-E",
                "-z",
                PATTERN,
                "--",
                ":!package-lock.json",
                ":!*.lock",
            ],
            cwd=root,
            capture_output=True,
            check=False,
        )
    except OSError:
        print("Secret-like source scan failed to execute; review required.")
        return 1
    if result.returncode == 1 and not result.stdout and not result.stderr:
        return 0
    if result.returncode != 0:
        print("Secret-like source scan failed; review required.")
        return 1
    blocked = 0
    reviewed = 0
    # Each textual record is path NUL line NUL source LF. Do not print source,
    # stderr, or non-textual/binary records. Unexpected records still block.
    for record in result.stdout.split(b"\n"):
        if not record:
            continue
        fields = record.split(b"\0", 2)
        if len(fields) != 3 or not fields[1].isdigit():
            print(
                "Secret-like source match has an unavailable location; review required."
            )
            blocked += 1
            continue
        path = fields[0].decode("utf-8", errors="replace")
        safe_path = re.sub(PATTERN, "[REDACTED]", path)
        line = int(fields[1])
        synthetic = is_reviewed_header(path, line, fields[2])
        classification = "reviewed_synthetic_header" if synthetic else "review_required"
        print(
            json.dumps(
                {"path": safe_path, "line": line, "classification": classification},
                ensure_ascii=True,
            )
        )
        if synthetic:
            reviewed += 1
        else:
            blocked += 1
    if not blocked and not reviewed:
        print("Secret-like source scan returned no parseable records; review required.")
        return 1
    print(
        f"Secret-like source matches: {reviewed} reviewed synthetic headers, {blocked} blocking records."
    )
    return int(blocked != 0)


if __name__ == "__main__":
    raise SystemExit(scan(Path.cwd()))
