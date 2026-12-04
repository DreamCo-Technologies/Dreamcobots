#!/usr/bin/env python3
"""Offline preflight for DreamCo's Google curriculum and optional external references.

Reuses the canonical Google track registry and the existing freeCodeCamp catalog
and detailed-guide queue builder. It performs no web requests, media downloads,
transcript ingestion, model training, cloud provisioning, or release signing.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
GOOGLE_TRACK = Path("registry/google_bootcamp_track.json")
FCC_CATALOG = Path("buddy/bootcamp/sources/freecodecamp/catalog.json")
FCC_MANIFEST = Path("config/authorized-transcripts/manifest.json")


def _read_json(root: Path, relative: Path) -> Any:
    path = root / relative
    if not path.is_file():
        raise ValueError(f"required file missing: {relative.as_posix()}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read {relative.as_posix()}: {exc}") from exc


def audit_google_track(root: Path) -> dict[str, Any]:
    track = _read_json(root, GOOGLE_TRACK)
    errors: list[str] = []
    blockers: list[str] = []
    if track.get("schema") != "dreamco.google_bootcamp_track.v1":
        errors.append("unsupported_google_track_schema")
    modules = track.get("modules")
    expected = [f"GCAP-{index:03d}" for index in range(1, 16)]
    if not isinstance(modules, list):
        modules = []
        errors.append("google_modules_must_be_a_list")
    ids = [row.get("id") for row in modules if isinstance(row, dict)]
    if ids != expected:
        errors.append("google_module_ids_must_be_GCAP_001_through_GCAP_015_in_order")
    for index, row in enumerate(modules):
        if not isinstance(row, dict):
            errors.append(f"google_module_{index}_must_be_an_object")
            continue
        for field in ("capability_id", "title", "objective", "technical_scope", "practice_lab",
                      "acceptance_evidence", "safety_boundary"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                errors.append(f"google_module_{index}_missing_{field}")
        if row.get("canonical_division") is None:
            blockers.append(f"google_division_mapping_pending:{row.get('id', index)}")
    ownership = track.get("curriculum_ownership") or {}
    if ownership.get("external_category_dependencies") != []:
        errors.append("google_track_must_keep_dreamco_authored_taxonomy_independent")
    if ownership.get("preserve_existing_bootcamp") is not True:
        errors.append("google_track_must_preserve_existing_bootcamp")
    study_plan = track.get("study_plan_document")
    if not isinstance(study_plan, str) or not (root / study_plan).is_file():
        errors.append("google_study_plan_document_missing")
    target = track.get("capability_target") or {}
    base = target.get("base_capability_ids") or {}
    base_path = base.get("source_path_expected")
    base_file_exists = isinstance(base_path, str) and (root / base_path).is_file()
    if not base_file_exists:
        blockers.append("google_CAP_001_to_CAP_300_source_not_present")
    if base.get("verified_count", 0) != base.get("expected_count", 300):
        blockers.append("google_base_capability_set_not_verified")
    mapping = track.get("division_mapping_policy") or {}
    if mapping.get("current_main_registry_resolution") != "approved":
        blockers.append("google_canonical_division_crosswalk_not_approved")
    course_registry = _read_json(root, Path("config/buddy-course-track-registry.json"))
    runtime_tracks = course_registry.get("tracks") if isinstance(course_registry, dict) else []
    runtime_track = next(
        (row for row in runtime_tracks if isinstance(row, dict) and row.get("id") == "google-systems-engineering"),
        None,
    ) if isinstance(runtime_tracks, list) else None
    runtime_track_registered = bool(
        runtime_track
        and runtime_track.get("parser") == "google_bootcamp"
        and runtime_track.get("source") == GOOGLE_TRACK.as_posix()
        and runtime_track.get("learner_visible") is False
    )
    if not runtime_track_registered:
        errors.append("google_track_missing_or_misconfigured_in_buddy_course_track_registry")
    return {
        "status": "invalid" if errors else ("blocked" if blockers else "ready_for_review"),
        "registered_module_count": len(modules),
        "buddy_runtime_track_registered": runtime_track_registered,
        "expected_module_count": 15,
        "study_plan": study_plan,
        "base_capability_file_present": base_file_exists,
        "base_capabilities_verified": base.get("verified_count", 0),
        "division_mapping_status": mapping.get("current_main_registry_resolution"),
        "errors": errors,
        "blockers": sorted(set(blockers)),
        "truth_boundary": "The 15 GCAP module plans are DreamCo-authored drafts; they are not Google certifications, Google-endorsed courses, or verified mastery.",
    }


def audit_freecodecamp_track(root: Path) -> dict[str, Any]:
    catalog = _read_json(root, FCC_CATALOG)
    manifest = _read_json(root, FCC_MANIFEST)
    errors: list[str] = []
    blockers: list[str] = []
    if catalog.get("schema") != "dreamco.freecodecamp_catalog.v1":
        errors.append("unsupported_freecodecamp_catalog_schema")
    source = catalog.get("source") or {}
    if source.get("channel_id") != "UC8butISFwT-Wl7EV0hUK0BQ":
        errors.append("catalog_is_not_the_official_freecodecamp_channel")
    videos = catalog.get("videos")
    if not isinstance(videos, list) or not videos:
        errors.append("freecodecamp_catalog_must_contain_video_metadata_rows")
        videos = []
    if catalog.get("video_count") != len(videos):
        errors.append("freecodecamp_declared_video_count_does_not_match_rows")
    ids: list[str] = []
    categories = catalog.get("categories")
    if not isinstance(categories, list) or not categories:
        errors.append("freecodecamp_catalog_categories_must_be_a_non_empty_list")
        categories = []
    category_ids = {
        row.get("id") for row in categories
        if isinstance(row, dict) and isinstance(row.get("id"), str)
    }
    for index, row in enumerate(videos):
        if not isinstance(row, dict):
            errors.append(f"freecodecamp_video_{index}_must_be_an_object")
            continue
        video_id = row.get("video_id")
        if not isinstance(video_id, str) or not video_id.strip():
            errors.append(f"freecodecamp_video_{index}_missing_video_id")
        else:
            ids.append(video_id)
        if not isinstance(row.get("title"), str) or not row["title"].strip():
            errors.append(f"freecodecamp_video_{index}_missing_title")
        if not isinstance(row.get("url"), str) or not row["url"].startswith("https://"):
            errors.append(f"freecodecamp_video_{index}_invalid_https_url")
        assigned = row.get("categories")
        if not isinstance(assigned, list) or not assigned:
            errors.append(f"freecodecamp_video_{index}_missing_categories")
        elif any(category not in category_ids for category in assigned):
            errors.append(f"freecodecamp_video_{index}_contains_unknown_category")
    if len(ids) != len(set(ids)):
        errors.append("freecodecamp_catalog_contains_duplicate_video_ids")
    inventory = catalog.get("inventory") or {}
    observed = inventory.get("observed_entry_count")
    expected = inventory.get("expected_entry_count")
    if observed != len(videos):
        errors.append("freecodecamp_inventory_observed_count_does_not_match_rows")
    inventory_complete = (
        catalog.get("inventory_status") == "complete"
        and inventory.get("complete") is True
        and observed == len(videos)
        and expected == len(videos)
        and inventory.get("null_entry_count") == 0
        and inventory.get("duplicate_video_id_count") == 0
    )
    if not inventory_complete:
        blockers.append("freecodecamp_upstream_video_inventory_not_proven_complete")
    policy = catalog.get("rights_policy") or {}
    if policy.get("media_download_enabled") is not False:
        errors.append("freecodecamp_media_download_must_remain_disabled")
    if policy.get("transcript_ingestion_enabled") is not False:
        errors.append("freecodecamp_transcript_ingestion_must_remain_disabled")
    if policy.get("model_training_requires_review") is not True:
        errors.append("freecodecamp_model_training_must_require_item_level_review")
    manifest_policy = manifest.get("rights_policy") or {}
    if manifest.get("schema") != "dreamco.authorized_transcript_manifest.v1":
        errors.append("unsupported_freecodecamp_transcript_manifest_schema")
    if manifest_policy.get("automatic_caption_scraping") is not False:
        errors.append("automatic_caption_scraping_must_remain_disabled")
    if manifest_policy.get("automatic_transcript_download") is not False:
        errors.append("automatic_transcript_download_must_remain_disabled")
    if manifest_policy.get("automatic_model_training") is not False:
        errors.append("automatic_model_training_must_remain_disabled")

    # Delegate detailed permission/path/hash checks to the existing canonical queue builder.
    sys.path.insert(0, str(root))
    try:
        from tools.build_freecodecamp_study_guides import build_work_queue
        queue = build_work_queue(catalog, manifest, root=root)
    except (ImportError, OSError, ValueError) as exc:
        errors.append(f"canonical_freecodecamp_queue_builder_failed:{type(exc).__name__}:{exc}")
        queue = {}
    authorized = int(queue.get("authorized_for_guide_count", 0))
    approved = int(queue.get("guide_approved_count", 0))
    if authorized < len(videos):
        blockers.append("freecodecamp_some_video_guides_lack_item_level_study_derivative_and_evaluation_permissions")
    if approved < len(videos):
        blockers.append("freecodecamp_not_all_catalogued_video_guides_have_human_approval")
    return {
        "status": "invalid" if errors else ("blocked" if blockers else "ready_for_review"),
        "catalog_video_count": len(videos),
        "inventory_status": catalog.get("inventory_status"),
        "inventory_complete": inventory_complete,
        "authorized_for_detailed_guide_count": authorized,
        "human_approved_guide_count": approved,
        "pending_or_blocked_count": queue.get("pending_or_blocked_count"),
        "transcripts_downloaded": queue.get("transcripts_downloaded", False),
        "model_training_started": queue.get("model_training_started", False),
        "errors": errors,
        "blockers": sorted(set(blockers)),
        "truth_boundary": "Catalog metadata is not a transcript, completed study guide, training permission, model training, or mastery evidence.",
    }


def build_report(root: Path = ROOT) -> dict[str, Any]:
    google = audit_google_track(root)
    freecodecamp = audit_freecodecamp_track(root)
    return {
        "schema": "dreamco.bootcamp_track_readiness.v1",
        "validation_status": "passed" if not google["errors"] else "failed",
        "release_readiness": "blocked" if google["errors"] or google["blockers"] else "ready_for_review",
        "curriculum_tracks": {"google": google},
        "optional_references": {"freecodecamp": freecodecamp},
        "errors": list(google["errors"]),
        "blockers": sorted(set(google["blockers"])),
        "optional_reference_validation_status": "passed" if not freecodecamp["errors"] else "failed",
        "optional_reference_errors": list(freecodecamp["errors"]),
        "optional_reference_blockers": sorted(set(freecodecamp["blockers"])),
        "execution": {
            "network_access": False,
            "media_downloads": False,
            "transcript_downloads": False,
            "model_training": False,
            "cloud_jobs": False,
        },
        "truth_boundary": "This preflight gates the DreamCo-authored curriculum only. External source metadata is optional and separately rights-reviewed; its gaps never block the canonical Bootcamp or authorize study, training, mastery, or production claims.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root (defaults to this checkout)")
    parser.add_argument("--output", type=Path, help="optional JSON report path")
    args = parser.parse_args(argv)
    try:
        report = build_report(args.root.resolve())
    except (OSError, ValueError) as exc:
        print(json.dumps({"validation_status": "failed", "error": str(exc)}, indent=2), file=sys.stderr)
        return 2
    rendered = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0 if report["validation_status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
