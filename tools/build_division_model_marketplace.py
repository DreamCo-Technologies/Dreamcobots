"""Build auditable trainability and product-readiness manifests for all 65 divisions.

The builder creates plans only. It does not ingest data, train weights, grant rights,
publish endpoints, set prices, or mark a model sellable.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from tools.build_dreamco_training_factory import FILES as FACTORY_FILES, _load, build_factory_plan

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config/masterbot-65-registry.json"
POLICY = ROOT / "config/division-model-productization.json"


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def build_productization_plan(registry: dict[str, Any], policy: dict[str, Any], factory_plan: dict[str, Any] | None = None) -> dict[str, Any]:
    divisions = registry.get("divisions", [])
    ids = [int(item["id"]) for item in divisions]
    names = [item["name"] for item in divisions]
    if len(divisions) != 65 or len(set(ids)) != 65 or set(ids) != set(range(1, 66)):
        raise ValueError("canonical MasterBot registry must contain IDs 1 through 65 exactly once")
    if len(set(names)) != 65:
        raise ValueError("canonical MasterBot division names must be unique")
    lifecycle = policy.get("lifecycle", [])
    if not lifecycle or lifecycle[0] != "DISCOVERED" or "SELLABLE" not in lifecycle:
        raise ValueError("lifecycle must include DISCOVERED and SELLABLE states")
    gate = policy.get("sellable_gate", {})
    checks = gate.get("checks", [])
    if len(checks) < 12 or len(set(checks)) != len(checks) or gate.get("default_status") != "NOT_SELLABLE":
        raise ValueError("commercial sellability gate must contain unique checks and default to NOT_SELLABLE")
    offers = policy.get("commercial_offers", [])
    if len(offers) < 3 or len({x.get("id") for x in offers}) != len(offers):
        raise ValueError("commercial offer catalog must contain uniquely identified offers")
    if factory_plan is None:
        factory_configs = {name: _load(path) for name, path in FACTORY_FILES.items()}
        factory_plan = build_factory_plan(factory_configs)
    factory_lanes = {int(row["masterbot_id"]): row for row in factory_plan.get("lanes", [])}
    if set(factory_lanes) != set(ids):
        raise ValueError("training factory must provide exactly one specialization lane for every canonical division")
    products = []
    for division in sorted(divisions, key=lambda item: int(item["id"])):
        division_id = int(division["id"])
        name = division["name"]
        slug = slugify(name)
        lane = factory_lanes[division_id]
        products.append({
            "division_id": division_id,
            "division_name": name,
            "product_id": f"dreamco-{slug}-specialist",
            "model_id": f"dreamco/{slug}-specialist",
            "adapter_id": f"adapter-{division_id:03d}-{slug}",
            "training_lane": f"dreamco-owned-lane-{division_id:03d}",
            "primary_owner": name,
            "secondary_collaboration": "Use collaborator links; never duplicate primary ownership.",
            "specialization_source": "Canonical registry identity plus the existing division-specific Hugging Face taxonomy route, University domain crosswalk, capability packs, and owner-approved task mapping.",
            "taxonomy_discovery_lane": lane["taxonomy_discovery_lane"],
            "capability_pack_ids": lane.get("capability_pack_ids", []),
            "university_domain_id": lane.get("university_domain_id"),
            "university_domain_routes": lane.get("university_domain_routes", []),
            "university_course_ids": lane.get("university_course_ids", []),
            "resource_readiness": lane.get("resource_readiness", "UNKNOWN"),
            "task_families": lane.get("task_families", []),
            "required_capabilities": policy.get("required_capabilities_per_division", []),
            "architecture": policy.get("default_architecture", {}),
            "lifecycle_state": "DISCOVERED",
            "trainability_status": "TRAINABLE_AFTER_DATA_RIGHTS_AND_COMPUTE_GATES",
            "dataset_status": "NOT_INGESTED",
            "training_status": "NOT_RUN",
            "evaluation_status": "NOT_RUN",
            "certification_status": "NOT_CERTIFIED",
            "commercial_status": "NOT_SELLABLE",
            "sellable_gate": {
                "all_required": True,
                "checks": checks,
                "passed": [],
                "failed_or_pending": checks,
                "auto_promotion": False
            },
            "commercial_offers": [offer["id"] for offer in offers],
            "pricing_status": "UNPRICED_REQUIRES_COST_AND_MARKET_REVIEW",
            "model_card": {
                "required": True,
                "fields": ["intended_use", "out_of_scope_use", "base_model_and_revision", "adapter_or_checkpoint_hash",
                           "training_data_provenance", "licenses", "evaluation_results", "known_limitations",
                           "safety_controls", "deployment_requirements", "version_and_rollback"]
            },
            "artifact_contract": {
                "required": ["model_card.json", "provenance.json", "evaluation_report.json",
                             "safety_report.json", "checkpoint_manifest.json", "deployment_manifest.json"],
                "weight_distribution": "BLOCKED_UNTIL_LICENSE_AND_DERIVATIVE_RIGHTS_APPROVED"
            }
        })
    return {
        "schema": "dreamco.division_model_productization_plan.v1",
        "status": "65_DIVISION_PRODUCTS_SPECIFIED_NOT_TRAINED_NOT_SELLABLE",
        "canonical_registry": str(REGISTRY.relative_to(ROOT)),
        "coverage": {
            "canonical_divisions": len(products),
            "trainable_product_lanes": len(products),
            "division_task_assignments": sum(len(row["task_families"]) for row in products),
            "task_families_per_division": len(products[0]["task_families"]) if products else 0,
            "unique_product_ids": len({x["product_id"] for x in products}),
            "commercial_offer_types": len(offers),
            "sellability_gate_checks": len(checks)
        },
        "policy": {
            "architecture": policy["default_architecture"],
            "lifecycle": lifecycle,
            "sellable_gate": gate,
            "commercial_offers": offers,
            "revenue_policy": policy["revenue_policy"],
            "monitoring": policy["monitoring"]
        },
        "truth_boundary": {
            "manifest_generation_is_not_training": True,
            "training_started": False,
            "weights_created": False,
            "rights_approved": False,
            "models_certified": False,
            "products_sellable": False,
            "sellability_requires_every_gate_and_human_approval": True
        },
        "products": products
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "artifacts/division-model-marketplace/productization-plan.json"))
    args = parser.parse_args()
    plan = build_productization_plan(load_json(REGISTRY), load_json(POLICY))
    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": plan["status"], "coverage": plan["coverage"], "output": str(output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
