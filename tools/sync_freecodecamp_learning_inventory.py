"""Synchronize optional freeCodeCamp reference metadata only.

This script never updates the canonical DreamCo curriculum policy, lesson counts,
taxonomy, learner routing, training permissions, media, or transcripts.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CATALOG = Path("buddy/bootcamp/sources/freecodecamp/catalog.json")
LEARNING_PATH = Path("config/freecodecamp-complete-learning-path.json")
OPTIONAL_INVENTORY = Path("config/optional-external-reference-inventory.json")


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_payloads(root: Path = ROOT) -> tuple[dict, dict]:
    catalog = read_json(root / CATALOG)
    videos = catalog.get("videos")
    inventory = catalog.get("inventory") or {}
    if not isinstance(videos, list) or catalog.get("video_count") != len(videos):
        raise ValueError("optional freeCodeCamp video_count does not match catalog rows")
    ids = [row.get("video_id") for row in videos]
    if any(not isinstance(value, str) or not value for value in ids) or len(ids) != len(set(ids)):
        raise ValueError("optional freeCodeCamp catalog contains missing or duplicate video IDs")
    if inventory.get("observed_entry_count") != len(videos):
        raise ValueError("optional freeCodeCamp observed_entry_count does not match video rows")
    complete = (
        inventory.get("complete") is True
        and inventory.get("expected_entry_count") == len(videos)
        and inventory.get("observed_entry_count") == len(videos)
        and inventory.get("null_entry_count") == 0
        and inventory.get("duplicate_video_id_count") == 0
    )
    if catalog.get("inventory_status") != ("complete" if complete else "partial"):
        raise ValueError("optional freeCodeCamp inventory_status conflicts with its evidence")

    learning = read_json(root / LEARNING_PATH)
    learning["youtube_video_inventory"] = {
        "catalog_path": CATALOG.as_posix(),
        "observed_video_count": len(videos),
        "expected_entry_count": inventory.get("expected_entry_count"),
        "inventory_complete": complete,
        "inventory_status": "complete" if complete else "partial",
        "enumerator": inventory.get("enumerator"),
        "enumerator_version": inventory.get("enumerator_version"),
        "completeness_basis": inventory.get("completeness_basis"),
        "verified_at": catalog.get("generated_at"),
        "reference_only": True,
        "not_part_of_canonical_taxonomy": True,
        "not_a_course_track": True,
        "not_a_curriculum_dependency": True,
        "training_permission": False,
        "refresh_requirement": "Keep partial status until the upstream inventory is independently verified.",
    }

    optional = read_json(root / OPTIONAL_INVENTORY)
    optional.setdefault("sources", {})["freeCodeCamp"] = {
        "catalog_path": CATALOG.as_posix(),
        "observed_video_count": len(videos),
        "expected_video_count": inventory.get("expected_entry_count"),
        "inventory_status": "complete" if complete else "partial",
        "reference_only": True,
        "not_part_of_canonical_taxonomy": True,
        "not_a_course_track": True,
        "not_a_curriculum_dependency": True,
        "learner_visible": False,
        "training_permission": False,
        "transcript_ingestion": False,
        "media_download": False,
        "rights_review_required": "item_level",
    }
    return learning, optional


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if optional reference metadata is stale")
    args = parser.parse_args()
    learning, optional = build_payloads()
    outputs = {
        ROOT / LEARNING_PATH: json.dumps(learning, ensure_ascii=False, indent=2) + "\n",
        ROOT / OPTIONAL_INVENTORY: json.dumps(optional, ensure_ascii=False, indent=2) + "\n",
    }
    stale = [path for path, content in outputs.items()
             if not path.exists() or path.read_text(encoding="utf-8") != content]
    if args.check:
        if stale:
            raise SystemExit("optional external reference metadata is stale: " + ", ".join(p.relative_to(ROOT).as_posix() for p in stale))
        print("Optional external reference metadata: PASS")
        return 0
    for path, content in outputs.items():
        path.write_text(content, encoding="utf-8")
    print(f"Optional reference metadata synchronized ({learning['youtube_video_inventory']['observed_video_count']} records; no curriculum or training permission)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
