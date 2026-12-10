"""Bounded, conservative repair hints for failed arena submissions.

Does not call external LLMs. Only applies safe mechanical fixes.
"""
from __future__ import annotations

from typing import Optional


def try_repair(language: str, source: str, error: str) -> Optional[str]:
    err = (error or "").lower()
    if "timeout" in err:
        return None
    # Strip UTF-8 BOM if present
    if source.startswith("\ufeff"):
        return source.lstrip("\ufeff")
    if language == "python" and "syntax" in err:
        return None
    # Ensure trailing newline (some compilers are picky)
    if not source.endswith("\n"):
        return source + "\n"
    return None
