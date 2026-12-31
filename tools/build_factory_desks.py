"""Publish only the prospective desk contract; never publish model inventory details."""

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "website/data/buddy-factory-desks.json"


def build():
    registry = json.loads((ROOT / "config/buddy/500-model-registry.json").read_text())
    inventory = json.loads((ROOT / "config/verified-model-inventory.json").read_text())
    if (
        registry["schema"] != "dreamco.buddy.500_model_registry.v1"
        or type(registry["model_count"]) is not int
        or registry["model_count"] < 1
        or registry["slots"] != {"start": 1, "end": registry["model_count"]}
        or registry["id_pattern"] != "buddy-model-{slot:03d}"
    ):
        raise ValueError("Unsupported desk registry")
    roles = registry["default_roles"]
    if len(roles) != 10 or len(set(roles)) != 10:
        raise ValueError("Invalid desk roles")
    if inventory["schema"] != "dreamco.verified_model_inventory.v1" or not isinstance(
        inventory["models"], list
    ):
        raise ValueError("Invalid verified inventory")
    specialist = json.loads(
        (ROOT / "website/data/specialist-repository-registry.json").read_text()
    )
    if specialist["schema"] != "dreamco.specialist_repository_registry.v1":
        raise ValueError("Invalid specialist registry")
    repositories = ["Dreamcobots"] + [
        row["repository"] for row in specialist["specialist_repositories"]
    ]
    if len(set(repositories)) != len(repositories) or not all(
        re.fullmatch(r"[A-Za-z0-9_-]{1,100}", item) for item in repositories
    ):
        raise ValueError("Invalid repository roster")
    return {
        "schema": "dreamco.factory_desk_public.v1",
        "slot_count": registry["model_count"],
        "id_pattern": registry["id_pattern"],
        "roles": roles,
        "repositories": repositories,
        "inventory_records": len(inventory["models"]),
        "inventory_status": (
            "empty" if not inventory["models"] else "reviewed_projection_required"
        ),
        "assignment_status": "not_published",
        "live_execution_verified": False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = json.dumps(build(), indent=2, sort_keys=True) + "\n"
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text() != content:
            raise SystemExit("Factory projection stale")
    else:
        OUTPUT.write_text(content)


if __name__ == "__main__":
    main()
