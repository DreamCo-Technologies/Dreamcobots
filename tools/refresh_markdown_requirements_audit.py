#!/usr/bin/env python3
"""Refresh the per-file Markdown requirements audit without losing review history.

Existing checklist/evidence records are preserved for unchanged files. New tracked
Markdown files are added as not_started. If a file's Git blob changes, prior
evidence is retained as stale_evidence and the review state is reset conservatively.
Missing formerly tracked paths are a hard error; this tool never silently drops them.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "config/markdown-requirements-audit.json"
PAGES = ROOT / "website/data/markdown-requirements-audit.json"
CHECKS = (
    "read_studied",
    "requirements_extracted",
    "implementation_traced",
    "tests_verified",
    "pages_verified",
    "links_verified",
    "conflicts_resolved",
    "owner_reviewed",
)


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()


def tracked_markdown() -> dict[str, dict[str, Any]]:
    raw_tree = subprocess.run(
        ["git", "ls-tree", "-r", "-l", "-z", "HEAD"],
        cwd=ROOT, check=True, capture_output=True,
    ).stdout
    result: dict[str, dict[str, Any]] = {}
    for record in raw_tree.split(b"\0"):
        if not record:
            continue
        metadata, raw_path = record.split(b"\t", 1)
        mode, object_type, blob_sha, raw_size = metadata.split()
        path = raw_path.decode("utf-8")
        if object_type != b"blob" or not path.lower().endswith((".md", ".mdx")):
            continue
        if raw_size == b"-":
            raise ValueError(f"tracked Markdown blob has no reported size: {path}")
        result[path] = {"size_bytes": int(raw_size), "blob_sha": blob_sha.decode("ascii")}
    return result


def default_item(path: str, metadata: dict[str, Any]) -> dict[str, Any]:
    return {
        "path": path,
        "size_bytes": metadata["size_bytes"],
        "blob_sha": metadata["blob_sha"],
        "group": Path(path).parts[0] if len(Path(path).parts) > 1 else "root",
        "audit_state": "not_started",
        "checklist": {key: "pending" for key in CHECKS},
        "evidence": [],
        "reviewed_at": None,
        "reviewer": None,
        "notes": "Newly discovered tracked Markdown file; semantic review has not started.",
    }


def reconcile(manifest: dict[str, Any], actual: dict[str, dict[str, Any]],
              source_tree_sha: str, head_sha: str, generated_at: str) -> dict[str, Any]:
    if manifest.get("schema") != "dreamco.markdown_requirements_audit.v1":
        raise ValueError("unexpected Markdown requirements audit schema")
    criteria_ids = [item.get("id") for item in manifest.get("criteria", [])]
    if set(criteria_ids) != set(CHECKS) or len(criteria_ids) != len(CHECKS):
        raise ValueError("audit criteria do not match the required eight-check contract")

    old_items = manifest.get("items", [])
    old_by_path = {item.get("path"): item for item in old_items}
    if len(old_by_path) != len(old_items) or None in old_by_path:
        raise ValueError("existing audit contains duplicate or missing paths")
    removed = sorted(set(old_by_path) - set(actual))
    if removed:
        raise ValueError(
            "refusing to discard prior audit records for paths no longer tracked: "
            + ", ".join(removed[:20])
        )

    items = []
    for path in sorted(actual):
        metadata = actual[path]
        if path not in old_by_path:
            items.append(default_item(path, metadata))
            continue

        item = dict(old_by_path[path])
        old_sha = item.get("blob_sha")
        changed = old_sha != metadata["blob_sha"]
        item["path"] = path
        item["size_bytes"] = metadata["size_bytes"]
        item["blob_sha"] = metadata["blob_sha"]
        if changed:
            item["previous_blob_sha"] = old_sha
            item["review_invalidation_reason"] = (
                "Tracked Markdown content changed after the prior review evidence; "
                "the old evidence is retained but cannot verify the new blob."
            )
            item["review_invalidated_at_commit"] = head_sha
            prior_evidence = item.get("evidence", [])
            if prior_evidence:
                item["stale_evidence"] = prior_evidence
            item["evidence"] = []
            item["audit_state"] = "not_started"
            item["checklist"] = {key: "pending" for key in CHECKS}
            item["reviewed_at"] = None
            item["reviewer"] = None
            existing_notes = item.get("notes", "")
            item["notes"] = (existing_notes + " " if existing_notes else "") + (
                "Review reset because the tracked file blob changed; prior evidence, "
                "if any, is retained in stale_evidence for history."
            )
        items.append(item)

    counts = {
        "markdown_files": len(items),
        "completed": sum(x.get("audit_state") == "completed" for x in items),
        "in_progress": sum(x.get("audit_state") == "in_progress" for x in items),
        "not_started": sum(x.get("audit_state") == "not_started" for x in items),
        "blocked": sum(x.get("audit_state") == "blocked" for x in items),
    }
    result = dict(manifest)
    result["generated_from"] = "tracked-markdown-reconciliation"
    result["source_tree_sha"] = source_tree_sha
    result["source_tree_sha_kind"] = "sha1_of_sorted_tracked_markdown_path_blob_sha_and_size_records"
    result["generated_at"] = generated_at
    result["scope"] = (
        "All tracked .md and .mdx files in this repository. source_tree_sha is a stable "
        "SHA-1 fingerprint of sorted Markdown path/blob-SHA/size records, not a Git commit or tree object. "
        "This is a path/checklist inventory; semantic review remains evidence-gated."
    )
    result["counts"] = counts
    result["items"] = items
    return result


def inventory_fingerprint(actual: dict[str, dict[str, Any]]) -> str:
    """Stable SHA-1 fingerprint of tracked Markdown paths, blob SHAs, and sizes."""
    digest = hashlib.sha1()
    for path, metadata in sorted(actual.items()):
        digest.update(path.encode("utf-8"))
        digest.update(b"\\0")
        digest.update(metadata["blob_sha"].encode("ascii"))
        digest.update(b"\\0")
        digest.update(str(metadata["size_bytes"]).encode("ascii"))
        digest.update(b"\\n")
    return digest.hexdigest()


def serialize(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"

def first_difference(expected: Any, actual: Any, path: str = "$") -> tuple[str, Any, Any] | None:
    """Return the first structural mismatch for actionable --check diagnostics."""
    if type(expected) is not type(actual):
        return path, expected, actual
    if isinstance(expected, dict):
        for key in sorted(set(expected) | set(actual)):
            if key not in expected or key not in actual:
                return f"{path}.{key}", expected.get(key), actual.get(key)
            mismatch = first_difference(expected[key], actual[key], f"{path}.{key}")
            if mismatch:
                return mismatch
    elif isinstance(expected, list):
        if len(expected) != len(actual):
            return f"{path}.length", len(expected), len(actual)
        for index, (left, right) in enumerate(zip(expected, actual)):
            mismatch = first_difference(left, right, f"{path}[{index}]")
            if mismatch:
                return mismatch
    elif expected != actual:
        return path, expected, actual
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if either committed snapshot is stale")
    args = parser.parse_args(argv)
    manifest = json.loads(SOURCE.read_text(encoding="utf-8"))
    head = git("rev-parse", "HEAD")
    actual = tracked_markdown()
    fingerprint = inventory_fingerprint(actual)
    commit_date = git("show", "-s", "--format=%cs", "HEAD")
    generated_at = commit_date if manifest.get("source_tree_sha") != fingerprint else manifest.get("generated_at", commit_date)
    payload = serialize(reconcile(manifest, actual, fingerprint, head, generated_at))
    stale = []
    for output in (SOURCE, PAGES):
        if args.check:
            if not output.is_file() or output.read_text(encoding="utf-8") != payload:
                stale.append(output.relative_to(ROOT).as_posix())
        else:
            output.write_text(payload, encoding="utf-8")
    if stale:
        print("Markdown requirements audit snapshots are stale:", *stale, sep="\n- ", file=sys.stderr)
        expected = json.loads(payload)
        for relative in stale:
            output = ROOT / relative
            if output.is_file():
                try:
                    existing = json.loads(output.read_text(encoding="utf-8"))
                    mismatch = first_difference(expected, existing)
                    if mismatch:
                        path, wanted, found = mismatch
                        print(f"{relative}: first mismatch at {path}; expected={str(wanted)[:240]!r}; actual={str(found)[:240]!r}", file=sys.stderr)
                except (json.JSONDecodeError, OSError) as exc:
                    print(f"{relative}: cannot compare JSON: {exc}", file=sys.stderr)
        return 1
    print(
        f"Markdown requirements audit {'validated' if args.check else 'refreshed'}: "
        f"{len(json.loads(payload)['items'])} tracked .md/.mdx files; "
        f"{json.loads(payload)['counts']['not_started']} not started."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
