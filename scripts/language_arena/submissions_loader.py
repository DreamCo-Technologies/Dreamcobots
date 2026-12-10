"""Load challenge submissions from specialist repositories without merging them.

Search order per language:
1. Explicit roots in DREAMCO_SPECIALIST_ROOTS (path:lang pairs or bare paths)
2. Sibling directories next to Dreamcobots checkout
3. Built-in reference fixtures (labeled source=reference_fixture)
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

LANG_EXT = {
    "python": ".py",
    "c": ".c",
    "rust": ".rs",
    "swift": ".swift",
}

REPO_DIR_NAMES = {
    "python": "Dreamcobots",
    "c": "dreamco-c-embedded",
    "rust": "dreamco-rust-runtime",
    "swift": "dreamco-swift-platform",
}


@dataclass
class LoadedSubmission:
    language: str
    source_code: str
    origin: str  # specialist_path | reference_fixture
    path: Optional[str] = None


def load_submissions(
    challenge_id: str,
    reference: Dict[str, str],
    repo_root: Path,
) -> Dict[str, LoadedSubmission]:
    out: Dict[str, LoadedSubmission] = {}
    for lang, ref_code in reference.items():
        found = _find_specialist(challenge_id, lang, repo_root)
        if found:
            code, path = found
            out[lang] = LoadedSubmission(lang, code, "specialist_path", str(path))
        else:
            out[lang] = LoadedSubmission(lang, ref_code, "reference_fixture", None)
    return out


def _find_specialist(challenge_id: str, language: str, repo_root: Path) -> Optional[Tuple[str, Path]]:
    ext = LANG_EXT[language]
    candidates: list[Path] = []

    env = os.environ.get("DREAMCO_SPECIALIST_ROOTS", "")
    for part in env.split(os.pathsep):
        part = part.strip()
        if not part:
            continue
        candidates.append(Path(part))

    parent = repo_root.parent
    candidates.append(parent / REPO_DIR_NAMES[language])
    if language == "python":
        candidates.append(repo_root)

    rel = Path("arena") / "challenges" / challenge_id / f"solution{ext}"
    for root in candidates:
        path = root / rel
        if path.is_file():
            return path.read_text(encoding="utf-8"), path
    return None
