"""Map approved Bootcamp sources to the canonical 65 learning lanes.

This module plans coverage only. It never downloads content or starts training.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

from buddy.bootcamp.source_registry import SourceKind, SourceRecord, evaluate_source


def _source_evidence(source: SourceRecord) -> dict[str, Any]:
    return {
        "source_id": source.source_id,
        "kind": source.kind.value,
        "uri": source.uri,
        "revision_id": source.revision_id,
        "content_sha256": source.content_sha256,
        "license_id": source.license_id,
        "owner_or_author": source.owner_or_author,
        "retrieved_at": source.retrieved_at,
        "terms_reviewed_at": source.terms_reviewed_at,
        "commercial_use": source.commercial_use,
        "redistribution_allowed": source.redistribution_allowed,
        "user_selected": source.user_selected,
    }


def build_division_source_plan(
    registry: Mapping[str, Any],
    sources: Iterable[SourceRecord],
    source_divisions: Mapping[str, Iterable[int]],
    *,
    commercial_training: bool = True,
) -> dict[str, Any]:
    """Return an auditable per-division source plan for every canonical lane.

    A source is assigned only to the explicitly selected division IDs. A source
    with no assignment is retained in the global decision list but cannot
    silently feed every division.
    """
    divisions = registry.get("divisions")
    if not isinstance(divisions, list) or len(divisions) != 65:
        raise ValueError("canonical registry must contain exactly 65 divisions")

    by_id: dict[int, Mapping[str, Any]] = {}
    for item in divisions:
        if not isinstance(item, Mapping):
            raise ValueError("each division must be an object")
        division_id = item.get("id")
        if isinstance(division_id, bool) or not isinstance(division_id, int) or division_id in by_id:
            raise ValueError("division IDs must be unique integers")
        if not str(item.get("name", "")).strip():
            raise ValueError(f"division {division_id} has no name")
        by_id[division_id] = item
    if set(by_id) != set(range(1, 66)):
        raise ValueError("canonical division IDs must be exactly 1 through 65")

    source_list = list(sources)
    source_ids = [source.source_id for source in source_list]
    if any(not isinstance(source_id, str) or not source_id.strip() for source_id in source_ids):
        raise ValueError("source_id values must be non-empty strings")
    if len(source_ids) != len(set(source_ids)):
        raise ValueError("source_id values must be unique")
    if any(not isinstance(source.kind, SourceKind) for source in source_list):
        raise ValueError("every source must declare a recognized SourceKind")

    assignments: dict[str, set[int]] = {}
    for source_id, target_ids in source_divisions.items():
        targets = list(target_ids)
        if len(targets) != len(set(targets)):
            raise ValueError(f"duplicate division assignment for source {source_id}")
        if any(isinstance(target, bool) or not isinstance(target, int) or target not in by_id
               for target in targets):
            raise ValueError(f"source {source_id} references an unknown division")
        assignments[source_id] = set(targets)

    source_by_id = {source.source_id: source for source in source_list}
    decisions = {
        source.source_id: evaluate_source(
            source, commercial_training=commercial_training
        )
        for source in source_list
    }
    unknown_source_ids = set(source_divisions) - set(decisions)
    if unknown_source_ids:
        raise ValueError(f"assignments reference unknown sources: {sorted(unknown_source_ids)}")

    lanes: list[dict[str, Any]] = []
    for division_id in range(1, 66):
        division = by_id[division_id]
        assigned: list[dict[str, Any]] = []
        for source_id, targets in assignments.items():
            if division_id in targets:
                decision = decisions[source_id]
                assigned.append({
                    **_source_evidence(source_by_id[source_id]),
                    "decision": decision.use.value,
                    "reasons": list(decision.reasons),
                    "obligations": list(decision.obligations),
                })
        approved = sum(item["decision"] == "training_approved" for item in assigned)
        lanes.append({
            "division_id": division_id,
            "division_name": str(division["name"]),
            "sources": assigned,
            "approved_source_count": approved,
            "training_eligible": approved > 0,
            "training_started": False,
        })

    return {
        "schema": "dreamco.bootcamp.division_source_plan.v1",
        "canonical_division_count": 65,
        "covered_division_count": sum(lane["approved_source_count"] > 0 for lane in lanes),
        "uncovered_division_ids": [
            lane["division_id"] for lane in lanes if not lane["training_eligible"]
        ],
        "source_decisions": [
            {
                **_source_evidence(source),
                "decision": decisions[source.source_id].use.value,
                "reasons": list(decisions[source.source_id].reasons),
                "obligations": list(decisions[source.source_id].obligations),
            }
            for source in source_list
        ],
        "divisions": lanes,
        "training_started": False,
    }
