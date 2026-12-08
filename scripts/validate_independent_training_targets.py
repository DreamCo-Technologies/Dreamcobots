#!/usr/bin/env python3
"""Fail-closed contract audit for DreamCo's 65 + 55 independent training targets.

This validates inventory and mapping contracts only. It never marks a model trained,
creates weights, or promotes a target to a serving/production state.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MASTERBOTS_PATH = ROOT / "config/masterbot-65-registry.json"
MASTERBOT_MODELS_PATH = ROOT / "config/generated/division-model-manifest.json"
DOMAIN_MODELS_PATH = ROOT / "config/domain-55-training-registry.json"
CROSSWALK_PATH = ROOT / "config/generated/masterbot-55-domain-crosswalk.json"

PRIMARY = "approved_exact_name_match"
COLLABORATOR = "approved_collaborator_mapping"
SHARED = "approved_shared_platform_service"


class ContractError(ValueError):
    """Raised when the independent-target contract is incomplete or inconsistent."""


def _load(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ContractError(f"cannot load {path.relative_to(ROOT)}: {exc}") from exc
    if not isinstance(payload, dict):
        raise ContractError(f"{path.relative_to(ROOT)} must contain a JSON object")
    return payload


def validate_documents(
    masterbots: dict[str, Any],
    masterbot_models: dict[str, Any],
    domain_models: dict[str, Any],
    crosswalk: dict[str, Any],
) -> dict[str, Any]:
    bot_rows = masterbots.get("divisions")
    if masterbots.get("canonical_count") != 65 or not isinstance(bot_rows, list) or len(bot_rows) != 65:
        raise ContractError("MasterBot registry must contain exactly 65 records")
    bot_by_id = {row.get("id"): row for row in bot_rows}
    if set(bot_by_id) != set(range(1, 66)):
        raise ContractError("MasterBot IDs must be the unique contiguous range 1..65")
    bot_names = [row.get("name") for row in bot_rows]
    if any(not isinstance(name, str) or not name.strip() for name in bot_names) or len(set(bot_names)) != 65:
        raise ContractError("MasterBot names must be non-empty and unique")

    master_records = masterbot_models.get("records")
    if masterbot_models.get("division_count") != 65 or not isinstance(master_records, list) or len(master_records) != 65:
        raise ContractError("MasterBot model manifest must contain exactly 65 records")
    master_model_ids: list[str] = []
    master_checkpoint_keys: list[str] = []
    for row in master_records:
        masterbot_id = row.get("division_id")
        bot = bot_by_id.get(masterbot_id)
        if bot is None or row.get("division_name") != bot.get("name"):
            raise ContractError(f"MasterBot model record {masterbot_id!r} does not match the canonical MasterBot registry")
        model_id = row.get("model_id")
        if not isinstance(model_id, str) or not model_id.strip():
            raise ContractError(f"MasterBot {masterbot_id} is missing its independent model_id")
        master_model_ids.append(model_id)
        training = row.get("training") or {}
        independence = row.get("independence_contract") or {}
        tokenizer = row.get("tokenizer") or {}
        if training.get("training_scope") != "all_model_parameters_full_weight" or training.get("adapter_only_qualifies") is not False:
            raise ContractError(f"MasterBot {masterbot_id} does not require independent full-weight training")
        if independence.get("division_owned_full_weight_model_parameters") is not True:
            raise ContractError(f"MasterBot {masterbot_id} lacks an independent full-weight model contract")
        if tokenizer.get("division_owned") is not True or tokenizer.get("shared_across_divisions") is not False:
            raise ContractError(f"MasterBot {masterbot_id} must own its tokenizer")
        if training.get("weights_trained") is not False or training.get("checkpoint") is not None:
            raise ContractError(f"MasterBot {masterbot_id} claims training artifacts without this inventory validator")
        checkpoint_key = training.get("checkpoint_key_template")
        if not isinstance(checkpoint_key, str) or not checkpoint_key.strip():
            raise ContractError(f"MasterBot {masterbot_id} needs a unique checkpoint key template")
        master_checkpoint_keys.append(checkpoint_key)
    if len(set(master_model_ids)) != 65:
        raise ContractError("MasterBot model IDs must be unique across all 65 targets")
    if len(set(master_checkpoint_keys)) != 65:
        raise ContractError("MasterBot checkpoint namespaces must be unique across all 65 targets")

    domain_rows = domain_models.get("domains")
    if domain_models.get("canonical_count") != 55 or not isinstance(domain_rows, list) or len(domain_rows) != 55:
        raise ContractError("Domain model registry must contain exactly 55 records")
    domain_ids = [row.get("domain_id") for row in domain_rows]
    domain_model_ids = [row.get("model_id") for row in domain_rows]
    artifact_roots = [(row.get("artifacts") or {}).get("root") for row in domain_rows]
    if any(not isinstance(value, str) or not value.strip() for value in domain_ids + domain_model_ids + artifact_roots):
        raise ContractError("Every domain target needs a domain ID, model ID, and isolated artifact root")
    if len(set(domain_ids)) != 55 or len(set(domain_model_ids)) != 55 or len(set(artifact_roots)) != 55:
        raise ContractError("Domain IDs, model IDs, and artifact roots must each be unique")
    if set(master_model_ids) & set(domain_model_ids):
        raise ContractError("MasterBot and domain model IDs must be distinct independent identities")
    for row in domain_rows:
        if row.get("independent_initialization") is not True or row.get("shared_trainable_weights") is not False:
            raise ContractError(f"Domain {row['domain_id']} must initialize and train independently")
        if row.get("training_scope") != "all_model_parameters_full_weight" or row.get("adapter_only_qualifies") is not False:
            raise ContractError(f"Domain {row['domain_id']} must require full-weight training; adapter-only does not qualify")
        if row.get("model_status") != "SPECIFIED_NOT_TRAINED":
            raise ContractError(f"Domain {row['domain_id']} has an unsupported/fabricated training state")
        artifacts = row.get("artifacts") or {}
        for key in ("weights", "tokenizer", "training_receipt", "private_holdout"):
            value = artifacts.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ContractError(f"Domain {row['domain_id']} is missing its own {key} artifact path")
        if row.get("masterbot_mapping", {}).get("mapping_status") not in {PRIMARY, COLLABORATOR}:
            raise ContractError(f"Domain {row['domain_id']} must have an approved primary or collaborator mapping")

    counts = crosswalk.get("counts") or {}
    domains = crosswalk.get("domains")
    masterbot_links = crosswalk.get("masterbots")
    if not isinstance(domains, list) or len(domains) != 55:
        raise ContractError("Approved crosswalk must contain all 55 domain divisions")
    if not isinstance(masterbot_links, list) or len(masterbot_links) != 65:
        raise ContractError("Approved crosswalk must classify all 65 MasterBots")
    expected_counts = {
        "masterbots": 65,
        "domain_divisions": 55,
        "approved_primary_domain_mappings": 45,
        "approved_collaborator_mappings": 10,
        "approved_shared_platform_services": 20,
        "unresolved_domain_divisions": 0,
        "unresolved_masterbots": 0,
        "domains_without_primary_owner": 10,
    }
    for key, expected in expected_counts.items():
        if counts.get(key) != expected:
            raise ContractError(f"Crosswalk count {key} must be {expected}; found {counts.get(key)!r}")
    if crosswalk.get("status") != "owner_approved_github_identity_attested":
        raise ContractError("Crosswalk must carry the approved owner-attested status")

    domain_by_id = {row["domain_id"]: row for row in domain_rows}
    if len(domain_by_id) != 55 or set(domain_by_id) != {row["domain_id"] for row in domains}:
        raise ContractError("Crosswalk domain IDs must match the 55 independent domain-model records exactly")
    primary_rows = [row for row in domains if row.get("mapping_status") == PRIMARY]
    collaborator_rows = [row for row in domains if row.get("mapping_status") == COLLABORATOR]
    if len(primary_rows) != 45 or len(collaborator_rows) != 10:
        raise ContractError("Crosswalk must contain exactly 45 primary and 10 collaborator domain links")
    if any(row.get("review_required") is not False for row in domains):
        raise ContractError("Approved crosswalk cannot contain unresolved or review-required domain links")
    primary_ids = [row.get("masterbot_id") for row in primary_rows]
    if len(set(primary_ids)) != 45 or any(not isinstance(value, int) or value not in range(1, 46) for value in primary_ids):
        raise ContractError("The 45 primary links must map uniquely to MasterBots 1..45")
    for row in collaborator_rows:
        ids = row.get("collaborator_masterbot_ids")
        if not isinstance(ids, list) or not ids or any(value not in bot_by_id for value in ids):
            raise ContractError(f"Collaborator mapping for {row['domain_id']} must reference existing MasterBots")
        if row.get("masterbot_id") is not None:
            raise ContractError(f"Collaborator domain {row['domain_id']} cannot be counted as a second primary link")
    for domain_id, row in domain_by_id.items():
        link = next(item for item in domains if item["domain_id"] == domain_id)
        mapping = row["masterbot_mapping"]
        if mapping.get("mapping_status") != link.get("mapping_status"):
            raise ContractError(f"Domain registry/crosswalk mapping status differs for {domain_id}")
        if mapping.get("masterbot_id") != link.get("masterbot_id"):
            raise ContractError(f"Domain registry/crosswalk primary MasterBot differs for {domain_id}")
        if mapping.get("collaborator_masterbot_ids", []) != link.get("collaborator_masterbot_ids", []):
            raise ContractError(f"Domain registry/crosswalk collaborator links differ for {domain_id}")

    if {row.get("masterbot_id") for row in masterbot_links} != set(range(1, 66)):
        raise ContractError("Crosswalk MasterBot IDs must cover exactly 1..65")
    platform_rows = [row for row in masterbot_links if row.get("mapping_status") == SHARED]
    if len(platform_rows) != 20 or {row["masterbot_id"] for row in platform_rows} != set(range(46, 66)):
        raise ContractError("MasterBots 46-65 must be classified as the 20 shared-platform services")
    if any(row.get("review_required") is not False for row in masterbot_links):
        raise ContractError("No MasterBot may remain unresolved in the approved crosswalk")

    return {
        "status": "INVENTORY_CONTRACT_VALIDATED_NOT_TRAINED",
        "independent_training_targets": 120,
        "masterbot_model_records": 65,
        "domain_model_records": 55,
        "crosswalk": expected_counts,
        "training_executed": 0,
        "production_ready": False,
        "note": "Inventory, independence, and approved mapping validated. Training, evaluation, runtime, and release readiness require separate evidence.",
    }


def validate_repository() -> dict[str, Any]:
    report = validate_documents(
        _load(MASTERBOTS_PATH),
        _load(MASTERBOT_MODELS_PATH),
        _load(DOMAIN_MODELS_PATH),
        _load(CROSSWALK_PATH),
    )
    crosswalk = _load(CROSSWALK_PATH)
    reconciliation = _load(ROOT / "config/generated/division-reconciliation.json")
    policy = _load(ROOT / "config/division-model-training-policy.json")
    legacy_crosswalk = _load(ROOT / "config/generated/masterbot-45-domain-crosswalk.json")
    legacy_queue = _load(ROOT / "config/generated/division-owner-review-queue.json")
    reconciliation_counts = reconciliation.get("counts") or {}
    dataset_policy = policy.get("dataset_policy") or {}
    expected = {
        "approved_primary_domain_mappings": 45,
        "approved_collaborator_mappings": 10,
        "approved_shared_platform_masterbots": 20,
        "unresolved_domain_mappings": 0,
        "unresolved_masterbot_mappings": 0,
    }
    for key, value in expected.items():
        if reconciliation_counts.get(key) != value:
            raise ContractError(f"division reconciliation is stale for {key}")
    if reconciliation.get("status") != "owner_approved_crosswalk_aligned_zero_unresolved":
        raise ContractError("division reconciliation must point to the owner-approved crosswalk")
    if len(reconciliation.get("domain_divisions", [])) != 55:
        raise ContractError("division reconciliation must preserve all 55 independent domain divisions")
    for row in reconciliation["domain_divisions"]:
        approved = next(item for item in crosswalk["domains"] if item["domain_id"] == row["id"])
        for field in ("masterbot_id", "masterbot_name", "mapping_status", "collaborator_masterbot_ids", "related_primary_domain", "review_required"):
            if row.get(field) != approved.get(field):
                raise ContractError(f"division reconciliation diverges from approved crosswalk for {row['id']} ({field})")
    policy_expected = {
        "approved_primary_domain_mappings": 45,
        "approved_collaborator_domain_mappings": 10,
        "approved_shared_platform_masterbots": 20,
        "unresolved_domain_mappings": 0,
        "unresolved_masterbot_mappings": 0,
        "owner_review_required_for_unresolved_mappings": False,
    }
    for key, value in policy_expected.items():
        if dataset_policy.get(key) != value:
            raise ContractError(f"training policy is stale for approved crosswalk field {key}")
    if legacy_crosswalk.get("status") != "superseded_by_owner_approved_masterbot_55_domain_crosswalk" or legacy_crosswalk.get("superseded_by") != "config/generated/masterbot-55-domain-crosswalk.json":
        raise ContractError("legacy 45-domain proposal must be explicitly superseded")
    if legacy_queue.get("status") != "superseded_by_owner_approved_masterbot_55_domain_crosswalk" or legacy_queue.get("superseded_by") != "config/generated/masterbot-55-domain-crosswalk.json":
        raise ContractError("historical owner-review queue must be explicitly superseded")
    report["mapping_artifact_alignment"] = {
        "approved_crosswalk_status": crosswalk["status"],
        "reconciliation_status": reconciliation["status"],
        "training_policy_aligned": True,
        "legacy_45_domain_crosswalk_superseded": True,
        "historical_owner_review_queue_superseded": True,
        "unresolved_domain_mappings": 0,
        "unresolved_masterbot_mappings": 0,
    }
    return report


def main() -> int:
    report = validate_repository()
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
