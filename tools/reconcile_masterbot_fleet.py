#!/usr/bin/env python3
"""Reconcile 65 MasterBots, 55 domain divisions, and 20 shared-platform services."""
from __future__ import annotations
import argparse, json, re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "masterbots": ROOT / "config/masterbot-65-registry.json",
    "crosswalk": ROOT / "config/generated/masterbot-55-domain-crosswalk.json",
    "domains": ROOT / "config/domain-55-training-registry.json",
    "catalog": ROOT / "config/generated/bots.catalog.json",
    "models": ROOT / "config/model-fleet-120-registry.json",
    "assignments": ROOT / "config/ai-college-task-assignments.json",
    "mission_contracts": ROOT / "config/masterbot-65-mission-contracts.json",
    "resource_map": ROOT / "config/generated/division-resource-readiness-map.json",
}
JSON_OUTPUT = ROOT / "config/generated/masterbot-fleet-reconciliation.json"
REPORT_OUTPUT = ROOT / "reports/MASTERBOT_FLEET_RECONCILIATION.md"
TIERS = ("tier_1_ai", "tier_2_robot", "tier_3_swarm_collaboration", "tier_4_human_mandatory")


def slug(name: str) -> str:
    return re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", name).lower()


def build_reconciliation(masterbots: dict[str, Any], crosswalk: dict[str, Any],
                         domains: dict[str, Any], catalog: dict[str, Any],
                         models: dict[str, Any], assignments: dict[str, Any],
                         mission_contracts: dict[str, Any], resource_map: dict[str, Any],
                         shared_manifests: dict[int, dict[str, Any] | None]) -> dict[str, Any]:
    master_rows = masterbots.get("divisions", [])
    domain_rows = domains.get("domains", [])
    x_master, x_domains = crosswalk.get("masterbots", []), crosswalk.get("domains", [])
    counts = crosswalk.get("counts", {})
    if masterbots.get("canonical_count") != 65 or len(master_rows) != 65:
        raise ValueError("MasterBot registry must contain exactly 65 identities")
    if domains.get("canonical_count") != 55 or len(domain_rows) != 55 or domains.get("independent_models") is not True:
        raise ValueError("domain registry must contain exactly 55 independent models")
    if len(x_master) != 65 or len(x_domains) != 55:
        raise ValueError("crosswalk must contain 65 MasterBots and 55 domain divisions")
    ids, names = [x.get("id") for x in master_rows], [x.get("name") for x in master_rows]
    if sorted(ids) != list(range(1, 66)) or len(set(names)) != 65:
        raise ValueError("MasterBot IDs must be 1..65 with unique names")
    x_by_id = {x.get("masterbot_id"): x for x in x_master}
    if len(x_by_id) != 65 or set(x_by_id) != set(ids):
        raise ValueError("crosswalk must map each MasterBot exactly once")
    registry_names = {row["id"]: row["name"] for row in master_rows}
    if any(x.get("masterbot_name") != registry_names[x["masterbot_id"]] for x in x_master):
        raise ValueError("MasterBot crosswalk names must match canonical registry names")
    primary = [x for x in x_master if x.get("shared_platform_service") is False]
    shared = [x for x in x_master if x.get("shared_platform_service") is True]
    if len(primary) != 45 or len(shared) != 20:
        raise ValueError("crosswalk must distinguish 45 primary and 20 shared-platform MasterBots")
    expected = {"masterbots": 65, "domain_divisions": 55, "approved_primary_domain_mappings": 45,
                "approved_collaborator_mappings": 10, "approved_shared_platform_services": 20,
                "unresolved_masterbots": 0, "unresolved_domain_divisions": 0, "domains_without_primary_owner": 10}
    if any(counts.get(k) != v for k, v in expected.items()):
        raise ValueError("crosswalk does not satisfy approved 65/55/45/10/20 zero-unresolved contract")
    if {x.get("domain_id") for x in domain_rows} != {x.get("domain_id") for x in x_domains}:
        raise ValueError("domain registry and crosswalk must cover the same 55 domains")
    mission_rows = mission_contracts.get("divisions", [])
    if mission_contracts.get("canonical_count") != 65 or len(mission_rows) != 65:
        raise ValueError("mission contract registry must contain 65 canonical MasterBot lanes")
    mission_by_id = {x.get("masterbot_id"): x for x in mission_rows}
    if set(mission_by_id) != set(ids) or any(mission_by_id[i].get("masterbot_name") != registry_names[i] for i in ids):
        raise ValueError("mission contracts must map all 65 canonical MasterBot identities exactly")
    resource_rows = resource_map.get("routes", [])
    if len(resource_rows) != 65 or {x.get("masterbot_id") for x in resource_rows} != set(ids):
        raise ValueError("resource readiness map must contain 65 unique MasterBot routes")
    resource_counts = resource_map.get("counts", {})
    if resource_counts.get("masterbots") != 65 or resource_counts.get("domain_divisions") != 55 or resource_counts.get("unresolved_masterbot_mappings") != 0:
        raise ValueError("resource readiness map must agree with the 65/55 zero-unresolved crosswalk")
    cross_domain_names = {x.get("domain_id"): x.get("domain_name") for x in x_domains}
    if any(x.get("domain_name") != cross_domain_names[x["domain_id"]] for x in domain_rows):
        raise ValueError("domain registry names must match the approved crosswalk")
    cs = catalog.get("summary", {})
    if (cs.get("divisions") != 45 or cs.get("supplemental_divisions") != 10
            or len(catalog.get("divisions", [])) != 45 or len(catalog.get("supplemental_divisions", [])) != 10):
        raise ValueError("App_bots catalog must remain 45 primary plus 10 supplemental domain portfolios")
    if (cs.get("profiles"), cs.get("supplemental_profiles"), cs.get("combined_routable_profiles")) != (1051, 69, 1120):
        raise ValueError("bot profile counts must reconcile to 1,051 + 69 = 1,120")
    master_models, domain_models = models.get("masterbot_models", []), models.get("domain_models", [])
    all_models = master_models + domain_models
    model_ids = [x.get("model_id") for x in all_models]
    if len(master_models) != 65 or len(domain_models) != 55 or len(set(model_ids)) != 120:
        raise ValueError("120 independent model identities must remain distinct")
    trained = sum(x.get("model_status") == "TRAINED" for x in all_models)
    provisioned_routes = sum(x.get("readiness_status") == "provisioned" for x in resource_rows)
    training_approved_routes = sum(x.get("dataset_training_approved") is True for x in resource_rows)
    unresolved_resource_routes = sum((x.get("domain_mapping") or {}).get("unresolved") is True for x in resource_rows)
    if unresolved_resource_routes:
        raise ValueError("resource readiness map contains unresolved domain routes")
    manifest_rows = []
    for row in sorted(shared, key=lambda x: x["masterbot_id"]):
        manifest = shared_manifests.get(row["masterbot_id"])
        path = "masterbots/" + slug(row["masterbot_name"]) + "/manifest.json"
        valid = bool(manifest) and manifest.get("masterbot_id") == row["masterbot_id"] and manifest.get("masterbot_name") == row["masterbot_name"] and manifest.get("role_type") == "shared_platform" and manifest.get("status") == "SPEC_ONLY" and manifest.get("runtime", {}).get("dispatch_enabled") is False
        manifest_rows.append({"masterbot_id": row["masterbot_id"], "masterbot_name": row["masterbot_name"], "path": path, "manifest_verified": valid, "status": manifest.get("status") if manifest else "MISSING", "dispatch_enabled": manifest.get("runtime", {}).get("dispatch_enabled") if manifest else None})
    lanes = assignments.get("lanes", {})
    if set(lanes) != {str(i) for i in range(1, 66)}:
        raise ValueError("AI-college task assignment file must contain exactly 65 lanes")
    populated = 0
    for lane_id, lane in lanes.items():
        for tier in TIERS:
            values = lane.get(tier)
            if not isinstance(values, list):
                raise ValueError("lane " + lane_id + " is missing list-valued " + tier)
            populated += bool(values)
    bucket_count = len(lanes) * len(TIERS)
    summary = {
        "masterbot_identities": 65, "primary_masterbots": 45, "shared_platform_masterbots": 20,
        "domain_divisions": 55, "primary_domain_mappings": 45, "collaborator_domain_mappings": 10,
        "unresolved_masterbot_mappings": counts["unresolved_masterbots"],
        "unresolved_domain_mappings": counts["unresolved_domain_divisions"],
        "primary_catalog_divisions": cs["divisions"], "supplemental_catalog_divisions": cs["supplemental_divisions"],
        "primary_profiles": cs["profiles"], "supplemental_profiles": cs["supplemental_profiles"],
        "combined_profiles": cs["combined_routable_profiles"],
        "shared_platform_manifests_present": sum(x["manifest_verified"] for x in manifest_rows),
        "independent_model_identities": len(all_models), "trained_model_identities": trained,
        "mission_contracts": len(mission_rows), "resource_routes": len(resource_rows),
        "provisioned_resource_routes": provisioned_routes, "dataset_training_approved_routes": training_approved_routes,
        "unresolved_resource_routes": unresolved_resource_routes,
        "task_assignment_lanes": len(lanes), "task_tier_buckets": bucket_count,
        "populated_task_tier_buckets": populated,
    }
    ok = summary["shared_platform_manifests_present"] == 20 and summary["independent_model_identities"] == 120 and summary["unresolved_masterbot_mappings"] == 0 and summary["unresolved_domain_mappings"] == 0
    return {
        "schema": "dreamco.masterbot_fleet_reconciliation.v2",
        "status": "IDENTITY_AND_CROSSWALK_RECONCILED" if ok else "RECONCILIATION_REQUIRED",
        "operational_status": "BLOCKED_TRAINING_AND_CURRICULUM_TASKS_PENDING" if trained == 0 or populated == 0 or provisioned_routes == 0 else "EVIDENCE_REVIEW_REQUIRED",
        "source_of_truth": {k: p.relative_to(ROOT).as_posix() for k, p in FILES.items()},
        "truth_policy": {"masterbot_and_domain_models_are_distinct": True,
            "shared_platform_masterbots_are_not_missing_domain_divisions": True,
            "app_bots_catalog_covers_primary_and_supplemental_domains_not_shared_platform_services": True,
            "task_tier_buckets_are_not_bot_role_assignments": True,
            "registry_or_manifest_presence_does_not_prove_training_or_production": True,
            "resource_route_requirements_do_not_prove_resources_are_provisioned_or_training_approved": True},
        "summary": summary, "shared_platform_manifests": manifest_rows,
        "mission_and_resource_readiness": {"mission_contract_status": mission_contracts.get("status"), "mission_contracts": len(mission_rows), "resource_map_status": resource_map.get("status"), "resource_routes": len(resource_rows), "provisioned_routes": provisioned_routes, "dataset_training_approved_routes": training_approved_routes},
        "model_lifecycle": {"masterbot_models": len(master_models), "domain_models": len(domain_models),
            "total": len(all_models), "trained": trained,
            "status": "SPECIFIED_NOT_TRAINED" if trained == 0 else "MIXED_EVIDENCE_REQUIRES_REVIEW"},
        "curriculum_task_assignment_status": {"status": assignments.get("status"), "lanes": len(lanes),
            "task_tier_buckets": bucket_count, "populated": populated, "empty": bucket_count - populated,
            "interpretation": "Four AI-college task tiers per lane; not the four bot-role assignments."},
    }


def render_report(payload: dict[str, Any]) -> str:
    s = payload["summary"]
    lines = ["# 65 MasterBots / 55 Domain Divisions / Shared-Platform Reconciliation", "",
        "- Structural status: " + payload["status"], "- Operational status: " + payload["operational_status"], "",
        "- 65 independent MasterBot identities: 45 primary domain owners + 20 shared-platform services.",
        "- 55 domain divisions: 45 primary mappings + 10 collaborator mappings.",
        "- Shared-platform manifests verified: " + str(s["shared_platform_manifests_present"]) + "/20; all are SPEC_ONLY with dispatch disabled.",
        "- Crosswalk unresolved MasterBot mappings: 0; unresolved domain divisions: 0.",
        "- App_bots catalog: 45 primary divisions + 10 supplemental domain portfolios.",
        "- Profile inventory: 1,051 primary + 69 supplemental = 1,120 total.", "",
        "## Shared-platform MasterBots", "", "| ID | MasterBot | Manifest | Status | Dispatch enabled |", "|---:|---|---|---|---|"]
    for row in payload["shared_platform_manifests"]:
        lines.append("| " + str(row["masterbot_id"]) + " | " + row["masterbot_name"] + " | " + row["path"] + " | " + str(row["status"]) + " | " + str(row["dispatch_enabled"]) + " |")
    readiness = payload["mission_and_resource_readiness"]
    lines.extend(["", "## Mission and resource readiness", "",
        "Mission contracts: " + str(readiness["mission_contracts"]) + " (" + str(readiness["mission_contract_status"]) + ").",
        "Resource routes: " + str(readiness["resource_routes"]) + " (" + str(readiness["resource_map_status"]) + "); provisioned: " + str(readiness["provisioned_routes"]) + "; dataset-training-approved: " + str(readiness["dataset_training_approved_routes"]) + ". Rights remain unverified until explicit source review.", ""])
    lines.extend(["## Model lifecycle", "",
        "The 65 MasterBot and 55 Domain Model identities remain 120 separate models. All remain SPECIFIED_NOT_TRAINED; registry presence, a manifest, or a recipe is not training evidence.", "",
        "## Curriculum task-mapping gap", "",
        "The AI-college assignment registry has " + str(s["task_assignment_lanes"]) + " lanes and " + str(s["task_tier_buckets"]) + " task-tier buckets. Current status: " + str(payload["curriculum_task_assignment_status"]["status"]) + "; populated: " + str(s["populated_task_tier_buckets"]) + "; empty: " + str(s["task_tier_buckets"] - s["populated_task_tier_buckets"]) + ". These four task tiers are not the separate four bot-role assignments and must not be counted as such.", "",
        "## Production boundary", "",
        "Identity and crosswalk structure are reconciled. Operational readiness remains blocked until rights-approved curriculum tasks, required bot-role assignment evidence, full-weight training, independent evaluation, runtime isolation, and release gates have actual evidence. No trained or production-ready claims are made.", ""])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    loaded = {k: json.loads(p.read_text(encoding="utf-8")) for k, p in FILES.items()}
    manifests = {}
    for row in loaded["crosswalk"]["masterbots"]:
        if row.get("shared_platform_service"):
            path = ROOT / "masterbots" / slug(row["masterbot_name"]) / "manifest.json"
            manifests[row["masterbot_id"]] = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    payload = build_reconciliation(loaded["masterbots"], loaded["crosswalk"], loaded["domains"], loaded["catalog"], loaded["models"], loaded["assignments"], loaded["mission_contracts"], loaded["resource_map"], manifests)
    outputs = {JSON_OUTPUT: json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False) + "\n", REPORT_OUTPUT: render_report(payload)}
    stale = []
    for path, content in outputs.items():
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                stale.append(path.relative_to(ROOT).as_posix())
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
    if stale:
        raise SystemExit("stale MasterBot fleet reconciliation outputs: " + ", ".join(stale))
    print(json.dumps({"status": payload["status"], "operational_status": payload["operational_status"], **payload["summary"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
