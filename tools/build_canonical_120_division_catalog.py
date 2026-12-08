#!/usr/bin/env python3
"""Build the canonical first-class catalog for all 120 DreamCo training divisions.

The two source registries remain authoritative and independent:
65 MasterBot model records + 55 domain-model records = 120 divisions.
The approved crosswalk supplies relationships; it never merges identities.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MASTERBOTS = ROOT / "config/model-fleet-120-registry.json"
DOMAINS = ROOT / "config/domain-55-training-registry.json"
CROSSWALK = ROOT / "config/generated/masterbot-55-domain-crosswalk.json"
OUTPUT = ROOT / "config/generated/canonical-120-division-catalog.json"


def load_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return value


def build_catalog(masterbot_doc: dict[str, Any], domain_doc: dict[str, Any],
                  crosswalk: dict[str, Any]) -> dict[str, Any]:
    masterbots = masterbot_doc.get("masterbot_models")
    domains = domain_doc.get("domains")
    fleet_domains = masterbot_doc.get("domain_models")
    domain_links = crosswalk.get("domains")
    masterbot_links = crosswalk.get("masterbots")
    counts = crosswalk.get("counts", {})
    if masterbot_doc.get("canonical_model_count") != 120:
        raise ValueError("model fleet must declare 120 independent model targets")
    if not isinstance(masterbots, list) or len(masterbots) != 65:
        raise ValueError("expected exactly 65 MasterBot model records")
    if domain_doc.get("canonical_count") != 55 or not isinstance(domains, list) or len(domains) != 55:
        raise ValueError("expected exactly 55 independent domain-model records")
    if not isinstance(fleet_domains, list) or len(fleet_domains) != 55:
        raise ValueError("120-model fleet registry must also contain exactly 55 domain-model records")
    if {row.get("model_id") for row in fleet_domains} != {row.get("model_id") for row in domains}:
        raise ValueError("domain registry and 120-model fleet registry model IDs do not match")
    if {row.get("model_id") for row in masterbots} != {row.get("model_id") for row in masterbot_doc.get("masterbot_models", [])}:
        raise ValueError("MasterBot model identities are inconsistent")
    if not isinstance(domain_links, list) or len(domain_links) != 55:
        raise ValueError("crosswalk must contain exactly 55 domain relationship rows")
    if not isinstance(masterbot_links, list) or len(masterbot_links) != 65:
        raise ValueError("crosswalk must contain exactly 65 MasterBot relationship rows")
    expected_counts = {
        "masterbots": 65,
        "domain_divisions": 55,
        "approved_primary_domain_mappings": 45,
        "approved_collaborator_mappings": 10,
        "approved_shared_platform_services": 20,
        "unresolved_domain_divisions": 0,
        "unresolved_masterbots": 0,
    }
    for key, expected in expected_counts.items():
        if counts.get(key) != expected:
            raise ValueError(f"crosswalk {key} must equal {expected}; found {counts.get(key)!r}")

    domain_link_by_id = {row.get("domain_id"): row for row in domain_links}
    masterbot_link_by_id = {str(row.get("masterbot_id")): row for row in masterbot_links}
    if sum(row.get("mapping_status") == "approved_exact_name_match" for row in domain_links) != 45:
        raise ValueError("crosswalk must contain exactly 45 approved primary domain links")
    if sum(row.get("mapping_status") == "approved_collaborator_mapping" for row in domain_links) != 10:
        raise ValueError("crosswalk must contain exactly 10 approved collaborator domain links")
    if sum(row.get("shared_platform_service") is True for row in masterbot_links) != 20:
        raise ValueError("crosswalk must retain exactly 20 shared-platform MasterBots")
    if any(row.get("review_required") is True for row in domain_links + masterbot_links):
        raise ValueError("crosswalk contains a division mapping that still requires review")
    if len(domain_link_by_id) != 55 or len(masterbot_link_by_id) != 65:
        raise ValueError("crosswalk identities must be unique")

    divisions: list[dict[str, Any]] = []
    for row in masterbots:
        ident = row.get("masterbot_id")
        link = masterbot_link_by_id.get(str(ident))
        if not link or link.get("masterbot_name") != row.get("masterbot_name"):
            raise ValueError(f"MasterBot {ident}: missing or mismatched crosswalk identity")
        divisions.append({
            "division_id": f"masterbot-{int(ident):03d}",
            "division_type": "masterbot",
            "division_name": row["masterbot_name"],
            "model_id": row["model_id"],
            "model_version": row["model_version"],
            "model_status": row["model_status"],
            "parameter_count_target": row["parameter_count_target"],
            "training_scope": row["training_scope"],
            "independent_initialization": row["independent_initialization"],
            "shared_trainable_weights": row["shared_trainable_weights"],
            "adapter_only_qualifies": row["adapter_only_qualifies"],
            "artifacts": row["artifacts"],
            "crosswalk": {
                "mapping_status": link["mapping_status"],
                "primary_domain_id": link.get("primary_domain_id"),
                "primary_domain_name": link.get("primary_domain_name"),
                "collaborator_domain_ids": link.get("collaborator_domain_ids", []),
                "shared_platform_service": link.get("shared_platform_service", False),
                "available_to_all_domain_divisions": link.get("available_to_all_domain_divisions", False),
            },
        })

    for row in domains:
        ident = row.get("domain_id")
        link = domain_link_by_id.get(ident)
        if not link or link.get("domain_name") != row.get("domain_name"):
            raise ValueError(f"Domain {ident}: missing or mismatched crosswalk identity")
        if link.get("review_required") is True or link.get("mapping_status") == "unresolved":
            raise ValueError(f"Domain {ident}: unresolved crosswalk relationship")
        divisions.append({
            "division_id": f"domain-{ident}",
            "division_type": "domain",
            "division_name": row["domain_name"],
            "model_id": row["model_id"],
            "model_version": row["model_version"],
            "model_status": row["model_status"],
            "parameter_count_target": row["parameter_count_target"],
            "training_scope": row["training_scope"],
            "independent_initialization": row["independent_initialization"],
            "shared_trainable_weights": row["shared_trainable_weights"],
            "adapter_only_qualifies": row["adapter_only_qualifies"],
            "artifacts": row["artifacts"],
            "crosswalk": {
                "mapping_status": link["mapping_status"],
                "primary_masterbot_id": link.get("masterbot_id"),
                "primary_masterbot_name": link.get("masterbot_name"),
                "collaborator_masterbot_ids": link.get("collaborator_masterbot_ids", []),
                "collaborator_masterbot_names": link.get("collaborator_masterbot_names", []),
                "related_primary_domain": link.get("related_primary_domain"),
            },
        })

    division_ids = [row["division_id"] for row in divisions]
    model_ids = [row["model_id"] for row in divisions]
    if len(divisions) != 120 or len(set(division_ids)) != 120 or len(set(model_ids)) != 120:
        raise ValueError("all 120 divisions and model IDs must be unique")
    if sum(row["division_type"] == "masterbot" for row in divisions) != 65:
        raise ValueError("catalog must contain exactly 65 MasterBot divisions")
    if sum(row["division_type"] == "domain" for row in divisions) != 55:
        raise ValueError("catalog must contain exactly 55 domain divisions")

    return {
        "schema": "dreamco.canonical_120_division_catalog.v1",
        "status": "IDENTITY_CATALOG_ONLY_TRAINING_NOT_ATTESTED",
        "canonical_division_count": 120,
        "counts": {
            "masterbot_divisions": 65,
            "domain_divisions": 55,
            "total_independent_training_targets": 120,
            "approved_primary_links": 45,
            "approved_collaborator_links": 10,
            "shared_platform_masterbots": 20,
            "unresolved_domain_mappings": 0,
            "unresolved_masterbot_mappings": 0,
        },
        "identity_policy": {
            "masterbots_and_domains_are_separate_divisions": True,
            "model_records_are_not_collapsed_by_crosswalk": True,
            "shared_platform_services_remain_independent_masterbot_divisions": True,
            "shared_platform_services_are_not_domain_divisions": True,
            "mapping_does_not_imply_training_or_production_readiness": True,
        },
        "source_of_truth": {
            "model_fleet": "config/model-fleet-120-registry.json",
            "domain_registry": "config/domain-55-training-registry.json",
            "crosswalk": "config/generated/masterbot-55-domain-crosswalk.json",
        },
        "divisions": divisions,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if the generated catalog is stale")
    args = parser.parse_args()
    catalog = build_catalog(load_json(MASTERBOTS), load_json(DOMAINS), load_json(CROSSWALK))
    rendered = json.dumps(catalog, indent=2, sort_keys=True) + "\n"
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_text(encoding="utf-8") != rendered:
            print("canonical 120-division catalog is missing or stale")
            return 1
    else:
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(rendered, encoding="utf-8")
    print(json.dumps({"status": "valid", "canonical_divisions": 120,
                      "masterbot_divisions": 65, "domain_divisions": 55,
                      "output": str(OUTPUT.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
