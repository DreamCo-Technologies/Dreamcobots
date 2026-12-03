#!/usr/bin/env python3
"""Rights-gated, Git-only freeCodeCamp curriculum exporter.

This tool reads a local Git checkout. It never requests freeCodeCamp.org pages,
YouTube media, transcripts, or third-party URLs. Exported text is not training-
eligible unless a matching human approval receipt is supplied.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import Any

BSD_MARKERS = ("redistribution and use in source and binary forms", "neither the name")
ALLOWED_SUFFIXES = {".md", ".mdx", ".json"}
DEFAULT_PREFIX = "curriculum/challenges"


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    )
    return result.stdout.strip()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_bsd_3_clause(text: str) -> bool:
    normalized = re.sub(r"\s+", " ", text.casefold())
    return all(marker in normalized for marker in BSD_MARKERS) and (
        "bsd 3-clause" in normalized or "bsd-3-clause" in normalized
        or "redistribution and use in source and binary forms" in normalized
    )


def safe_relative_path(value: str) -> bool:
    path = PurePosixPath(value)
    return not path.is_absolute() and ".." not in path.parts and "\\" not in value


def file_is_in_scope(path: str, prefix: str) -> bool:
    if not safe_relative_path(path):
        return False
    p = PurePosixPath(path)
    root = PurePosixPath(prefix)
    if root not in p.parents:
        return False
    if p.suffix.lower() not in ALLOWED_SUFFIXES:
        return False
    lowered = [part.casefold() for part in p.parts]
    if any(part in {"images", "image", "assets", "media", "videos", "audio"} for part in lowered):
        return False
    return True


def load_approval(path: Path | None, commit: str, prefix: str) -> dict[str, Any] | None:
    if path is None:
        return None
    receipt = json.loads(path.read_text(encoding="utf-8"))
    required = {"approval_id", "approved_by", "approved_at", "source_commit",
                "license_id", "scope_prefix", "training_use"}
    missing = sorted(required - receipt.keys())
    if missing:
        raise ValueError("approval receipt missing: " + ", ".join(missing))
    if receipt["source_commit"] != commit:
        raise ValueError("approval receipt source_commit does not match checked-out HEAD")
    if receipt["license_id"] != "BSD-3-Clause":
        raise ValueError("approval receipt must explicitly approve BSD-3-Clause material")
    if receipt["scope_prefix"] != prefix:
        raise ValueError("approval receipt scope_prefix does not match requested path scope")
    if receipt["training_use"] is not True:
        raise ValueError("approval receipt does not explicitly authorize model training")
    for key in ("approval_id", "approved_by", "approved_at"):
        if not isinstance(receipt[key], str) or not receipt[key].strip():
            raise ValueError(f"approval receipt {key} must be a non-empty string")
    return receipt


def collect(repo: Path, prefix: str = DEFAULT_PREFIX,
            approval_receipt: Path | None = None) -> dict[str, Any]:
    repo = repo.resolve()
    if not (repo / ".git").exists():
        raise ValueError("--repo must be a local Git working tree")
    if git(repo, "status", "--porcelain"):
        raise ValueError("working tree must be clean; export from a committed checkout")
    commit = git(repo, "rev-parse", "HEAD")
    license_path = repo / "LICENSE.md"
    if not license_path.is_file():
        license_path = repo / "LICENSE"
    if not license_path.is_file():
        raise ValueError("root LICENSE.md or LICENSE is required")
    license_text = license_path.read_text(encoding="utf-8")
    if not is_bsd_3_clause(license_text):
        raise ValueError("root license could not be verified as BSD-3-Clause; refusing export")

    approval = load_approval(approval_receipt, commit, prefix)
    tracked = git(repo, "ls-files", "-z").split("\0")
    records: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    for rel in sorted(p for p in tracked if p and file_is_in_scope(p, prefix)):
        source = repo / rel
        if not source.is_file():
            skipped.append({"path": rel, "reason": "tracked_file_missing"})
            continue
        raw = source.read_bytes()
        try:
            content = raw.decode("utf-8")
        except UnicodeDecodeError:
            skipped.append({"path": rel, "reason": "not_utf8_text"})
            continue
        spdx = re.search(r"SPDX-License-Identifier:\s*([^\s*]+)", content[:4096])
        if spdx and spdx.group(1) not in {"BSD-3-Clause", "BSD-3-Clause OR CC0-1.0"}:
            skipped.append({"path": rel, "reason": "conflicting_file_level_spdx"})
            continue
        eligible = approval is not None
        records.append({
            "record_id": sha256((commit + ":" + rel).encode("utf-8"))[:24],
            "source_repository": "freeCodeCamp/freeCodeCamp",
            "source_commit": commit,
            "source_path": rel,
            "source_file_sha256": sha256(raw),
            "license_id": "BSD-3-Clause",
            "license_file": license_path.name,
            "content_type": "curriculum_challenge_source",
            "content": content,
            "training_eligible": eligible,
            "approval_id": approval["approval_id"] if approval else None,
        })
    return {
        "schema": "dreamco.freecodecamp_github_curriculum_export.v1",
        "source": "https://github.com/freeCodeCamp/freeCodeCamp",
        "source_commit": commit,
        "license_id": "BSD-3-Clause",
        "scope_prefix": prefix,
        "approval_id": approval["approval_id"] if approval else None,
        "training_eligible": approval is not None,
        "record_count": len(records),
        "skipped_count": len(skipped),
        "records": records,
        "skipped": skipped,
        "policy_note": (
            "Git checkout only; no live-site scraping or media/transcript retrieval. "
            "Root license verification is a preliminary gate, not a legal opinion. "
            "Third-party, excluded, or ambiguous material must be reviewed separately."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="local clean Git checkout of freeCodeCamp")
    parser.add_argument("--output", type=Path, required=True, help="output JSONL path")
    parser.add_argument("--manifest", type=Path, help="optional JSON provenance manifest path")
    parser.add_argument("--scope-prefix", default=DEFAULT_PREFIX)
    parser.add_argument("--approval-receipt", type=Path,
                        help="human-reviewed JSON receipt explicitly authorizing training")
    args = parser.parse_args(argv)
    if not safe_relative_path(args.scope_prefix):
        parser.error("--scope-prefix must be a safe repository-relative path")
    try:
        result = collect(args.repo, args.scope_prefix, args.approval_receipt)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", encoding="utf-8", newline="\n") as stream:
            for record in result.pop("records"):
                stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        if args.manifest:
            args.manifest.parent.mkdir(parents=True, exist_ok=True)
            args.manifest.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({k: result[k] for k in (
            "source_commit", "record_count", "skipped_count", "training_eligible", "approval_id"
        )}, sort_keys=True))
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
