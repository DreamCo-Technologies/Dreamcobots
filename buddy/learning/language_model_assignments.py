"""Offline review queue for independent-model language curriculum assignments.

Catalog metadata never grants training, evaluation, tokenization or execution
authority. This module only enumerates review work from exact local inputs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from buddy.learning.programming_language_registry import ROOT, load_catalog

FLEET = "config/model-fleet-120-registry.json"
CATALOG = "config/buddy-global-programming-language-catalog.json"
PRIORITY_LANGUAGES = ("python", "c", "cpp", "rust", "swift")
MAX_PAGE = 200
SCHEMA = "dreamco.language_model_assignment_queue.v1"


def _digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode()
    ).hexdigest()


def _models(root: Path) -> list[dict[str, str]]:
    fleet = json.loads((root / FLEET).read_text(encoding="utf-8"))
    rows = []
    for family, key, count in (
        ("masterbot", "masterbot_models", 65),
        ("domain", "domain_models", 55),
    ):
        records = fleet.get(key)
        if not isinstance(records, list) or len(records) != count:
            raise ValueError(
                f"{family} inventory must have {count} independent targets"
            )
        for record in records:
            model_id, version = record.get("model_id"), record.get("model_version")
            if (
                not isinstance(model_id, str)
                or not model_id.startswith(f"dreamco/{family}/")
                or not isinstance(version, str)
                or not version
                or record.get("independent_initialization") is not True
                or record.get("shared_trainable_weights") is not False
                or record.get("adapter_only_qualifies") is not False
                or record.get("training_scope") != "all_model_parameters_full_weight"
            ):
                raise ValueError("non-independent or malformed model target")
            rows.append(
                {"family": family, "model_id": model_id, "model_version": version}
            )
    if len({row["model_id"] for row in rows}) != 120:
        raise ValueError("model identifiers must be unique")
    return sorted(rows, key=lambda row: (row["family"], row["model_id"]))


def assignment_page(
    root: Path = ROOT, *, limit: int = MAX_PAGE, cursor: str | None = None
) -> dict[str, Any]:
    """Return one deterministic page of the complete non-executable review queue."""
    if type(limit) is not int or not 1 <= limit <= MAX_PAGE:
        raise ValueError("limit must be between 1 and 200")
    sources = {
        path: hashlib.sha256((root / path).read_bytes()).hexdigest()
        for path in (FLEET, CATALOG)
    }
    models = _models(root)
    languages = load_catalog(root)["languages"]
    if not set(PRIORITY_LANGUAGES).issubset(row["id"] for row in languages):
        raise ValueError("canonical priority language profiles missing")
    if any(
        row.get("source_review_status") != "first_party_source_review_required"
        for row in languages
    ):
        raise ValueError("catalog cannot grant source review")
    priority = {language: index for index, language in enumerate(PRIORITY_LANGUAGES)}
    languages = sorted(
        languages, key=lambda row: (priority.get(row["id"], len(priority)), row["id"])
    )
    # Bind cursors to exact input bytes, not just inventory count or names.
    if any(
        hashlib.sha256((root / path).read_bytes()).hexdigest() != digest
        for path, digest in sources.items()
    ):
        raise ValueError("assignment sources changed while being read")
    snapshot = _digest(
        {"schema": SCHEMA, "sources": sources, "priority": PRIORITY_LANGUAGES}
    )
    total = len(models) * len(languages)
    offset = 0
    if cursor is not None:
        digest, sep, position = cursor.partition(":")
        if (
            not sep
            or digest != snapshot
            or not position.isascii()
            or not position.isdecimal()
            or len(position) > 8
        ):
            raise ValueError("stale or invalid assignment cursor")
        offset = int(position)
        if not 0 <= offset < total or str(offset) != position:
            raise ValueError("assignment cursor outside inventory")
    end = min(total, offset + limit)
    rows = []
    for index in range(offset, end):
        language, model = languages[index // len(models)], models[index % len(models)]
        identity = {
            **model,
            "language_id": language["id"],
            "language_kind": language["language_kind"],
        }
        priority_label = (
            "core_language" if language["id"] in priority else "extended_language"
        )
        rows.append(
            {
                **identity,
                "assignment_id": _digest({"identity": identity, "snapshot": snapshot}),
                "scheduler_resource": f"global-programming-languages:language-{language['id']}",
                "priority": priority_label,
                "status": "BLOCKED_SOURCE_AND_CORPUS_REVIEW",
                "authorization": False,
                "tokenizer_training": "BLOCKED_RIGHTS_CLEARED_MODEL_OWNED_CORPUS_REQUIRED",
                "token_training": "BLOCKED_EXACT_TOKENIZER_AND_TRAIN_SPLIT_REQUIRED",
                "weight_training": "BLOCKED_MODEL_OWNED_DATASET_OPTIMIZER_AND_RUNTIME_REQUIRED",
                "evaluation": "BLOCKED_INDEPENDENT_PRIVATE_HOLDOUT_AND_CHECKPOINT_REQUIRED",
                "mastery": False,
            }
        )
    return {
        "schema": SCHEMA,
        "snapshot": snapshot,
        "source_sha256": sources,
        "model_count": len(models),
        "language_count": len(languages),
        "total_assignments": total,
        "priority_assignments": len(priority) * len(models),
        "blocked_assignments": total,
        "authorized_assignments": 0,
        "verified_learning_assignments": 0,
        "scope": "technical_language_profiles_only_not_natural_language",
        "offset": offset,
        "next_cursor": f"{snapshot}:{end}" if end < total else None,
        "assignments": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=MAX_PAGE)
    parser.add_argument("--cursor")
    args = parser.parse_args()
    print(json.dumps(assignment_page(limit=args.limit, cursor=args.cursor), indent=2))


if __name__ == "__main__":
    main()
