#!/usr/bin/env python3
"""Build an owner-reviewable 100-topic -> canonical 65-MasterBot routing matrix.

The output is a planning artifact only. It does not approve data, train models,
or certify a topic-to-division mapping. The canonical MasterBot registry remains
the sole source of division identity.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config/masterbot-65-registry.json"
TOPICS = ROOT / "config/dreamco-100-topic-curriculum.json"
OUTPUT = ROOT / "config/generated/65-division-100-topic-matrix.json"

# Topic-domain -> canonical MasterBot IDs. These are explicit routing proposals,
# not authoritative ownership decisions; every generated route requires review.
DOMAIN_ROUTES: dict[str, list[int]] = {
    "software_engineering": [41, 4, 7, 9, 50, 56],
    "machine_learning": [4, 45, 47, 48, 49, 51, 53, 54, 60],
    "mathematics": [30, 7, 18, 51, 61],
    "medical_life_sciences": [25, 43, 36, 55, 30],
    "physical_sciences_engineering": [30, 20, 34, 35, 61, 53, 33],
    "cybersecurity_safety": [24, 56, 32, 50, 4, 58],
    "occupational_workforce": [19, 26, 37, 55, 27, 28, 29, 33, 34, 35, 43, 44, 58],
    "business_finance": [1, 2, 3, 5, 6, 8, 10, 11, 14, 17, 21, 22, 39, 40, 42, 57, 59, 64],
    "law_governance": [23, 32, 37, 55, 56, 58],
    "reasoning_agents": [15, 18, 45, 46, 47, 48, 49, 51, 60, 62, 63, 65],
}


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_matrix(registry: dict[str, Any], curriculum: dict[str, Any]) -> dict[str, Any]:
    divisions = registry.get("divisions", [])
    topics = curriculum.get("topics", [])
    if registry.get("canonical_count") != 65 or len(divisions) != 65:
        raise ValueError("canonical registry must contain exactly 65 MasterBots")
    ids = [int(row["id"]) for row in divisions]
    if sorted(ids) != list(range(1, 66)) or len(set(ids)) != 65:
        raise ValueError("canonical MasterBot IDs must be unique and exactly 1..65")
    if curriculum.get("topic_count") != 100 or len(topics) != 100:
        raise ValueError("curriculum must contain exactly 100 topics")
    topic_ids = [int(row["topic_id"]) for row in topics]
    if sorted(topic_ids) != list(range(1, 101)) or len(set(topic_ids)) != 100:
        raise ValueError("topic IDs must be unique and exactly 1..100")

    division_by_id = {int(row["id"]): row for row in divisions}
    for domain, route_ids in DOMAIN_ROUTES.items():
        if not route_ids or any(route_id not in division_by_id for route_id in route_ids):
            raise ValueError(f"invalid canonical MasterBot route for domain {domain}")

    assignments: dict[int, list[dict[str, Any]]] = {division_id: [] for division_id in ids}
    topic_routes = []
    for topic in sorted(topics, key=lambda row: int(row["topic_id"])):
        topic_id = int(topic["topic_id"])
        domain = str(topic["domain_id"])
        if topic.get("phase") == "shared_backbone":
            primary_ids = list(ids)
            route_type = "shared_backbone"
        else:
            primary_ids = DOMAIN_ROUTES.get(domain)
            if not primary_ids:
                raise ValueError(f"no explicit topic route for domain {domain}")
            route_type = "division_specialist"
        primary = primary_ids[0]
        secondary = primary_ids[1:]
        for division_id in primary_ids:
            assignments[division_id].append({
                "topic_id": topic_id,
                "topic_title": topic["title"],
                "domain_id": domain,
                "route_type": route_type,
                "primary_owner": division_id == primary,
                "review_status": "OWNER_REVIEW_REQUIRED",
                "training_approved": False,
            })
        topic_routes.append({
            "topic_id": topic_id,
            "title": topic["title"],
            "domain_id": domain,
            "phase": topic["phase"],
            "route_type": route_type,
            "proposed_primary_masterbot": None if route_type == "shared_backbone" else {
                "id": primary,
                "name": division_by_id[primary]["name"],
            },
            "proposed_collaborators": [] if route_type == "shared_backbone" else [
                {"id": item, "name": division_by_id[item]["name"]}
                for item in secondary
            ],
            "shared_recipient_masterbot_ids": list(ids) if route_type == "shared_backbone" else [],
            "all_65_receive_shared_topic": route_type == "shared_backbone",
            "review_status": "OWNER_REVIEW_REQUIRED",
            "training_approved": False,
        })

    division_routes = []
    for division_id in ids:
        division = division_by_id[division_id]
        rows = sorted(assignments[division_id], key=lambda row: row["topic_id"])
        division_routes.append({
            "masterbot_id": division_id,
            "masterbot_name": division["name"],
            "shared_backbone_topic_ids": [
                row["topic_id"] for row in rows if row["route_type"] == "shared_backbone"
            ],
            "specialist_topic_ids": [
                row["topic_id"] for row in rows if row["route_type"] == "division_specialist"
            ],
            "topic_assignments": rows,
            "review_status": "OWNER_REVIEW_REQUIRED",
            "training_approved": False,
            "unresolved_topics": [],
        })

    return {
        "schema": "dreamco.division_100_topic_matrix.v1",
        "status": "PROPOSED_ROUTING_OWNER_REVIEW_REQUIRED_NOT_TRAINING_DATA",
        "source_of_truth": "config/masterbot-65-registry.json",
        "curriculum_source": "config/dreamco-100-topic-curriculum.json",
        "counts": {
            "masterbots": len(division_routes),
            "topics": len(topic_routes),
            "shared_backbone_topics": sum(1 for row in topic_routes if row["route_type"] == "shared_backbone"),
            "division_specialist_topics": sum(1 for row in topic_routes if row["route_type"] == "division_specialist"),
            "owner_review_required_routes": len(topic_routes),
            "training_approved_routes": 0,
        },
        "routing_policy": {
            "shared_backbone_topics": "Topics 1-32 and 91-100 are common curriculum candidates for all 65 lanes.",
            "specialist_topics": "Topics 33-90 route to proposed domain MasterBots and collaborators.",
            "primary_ownership": "One proposed primary owner per specialist topic; collaborators do not duplicate ownership.",
            "approval": "All routes are suggestions. Owner approval and data-rights approval are separate gates.",
            "privacy": "Do not place personal, confidential, secret, or private holdout content in this matrix.",
        },
        "topic_routes": topic_routes,
        "division_routes": division_routes,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--registry", type=Path, default=REGISTRY)
    parser.add_argument("--topics", type=Path, default=TOPICS)
    parser.add_argument("--out", type=Path, default=OUTPUT)
    args = parser.parse_args()
    matrix = build_matrix(_load(args.registry), _load(args.topics))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(matrix, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.out), **matrix["counts"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
