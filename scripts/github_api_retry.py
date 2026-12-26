"""Bounded, fail-closed GitHub CLI retries for trusted repository workflows."""

from __future__ import annotations

import re
import subprocess
import time
from collections.abc import Callable, Sequence
from typing import Any


_RATE_LIMIT_MARKERS = (
    "api rate limit exceeded",
    "secondary rate limit",
    "you have exceeded a secondary rate limit",
    "http 429",
    "status 429",
)
_SECRET_PATTERN = re.compile(
    r"(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})"
)


def gh(
    args: Sequence[str],
    *,
    max_attempts: int = 4,
    base_delay_seconds: float = 2.0,
    run: Callable[..., Any] = subprocess.run,
    sleep: Callable[[float], None] = time.sleep,
) -> str:
    """Run gh with bounded retries for explicit rate limits; fail closed otherwise."""
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least one")
    if base_delay_seconds < 0:
        raise ValueError("base_delay_seconds must not be negative")

    for attempt in range(max_attempts):
        result = run(
            ["gh", *args],
            text=True,
            check=False,
            capture_output=True,
        )
        if result.returncode == 0:
            return result.stdout

        error = (result.stderr or result.stdout or "").strip()
        safe_error = _SECRET_PATTERN.sub("[REDACTED]", error)
        normalized = error.lower()
        rate_limited = any(marker in normalized for marker in _RATE_LIMIT_MARKERS)
        if rate_limited and attempt + 1 < max_attempts:
            sleep(base_delay_seconds * (2**attempt))
            continue

        raise RuntimeError(
            f"GitHub CLI request failed (exit {result.returncode}): "
            f"{safe_error[:1000]}"
        )

    raise RuntimeError("GitHub CLI request exhausted its retry budget")
