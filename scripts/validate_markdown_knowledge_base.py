#!/usr/bin/env python3
"""Validate provenance, coverage, links, and classification integrity for the Markdown KB."""
from __future__ import annotations

import argparse
import json
import posixpath
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CATALOG = ROOT / "docs/knowledge-base/catalog.json"
GENERATED_PREFIX = "docs/knowledge-base/"


def run_git(root: Path, *args: str, input_text: str | None = None) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=root,
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def read_tree(root: Path, commit: str) -> dict[str, tuple[str, str]]:
    raw = subprocess.run(
        ["git", "ls-tree", "-r", "-z", commit],
        cwd=root,
        capture_output=True,
        check=False,
    )
    if raw.returncode:
        raise RuntimeError(f"git ls-tree failed: {raw.stderr.decode('utf-8', 'replace')}")
    entries: dict[str, tuple[str, str]] = {}
    for item in raw.stdout.split(b"\0"):
        if not item:
            continue
        metadata, raw_path = item.split(b"\t", 1)
        mode, object_type, sha = metadata.decode("ascii").split()
        path = raw_path.decode("utf-8", "surrogateescape")
        entries[path] = (object_type, sha)
    return entries


def read_index(root: Path) -> dict[str, str]:
    raw = subprocess.run(
        ["git", "ls-files", "-s", "-z"],
        cwd=root,
        capture_output=True,
        check=False,
    )
    if raw.returncode:
        raise RuntimeError(f"git ls-files failed: {raw.stderr.decode('utf-8', 'replace')}")
    entries: dict[str, str] = {}
    for item in raw.stdout.split(b"\0"):
        if not item:
            continue
        metadata, raw_path = item.split(b"\t", 1)
        fields = metadata.decode("ascii").split()
        path = raw_path.decode("utf-8", "surrogateescape")
        if path.lower().endswith(".md"):
            entries[path] = fields[1]
    return entries


def blob_sizes(root: Path, shas: set[str]) -> dict[str, int]:
    if not shas:
        return {}
    payload = "".join(f"{sha}\n" for sha in sorted(shas))
    output = run_git(root, "cat-file", "--batch-check", input_text=payload)
    sizes: dict[str, int] = {}
    for line in output.splitlines():
        fields = line.split()
        if len(fields) == 3 and fields[1] == "blob":
            sizes[fields[0]] = int(fields[2])
    return sizes


def validate_catalog(catalog: dict[str, Any], root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    documents = catalog.get("documents")
    categories = catalog.get("categories")
    if not isinstance(documents, list):
        return ["catalog.documents must be an array"]
    if not isinstance(categories, list):
        return ["catalog.categories must be an array"]

    source_commit = catalog.get("source_commit")
    if not isinstance(source_commit, str) or not __import__("re").fullmatch(r"[0-9a-f]{40}", source_commit):
        errors.append("source_commit must be a full 40-character commit SHA")
        return errors

    try:
        tree_sha = run_git(root, "rev-parse", f"{source_commit}^{{tree}}").strip()
        source_tree = read_tree(root, source_commit)
        current_index = read_index(root)
    except RuntimeError as exc:
        return errors + [str(exc)]

    if tree_sha != catalog.get("source_tree_sha"):
        errors.append("source_tree_sha does not match the recorded source commit")

    category_by_key: dict[str, dict[str, Any]] = {}
    for category in categories:
        if not isinstance(category, dict):
            errors.append("category entries must be objects")
            continue
        key = category.get("key")
        if not isinstance(key, str) or not key:
            errors.append("every category must have a non-empty key")
            continue
        if key in category_by_key:
            errors.append(f"duplicate category key: {key}")
        category_by_key[key] = category

    paths: set[str] = set()
    observed_counts: Counter[str] = Counter()
    blobs_to_paths: dict[str, list[str]] = defaultdict(list)
    catalog_method = catalog.get("classification_method")
    if not isinstance(catalog_method, str) or not catalog_method:
        errors.append("classification_method must be explicit")

    for document in documents:
        if not isinstance(document, dict):
            errors.append("document entries must be objects")
            continue
        path = document.get("path")
        if not isinstance(path, str) or not path.lower().endswith(".md"):
            errors.append(f"invalid Markdown source path: {path!r}")
            continue
        if path.startswith(GENERATED_PREFIX):
            errors.append(f"generated knowledge-base output must not index itself: {path}")
        if path in paths:
            errors.append(f"duplicate document path: {path}")
        paths.add(path)

        category_key = document.get("category")
        if category_key not in category_by_key:
            errors.append(f"{path}: unknown category {category_key!r}")
        else:
            observed_counts[category_key] += 1

        if document.get("classification_method") != catalog_method:
            errors.append(f"{path}: classification method differs from catalog")
        if not document.get("artifact_type"):
            errors.append(f"{path}: artifact_type is missing")
        if not document.get("documentation_lifecycle_intent"):
            errors.append(f"{path}: documentation lifecycle intent is missing")
        if document.get("evidence_status") != "not_assessed":
            errors.append(f"{path}: evidence status must remain not_assessed until independently reviewed")
        if not isinstance(document.get("tags"), list) or not all(
            isinstance(tag, str) and tag for tag in document.get("tags", [])
        ):
            errors.append(f"{path}: tags must be a list of non-empty strings")

        source_entry = source_tree.get(path)
        if source_entry is None or source_entry[0] != "blob":
            errors.append(f"{path}: source file is absent from the recorded Git tree")
            continue
        expected_sha = source_entry[1]
        if document.get("source_blob_sha") != expected_sha:
            errors.append(f"{path}: source_blob_sha does not match source_commit")
        blobs_to_paths[expected_sha].append(path)

        current_sha = current_index.get(path)
        if current_sha != expected_sha:
            errors.append(f"{path}: working branch Markdown differs from catalog source snapshot")

        index_path = category_by_key.get(category_key, {}).get("index_path")
        if not isinstance(index_path, str):
            errors.append(f"{path}: category index_path is missing")
            continue
        index_file = root / index_path
        if not index_file.is_file():
            errors.append(f"{path}: category index does not exist: {index_path}")
            continue
        relative_target = posixpath.relpath(path, str(PurePosixPath(index_path).parent))
        index_text = index_file.read_text(encoding="utf-8")
        if f"]({relative_target})" not in index_text:
            errors.append(f"{path}: category index is missing relative link {relative_target}")

    if catalog.get("total_markdown_documents") != len(documents):
        errors.append("total_markdown_documents does not equal documents array length")

    indexed_source_paths = {
        path for path in source_tree
        if path.lower().endswith(".md") and not path.startswith(GENERATED_PREFIX)
    }
    catalog_paths = {doc.get("path") for doc in documents if isinstance(doc, dict)}
    if catalog_paths != indexed_source_paths:
        missing = sorted(indexed_source_paths - catalog_paths)
        stale = sorted(catalog_paths - indexed_source_paths)
        if missing:
            errors.append(f"catalog is missing {len(missing)} tracked Markdown files: {missing[:10]}")
        if stale:
            errors.append(f"catalog contains {len(stale)} paths absent from source tree: {stale[:10]}")

    current_source_paths = {
        path for path in current_index
        if path.lower().endswith(".md") and not path.startswith(GENERATED_PREFIX)
    }
    if current_source_paths != catalog_paths:
        errors.append("current tracked Markdown inventory differs from catalog; regenerate the catalog")

    for key, category in category_by_key.items():
        actual = observed_counts[key]
        if category.get("count") != actual:
            errors.append(f"category {key}: declared count {category.get('count')} != observed {actual}")
        index_path = category.get("index_path")
        if not isinstance(index_path, str) or not (root / index_path).is_file():
            errors.append(f"category {key}: index file is missing")

    if sum(observed_counts.values()) != len(documents):
        errors.append("category counts do not sum to the document total")

    shas = {sha for sha in blobs_to_paths}
    try:
        sizes = blob_sizes(root, shas)
    except RuntimeError as exc:
        errors.append(str(exc))
        sizes = {}
    for document in documents:
        if not isinstance(document, dict):
            continue
        sha = document.get("source_blob_sha")
        if sha in sizes and document.get("size_bytes") != sizes[sha]:
            errors.append(f"{document.get('path')}: size_bytes does not match source blob")

    expected_duplicates = {
        sha: sorted(blob_paths)
        for sha, blob_paths in blobs_to_paths.items()
        if len(blob_paths) > 1
    }
    actual_duplicates: dict[str, list[str]] = {}
    for group in catalog.get("duplicate_blob_groups", []):
        if not isinstance(group, dict) or not isinstance(group.get("blob_sha"), str):
            errors.append("duplicate_blob_groups contains an invalid entry")
            continue
        sha = group["blob_sha"]
        if sha in actual_duplicates:
            errors.append(f"duplicate blob group repeated: {sha}")
        actual_duplicates[sha] = sorted(group.get("paths", []))
    if actual_duplicates != expected_duplicates:
        errors.append("duplicate_blob_groups does not match duplicate source blob hashes")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    args = parser.parse_args()
    try:
        catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read catalog: {exc}", file=sys.stderr)
        return 2

    errors = validate_catalog(catalog)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        print(f"Validation failed: {len(errors)} issue(s).", file=sys.stderr)
        return 1

    print(
        "Markdown knowledge base valid: "
        f"{catalog['total_markdown_documents']} documents, "
        f"{len(catalog['categories'])} categories, "
        f"{len(catalog.get('duplicate_blob_groups', []))} duplicate groups."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
