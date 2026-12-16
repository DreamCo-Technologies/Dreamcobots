#!/usr/bin/env python3
"""Create auditable, review-pending learning maps for all 120 canonical divisions."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIVISIONS = ROOT / "config/generated/canonical-120-division-catalog.json"
BLUEPRINT = ROOT / "config/dreamco-proprietary-education-curriculum.json"
OUTPUT = ROOT / "data/dreamco_training/bootcamp/generated/division-learning-maps.v1.json"

ROUTES = {
    "ai-machine-learning": ("ai", "model", "llm", "machine", "intelligence", "agent", "data"),
    "software-computer-engineering": ("code", "software", "computer", "dev", "api", "platform", "infra", "database"),
    "robotics-autonomous-systems": ("robot", "automation", "industrial", "transport", "vehicle", "drone"),
    "cybersecurity-infrastructure": ("cyber", "security", "protect", "network", "cloud", "infra", "admin"),
    "business-entrepreneurship-commercial": ("sales", "market", "finance", "retail", "business", "trade", "payment", "realestate", "agency"),
    "science-mathematics-research": ("science", "research", "health", "agriculture", "planet", "energy", "food", "construction"),
    "human-development-professional-applied": ("education", "people", "community", "social", "legal", "personal", "arts", "content", "influence")
}


def build() -> dict:
    catalog = json.loads(DIVISIONS.read_text(encoding="utf-8"))
    blueprint = json.loads(BLUEPRINT.read_text(encoding="utf-8"))
    colleges = {row["id"]: row for row in blueprint["colleges"]}
    items = []
    for division in catalog["divisions"]:
        name = str(division["division_name"]).casefold().replace("-", " ")
        scores = {
            college_id: sum(1 for term in terms if term in name)
            for college_id, terms in ROUTES.items()
        }
        best = max(scores.values(), default=0)
        proposed = [key for key, score in scores.items() if score == best and score > 0]
        items.append({
            "division_id": division["division_id"],
            "division_name": division["division_name"],
            "division_type": division["division_type"],
            "model_id": division["model_id"],
            "proposed_college_routes": [
                {"college_id": key, "college": colleges[key]["name"], "match_score": scores[key]}
                for key in proposed
            ],
            "mapping_status": "suggested_needs_owner_review" if proposed else "unmapped_needs_owner_review",
            "curriculum_level_routes": [f'{college_id}-g0' for college_id in proposed],
            "mastery_awarded": False,
            "training_permission_granted": False
        })
    return {
        "schema": "dreamco.bootcamp.division_learning_maps.v1",
        "summary": {
            "division_count": len(items),
            "mapped_suggestions": sum(bool(row["proposed_college_routes"]) for row in items),
            "unmapped": sum(not row["proposed_college_routes"] for row in items),
            "owner_approved_mappings": 0,
            "mastery_awards": 0
        },
        "mapping_policy": "Name-based suggestions are not canonical ownership decisions. Every route requires division-owner review before assignment.",
        "items": items
    }


if __name__ == "__main__":
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    payload = build()
    OUTPUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(payload["summary"], sort_keys=True))
