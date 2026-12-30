#!/usr/bin/env python3
"""Fail-closed validation for DreamCo Bootcamp visual-learning collection entries."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_COLLECTION = ROOT / "buddy" / "bootcamp" / "visual_learning"
DEFAULT_SCHEMA = ROOT / "schemas" / "visual_learning_collection_entry.schema.json"
DEFAULT_SCHOOLS = ROOT / "config" / "buddy-universal-departments-and-technical-tiers.json"
DEFAULT_DIVISIONS = ROOT / "config" / "masterbot-65-registry.json"

try:
    from tools.minimal_json_schema import load_schema, validate
except ImportError:
    from minimal_json_schema import load_schema, validate


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_json(path: Path, label: str, errors: list[str]) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{label}: cannot load valid JSON from {path}: {exc}")
        return None


def _canonical_registries(school_path: Path, division_path: Path,
                          errors: list[str]) -> tuple[dict[str, str], dict[int, str]]:
    school_doc = _load_json(school_path, "school registry", errors)
    division_doc = _load_json(division_path, "division registry", errors)
    schools: dict[str, str] = {}
    divisions: dict[int, str] = {}

    if isinstance(school_doc, dict):
        for item in school_doc.get("universal_departments", []):
            if isinstance(item, dict) and isinstance(item.get("id"), str) and isinstance(item.get("name"), str):
                schools[item["id"]] = item["name"]
    if not schools:
        errors.append("school registry has no valid universal_departments")

    if isinstance(division_doc, dict):
        for item in division_doc.get("divisions", []):
            if isinstance(item, dict) and isinstance(item.get("id"), int) and isinstance(item.get("name"), str):
                divisions[item["id"]] = item["name"]
    if len(divisions) != 65 or set(divisions) != set(range(1, 66)):
        errors.append(f"division registry must define canonical IDs 1..65; found {len(divisions)} IDs")
    return schools, divisions


def validate_collection(collection_root: Path = DEFAULT_COLLECTION,
                        schema_path: Path = DEFAULT_SCHEMA,
                        school_registry_path: Path = DEFAULT_SCHOOLS,
                        division_registry_path: Path = DEFAULT_DIVISIONS) -> dict:
    """Validate schema, canonical routing, evidence invariants, rights, paths, hashes and duplicates."""
    collection_root = Path(collection_root).resolve()
    errors: list[str] = []
    try:
        schema = load_schema(schema_path)
    except (OSError, json.JSONDecodeError) as exc:
        return {"schema": "dreamco.visual_learning_collection_validation.v2",
                "ok": False, "errors": [f"collection schema cannot be loaded: {exc}"]}

    canonical_schools, canonical_divisions = _canonical_registries(
        Path(school_registry_path), Path(division_registry_path), errors
    )
    entry_paths = sorted(collection_root.rglob("collection-entry.json")) if collection_root.exists() else []
    if not entry_paths:
        errors.append(f"no collection-entry.json files found under {collection_root}")

    seen_ids: set[str] = set()
    seen_topics: set[tuple[str, str]] = set()
    seen_hashes: dict[str, str] = {}
    observed_schools: set[str] = set()

    for entry_path in entry_paths:
        entry = _load_json(entry_path, "collection entry", errors)
        if not isinstance(entry, dict):
            continue
        for problem in validate(entry, schema):
            errors.append(f"{entry_path}: schema: {problem}")

        entry_id = entry.get("entry_id")
        if isinstance(entry_id, str):
            if entry_id in seen_ids:
                errors.append(f"{entry_path}: duplicate entry_id {entry_id!r}")
            seen_ids.add(entry_id)

        school = entry.get("school") if isinstance(entry.get("school"), dict) else {}
        school_id, school_name = school.get("id"), school.get("name")
        if isinstance(school_id, str):
            observed_schools.add(school_id)
            if school_id not in canonical_schools:
                errors.append(f"{entry_path}: school ID {school_id!r} is not in the canonical school registry")
            elif school_name != canonical_schools[school_id]:
                errors.append(f"{entry_path}: school name does not match canonical registry for {school_id!r}")

        topic = entry.get("topic")
        if isinstance(school_id, str) and isinstance(topic, str):
            key = (school_id, topic)
            if key in seen_topics:
                errors.append(f"{entry_path}: duplicate topic {topic!r} for school {school_id!r}")
            seen_topics.add(key)

        routes = entry.get("division_routes", [])
        route_ids: set[int] = set()
        if isinstance(routes, list):
            for route in routes:
                if not isinstance(route, dict):
                    continue
                route_id, route_name = route.get("id"), route.get("name")
                if isinstance(route_id, int):
                    if route_id in route_ids:
                        errors.append(f"{entry_path}: duplicate division route ID {route_id}")
                    route_ids.add(route_id)
                    if route_id not in canonical_divisions:
                        errors.append(f"{entry_path}: division ID {route_id} is not in canonical 65-division registry")
                    elif route_name != canonical_divisions[route_id]:
                        errors.append(f"{entry_path}: division name does not match canonical registry for ID {route_id}")

        assets = entry.get("assets", [])
        if isinstance(assets, list):
            for asset in assets:
                if not isinstance(asset, dict):
                    errors.append(f"{entry_path}: asset entry must be an object")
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
        qa = _load_json(qa_path, "QA report", errors)
        if not isinstance(qa, dict):
            errors.append(f"{qa_path}: QA report must be a JSON object")
            continue
        if qa.get("entry_id") != entry_id:
            errors.append(f"{qa_path}: entry_id does not match collection entry")
        checks = qa.get("checks") if isinstance(qa.get("checks"), dict) else {}
        required_checks = (
            "lesson_sections", "asset_hashes_match", "no_external_image_embedded",
            "training_default_blocked", "safety_exercise_unpressurized",
        )
        for required in required_checks:
            if checks.get(required) is not True:
                errors.append(f"{qa_path}: required QA check {required!r} is not true")

        # A release label cannot be used to bypass review, mapping, novelty or test evidence.
        if entry.get("status") == "approved_for_learner_release":
            if school.get("mapping_status") != "owner_approved":
                errors.append(f"{entry_path}: learner release requires owner-approved school mapping")
            if entry.get("novelty", {}).get("status") != "human_reviewed_no_duplicate":
                errors.append(f"{entry_path}: learner release requires human-reviewed novelty clearance")
            if not routes or any(
                not isinstance(route, dict) or route.get("role") not in
                ("approved_primary", "approved_collaborator") for route in routes
            ):
                errors.append(f"{entry_path}: learner release requires all division routes to be owner-approved")
            evidence = entry.get("evidence") if isinstance(entry.get("evidence"), dict) else {}
            if evidence.get("human_review") != "approved" or evidence.get("tests_passed") is not True:
                errors.append(f"{entry_path}: learner release requires approved human review and passing tests")
            if not assets or any(
                not isinstance(asset, dict) or asset.get("display_eligible") is not True
                for asset in assets
            ):
                errors.append(f"{entry_path}: learner release requires display permission for every asset")

    return {
        "schema": "dreamco.visual_learning_collection_validation.v2",
        "collection_root": str(collection_root),
        "entry_count": len(entry_paths),
        "canonical_school_count": len(canonical_schools),
        "observed_school_count": len(observed_schools),
        "observed_school_ids": sorted(observed_schools),
        "canonical_division_count": len(canonical_divisions),
        "duplicate_detection": "entry_id_and_school_topic_and_asset_sha256",
        "training_policy": "all_collection_assets_must_be_explicitly_blocked",
        "release_policy": "owner_mapping_human_novelty_review_and_tests_required",
        "ok": not errors,
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection-root", type=Path, default=DEFAULT_COLLECTION)
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA)
    parser.add_argument("--school-registry", type=Path, default=DEFAULT_SCHOOLS)
    parser.add_argument("--division-registry", type=Path, default=DEFAULT_DIVISIONS)
    args = parser.parse_args(argv)
    report = validate_collection(args.collection_root, args.schema, args.school_registry, args.division_registry)
    print(json.dumps(report, indent=2) + "\n", end="")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
