"""One rights check for every starter-model and course training path.

Training text may come only from sources the owner approved in
data/training/source_registry.json, and only from files inside that approval's
listed paths. The check reads the registry every time, so a revoked, pending or
narrowed approval stops training at once. Everything here fails closed.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "data/training/source_registry.json"
APPROVAL_KEY = "dreamco-first-party-2026-12-31"
APPROVED_STATUSES = frozenset({"APPROVED_PROPRIETARY"})
OWNER_FIELDS = ("approved_by", "approved_at", "scope", "paths")


class RightsError(PermissionError):
    """Training isn't allowed for this source or file."""


def approval(key: str = APPROVAL_KEY, registry: Path = REGISTRY) -> dict:
    """The registry entry for key, only if it is a complete, current approval."""
    try:
        data = json.loads(registry.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RightsError(f"the rights registry can't be read: {exc}") from exc
    entry = (data.get("sources") or {}).get(key)
    if not isinstance(entry, dict):
        raise RightsError(f"{key} is not in the rights registry")
    status = entry.get("status")
    if status not in APPROVED_STATUSES:
        raise RightsError(
            f"{key} is {status or 'not approved'}; the owner must approve it in "
            f"{registry.relative_to(ROOT) if registry.is_relative_to(ROOT) else registry}"
        )
    missing = [f for f in OWNER_FIELDS if not entry.get(f)]
    if missing:
        raise RightsError(f"{key} approval is missing: {', '.join(missing)}")
    if entry.get("revoked_at"):
        raise RightsError(f"{key} approval was revoked on {entry['revoked_at']}")
    return entry


def approved_files(entry: dict, root: Path = ROOT) -> set[str]:
    """Every repository file the approval covers, as relative POSIX paths."""
    files: set[str] = set()
    for pattern in entry["paths"]:
        if not isinstance(pattern, str) or pattern.startswith("/") or ".." in pattern:
            raise RightsError(f"bad path in approval: {pattern!r}")
        files.update(
            p.relative_to(root).as_posix() for p in root.glob(pattern) if p.is_file()
        )
    return files


def require_in_scope(relatives, key: str = APPROVAL_KEY, root: Path = ROOT) -> dict:
    """Refuse unless every file is inside the current approval. Returns the entry."""
    entry = approval(key, root / "data/training/source_registry.json")
    allowed = approved_files(entry, root)
    outside = sorted(r for r in relatives if r not in allowed)
    if outside:
        shown = ", ".join(outside[:5]) + (" ..." if len(outside) > 5 else "")
        raise RightsError(f"not covered by {key}: {shown}")
    return entry


def require_training_manifest(manifest: dict, root: Path = ROOT) -> dict:
    """Check a starter-corpus manifest against the registry, every time.

    The manifest must name the approval it relies on and list every source file
    it used; each must still be in scope. The corpus files' own rights flags and
    hashes are then checked by load_authorized_corpus."""
    from buddy.learning.byte_bpe_trainer import load_authorized_corpus

    refs = {
        e.get("license_evidence_ref", "")
        for e in manifest.get("corpora", []) + manifest.get("holdout", [])
    }
    keys = {ref.partition("#")[2] for ref in refs}
    if len(keys) != 1 or "" in keys:
        raise RightsError("the manifest must rely on exactly one registry approval")
    (key,) = keys
    sources = manifest.get("source_files")
    if not isinstance(sources, dict) or not any(sources.values()):
        raise RightsError("the manifest doesn't list its source files")
    entry = require_in_scope(
        [rel for split in sources.values() for rel in split], key, root
    )
    load_authorized_corpus(manifest, root=root)
    return entry


if __name__ == "__main__":
    # Exit 0 when training is approved, 3 when it is not. Prints why.
    import sys

    try:
        entry = approval()
    except RightsError as exc:
        print(f"Training is not approved: {exc}")
        sys.exit(3)
    print(f"Training approved by {entry['approved_by']} on {entry['approved_at']}.")


COLLEGE_TITLES = ROOT / "config/human-college-approved-titles.json"
TRAINABLE_LICENSES = frozenset({"CC0-1.0", "CC-BY-4.0", "CC-BY-3.0", "public-domain-us"})


def approved_college_titles(paths, titles_file: Path = COLLEGE_TITLES) -> list[str]:
    """Human college titles a course may train on: owner-approved, commercial-training license, file present.

    These are outside material, so they never ride on the first-party approval. Each title needs its own
    entry in config/human-college-approved-titles.json. Anything else is refused."""
    wanted = list(paths)
    if not wanted:
        return []
    titles = {t.get("path"): t for t in json.loads(titles_file.read_text(encoding="utf-8")).get("titles", [])}
    for rel in wanted:
        t = titles.get(rel)
        if not t or t.get("owner_approved") is not True:
            raise RightsError(f"{rel} is not an owner-approved college title")
        if t.get("license") not in TRAINABLE_LICENSES:
            raise RightsError(f"{rel} has license {t.get('license')!r}, which doesn't allow commercial training")
        if not rel.startswith("data/human_college/") or ".." in rel or not (ROOT / rel).is_file():
            raise RightsError(f"{rel} is missing or outside data/human_college/")
    return wanted
