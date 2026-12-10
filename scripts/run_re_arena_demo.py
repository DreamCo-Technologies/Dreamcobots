"""Compatibility entrypoint: runs RE-BIN-001 via the full arena suite."""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts.language_arena.run_suite import main as suite_main


if __name__ == "__main__":
    sys.argv = [sys.argv[0], "--challenge", "RE-BIN-001", "--repetitions", "1"]
    raise SystemExit(suite_main())
