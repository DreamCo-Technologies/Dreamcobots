#!/usr/bin/env python3
"""Validate DreamCo visual-learning collection entries and their evidence boundaries."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_COLLECTION = ROOT / "buddy" / "bootcamp" / "visual_learning"
DEFAULT_SCHEMA = ROOT / "schemas" / "visual_learning_collection_entry.schema.json"

try:
    from tools.minimal_json_schema import load_schema, validate
except ImportError:  # direct execution with tools/ on sys.path
    from minimal_json_schema import load_schema, validate


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_collection(collection_root: Path = DEFAULT_COLLECTION,
                        schema_path: Path = DEFAULT_SCHEMA) -> dict:
    """Return an auditable report; missing files and unknown evidence are failures, never passes."""
    collection_root = Path(collection_root).resolve()
    schema = load_schema(schema_path)
    entry_paths = sorted(collection_root.rglob("collection-entry.json")) if collection_root.exists() else []
    errors: list[str] = []
    seen_ids: set[str] = set()
    seen_topics: set[tuple[str, str]] = set()
    seen_hashes: dict[str, str] = {}
    schools: set[str] = set()
    if not entry_paths:
        errors.append(f"no collection-entry.json files found under {collection_root}")

    for entry_path in entry_paths:
        try:
            entry = json.loads(entry_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{entry_path}: cannot read valid JSON: {exc}")
            continue
        for problem in validate(entry, schema):
            errors.append(f"{entry_path}: schema: {problem}")
        if not isinstance(entry, dict):
            continue

        entry_id = entry.get("entry_id")
        if isinstance(entry_id, str):
            if entry_id in seen_ids:
                errors.append(f"{entry_path}: duplicate entry_id {entry_id!r}")
            seen_ids.add(entry_id)

        school = entry.get("school") if isinstance(entry.get("school"), dict) else {}
        school_id = school.get("id")
        if isinstance(school_id, str):
            schools.add(school_id)
        topic = entry.get("topic")
        if isinstance(school_id, str) and isinstance(topic, str):
            key = (school_id, topic)
            if key in seen_topics:
                errors.append(f"{entry_path}: duplicate topic {topic!r} for school {school_id!r}")
            seen_topics.add(key)

        for asset in entry.get("assets", []) if isinstance(entry.get("assets"), list) else []:
            if not isinstance(asset, dict):
                continue
            if asset.get("training_eligible") is not False:
                errors.append(f"{entry_path}: asset {asset.get('path')!r} is not explicitly training-blocked")
            rel = asset.get("path")
            if not isinstance(rel, str) or not rel:
                continue
            asset_path = (entry_path.parent / rel).resolve()
            try:
                asset_path.relative_to(entry_path.parent.resolve())
            except ValueError:
                errors.append(f"{entry_path}: asset path escapes entry directory: {rel!r}")
                continue
            if not asset_path.is_file():
                errors.append(f"{entry_path}: asset file missing: {rel!r}")
                continue
            actual = _sha256(asset_path)
            expected = asset.get("sha256")
            if actual != expected:
                errors.append(f"{entry_path}: SHA-256 mismatch for {rel!r}: expected {expected}, got {actual}")
            prior = seen_hashes.get(actual)
            if prior:
                errors.append(f"{entry_path}: duplicate asset bytes also referenced by {prior}")
            else:
                seen_hashes[actual] = f"{entry_path}:{rel}"

        qa_path = entry_path.parent / "qa-report.json"
        try:
            qa = json.loads(qa_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{qa_path}: missing or invalid QA report: {exc}")
            continue
        if qa.get("entry_id") != entry_id:
            errors.append(f"{qa_path}: entry_id does not match collection entry")
        checks = qa.get("checks") if isinstance(qa.get("checks"), dict) else {}
        for required in ("lesson_sections", "asset_hashes_match", "no_external_image_embedded",
                         "training_default_blocked", "safety_exercise_unpressurized"):
            if checks.get(required) is not True:
                errors.append(f"{qa_path}: required QA check {required!r} is not true")

    return {
        "schema": "dreamco.visual_learning_collection_validation.v1",
        "collection_root": str(collection_root),
        "entry_count": len(entry_paths),
        "school_count": len(schools),
        "school_ids": sorted(schools),
        "duplicate_detection": "entry_id_and_school_topic_and_asset_sha256",
        "training_policy": "all_collection_assets_must_be_explicitly_blocked",
        "ok": not errors,
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection-root", type=Path, default=DEFAULT_COLLECTION)
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA)
    args = parser.parse_args(argv)
    report = validate_collection(args.collection_root, args.schema)
    print(json.dumps(report, indent=2) + "\n", end="")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
