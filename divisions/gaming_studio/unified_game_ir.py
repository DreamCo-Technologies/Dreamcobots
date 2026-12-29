"""Offline game graph validation; estimates are not runtime measurements."""
from __future__ import annotations

import math


def validate_game_ir(document: dict) -> dict:
    """Reject invalid entities, dangling references and exceeded budgets."""
    entities = document["entities"]
    budget = document["budget"]
    limit = budget["max_entities"]
    if type(limit) is not int or limit < 1 or len(entities) > limit:
        raise ValueError("entity budget exceeded or invalid")
    ids = set()
    total = 0
    for entity in entities:
        identifier = entity["id"]
        if not isinstance(identifier, str) or not identifier or identifier in ids:
            raise ValueError("invalid or duplicate entity ID")
        ids.add(identifier)
        size = entity["estimated_bytes"]
        if type(size) is not int or size < 0:
            raise ValueError("invalid memory estimate")
        total += size
        pose = entity["position"]
        if len(pose) != 3 or any(
            type(v) not in (int, float) or not math.isfinite(v) for v in pose
        ):
            raise ValueError("invalid position")
    for event in document["events"]:
        if event["target"] not in ids:
            raise ValueError("dangling event target")
    maximum = budget["max_estimated_bytes"]
    if type(maximum) is not int or maximum < 0 or total > maximum:
        raise ValueError("estimated memory budget exceeded or invalid")
    return {"entities": len(ids), "estimated_bytes": total}
