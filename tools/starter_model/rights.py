"""One rights check for every starter-model and course training path.

Training text may come only from sources the owner approved in
data/training/source_registry.json, and only from files inside that approval's
listed paths. The check reads the registry every time, so a revoked, pending or
narrowed approval stops training at once. Everything here fails closed.
"""

from __future__ import annotations

import hashlib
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


def registry_path(root: Path = ROOT) -> Path:
    return root / "data/training/source_registry.json"


def authorize_sources(relatives, key: str = APPROVAL_KEY, root: Path = ROOT) -> dict:
    """The one check every training path runs before it reads training text.

    Reads the registry now, refuses unless the approval is complete and current
    and every file is inside its listed paths, and returns the evidence a
    manifest records. Nothing here assumes approval; every flag comes from this."""
    relatives = list(relatives)
    if not relatives:
        raise RightsError("no source files were named, so nothing can be approved")
    registry = registry_path(root)
    entry = approval(key, registry)
    allowed = approved_files(entry, root)
    outside = sorted({r for r in relatives if r not in allowed})
    if outside:
        shown = ", ".join(outside[:5]) + (" ..." if len(outside) > 5 else "")
        raise RightsError(f"not covered by {key}: {shown}")
    return {
        "approval_key": key,
        "status": entry["status"],
        "approved_by": entry["approved_by"],
        "approved_at": entry["approved_at"],
        "registry_sha256": hashlib.sha256(registry.read_bytes()).hexdigest(),
        "files_checked": len(set(relatives)),
        "entry": entry,
    }


def require_in_scope(relatives, key: str = APPROVAL_KEY, root: Path = ROOT) -> dict:
    """Refuse unless every file is inside the current approval. Returns the entry."""
    return authorize_sources(relatives, key, root)["entry"]


def corpus_flags(record: dict, *, split: str, secret_scanned: bool) -> dict:
    """Manifest flags for one corpus file, derived from an authorize_sources record.

    rights_verified is true only because the registry check just passed.
    privacy_reviewed is true only when every included file passed the
    secret-like-text scan the approval's scope requires."""
    if not record or record.get("status") not in APPROVED_STATUSES:
        raise RightsError("flags need a passing registry check")
    return {
        "rights_verified": True,
        "model_training_permission": split == "train",
        "privacy_reviewed": bool(secret_scanned),
        "privacy_review_method": "secret_like_text_scan" if secret_scanned else None,
        "holdout": split == "holdout",
        "rights_approval": {
            k: record[k]
            for k in ("approval_key", "approved_by", "approved_at", "registry_sha256")
        },
    }


def _check_holdout(manifest: dict, root: Path) -> None:
    from buddy.learning.byte_bpe_trainer import _safe_path, sha256_file

    held = manifest.get("holdout")
    if not isinstance(held, list) or not held:
        raise RightsError("the manifest has no held-out file to score on")
    for entry in held:
        if entry.get("holdout") is not True or entry.get("model_training_permission"):
            raise RightsError(f"{entry.get('source_id')}: held-out text must never be trained on")
        path = _safe_path(entry.get("path", ""), root)
        if sha256_file(path) != entry.get("sha256"):
            raise ValueError(f"{entry.get('source_id')}: held-out SHA-256 mismatch")


def require_training_manifest(manifest: dict, root: Path = ROOT) -> dict:
    """Check a starter-corpus manifest against the registry, every time.

    The manifest must name the approval it relies on and list every source file
    it used; each must still be in scope, and the approval it recorded must be
    the one in the registry now. The corpus files' rights flags, hashes and
    directory boundary are checked by load_authorized_corpus, and the held-out
    file's hash and boundary here."""
    from buddy.learning.byte_bpe_trainer import load_authorized_corpus

    entries = manifest.get("corpora", []) + manifest.get("holdout", [])
    keys = {e.get("license_evidence_ref", "").partition("#")[2] for e in entries}
    if len(keys) != 1 or "" in keys:
        raise RightsError("the manifest must rely on exactly one registry approval")
    (key,) = keys
    sources = manifest.get("source_files")
    if not isinstance(sources, dict) or not any(sources.values()):
        raise RightsError("the manifest doesn't list its source files")
    record = authorize_sources(
        [rel for split in sources.values() for rel in split], key, root
    )
    for e in entries:
        recorded = e.get("rights_approval") or {}
        if (recorded.get("approved_by"), recorded.get("approved_at")) != (
            record["approved_by"],
            record["approved_at"],
        ):
            raise RightsError(
                f"{e.get('source_id')} was built under a different approval; rebuild the corpus"
            )
    load_authorized_corpus(manifest, root=root)
    _check_holdout(manifest, root)
    return record["entry"]


if __name__ == "__main__":
    # Exit 0 when training is approved, 3 when it is not. Prints why.
    import sys

    try:
        entry = approval()
    except RightsError as exc:
        print(f"Training is not approved: {exc}")
        sys.exit(3)
    print(f"Training approved by {entry['approved_by']} on {entry['approved_at']}.")
