#!/usr/bin/env python3
"""Remove held-back documents from the docs/ folder before the site's Jekyll build.

The Jekyll step publishes everything in docs/, so a document that the privacy
check holds back, or an internal index, has to be taken out of that folder
first. This deletes files in the working copy, so it only runs in CI
(GITHUB_ACTIONS=true) or with --yes.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUSIONS = ROOT / "config" / "public-library-exclusions.json"
ALWAYS = ("docs/LIBRARY_INDEX.md",)


def held_in_docs(root: Path = ROOT) -> list[str]:
    data = json.loads((root / "config/public-library-exclusions.json").read_text())
    held = set(data.get("documents", [])) | set(data.get("volumes", [])) | set(ALWAYS)
    return sorted(p for p in held if p.startswith("docs/"))


def withhold(root: Path = ROOT) -> list[str]:
    removed = []
    for rel in held_in_docs(root):
        path = (root / rel).resolve()
        if not path.is_relative_to((root / "docs").resolve()):
            raise SystemExit(f"refusing to touch a path outside docs/: {rel}")
        if path.is_file():
            path.unlink()
            removed.append(rel)
    return removed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--yes", action="store_true", help="allow deleting files outside CI"
    )
    a = ap.parse_args()
    if os.environ.get("GITHUB_ACTIONS") != "true" and not a.yes:
        print(
            "This deletes files from docs/. Run it in CI, or pass --yes.",
            file=sys.stderr,
        )
        return 2
    removed = withhold()
    print(
        f"Withheld {len(removed)} documents from the rendered docs: {', '.join(removed)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
