#!/usr/bin/env python3
"""Validate and publish Buddy's governed open-model coding lab catalog."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "config" / "buddy-open-model-coding-lab.json"
GENERATED = ROOT / "config" / "generated" / "buddy_open_model_coding_lab.json"
PUBLIC = ROOT / "website" / "data" / "buddy-open-model-coding-lab.js"


def validate(payload: dict[str, Any]) -> dict[str, Any]:
    if payload.get("schema") != "dreamco.buddy_open_model_coding_lab.v1":
        raise ValueError("Unsupported open-model coding lab schema.")
    models = payload.get("model_families", [])
    frontier = payload.get("frontier_references", [])
    tasks = payload.get("coding_tasks", [])
    runtimes = payload.get("local_runtimes", [])
    artifact_sources = payload.get("model_artifact_sources", [])
    provider_matrix = payload.get("inference_provider_matrix", [])
    capabilities = payload.get("capability_taxonomy", [])
    access_classes = payload.get("weight_access_classes", [])
    if len(artifact_sources) < 15 or len(provider_matrix) < 15 or len(capabilities) < 20 or len(access_classes) < 6:
        raise ValueError("Model discovery needs broad artifact-source, inference-provider, capability, and access-class coverage.")
    if len(models) < 6 or len(frontier) < 3 or len(tasks) < 8 or len(runtimes) < 3:
        raise ValueError("The catalog needs global model, coding-task, and runtime coverage.")

    def unique_ids(rows: list[dict[str, Any]], label: str) -> None:
        ids = [str(row.get("id", "")).strip() for row in rows]
        if any(not value for value in ids) or len(ids) != len(set(ids)):
            raise ValueError(f"{label} ids must be present and unique.")

    unique_ids(models, "Model family")
    unique_ids(frontier, "Frontier reference")
    unique_ids(tasks, "Coding task")
    unique_ids(runtimes, "Runtime")
    unique_ids(artifact_sources, "Model artifact source")
    unique_ids(provider_matrix, "Inference provider")
    if len(capabilities) != len(set(capabilities)) or any(not str(item).strip() for item in capabilities):
        raise ValueError("AI capability taxonomy entries must be non-empty and unique.")
    if len(access_classes) != len({item.get("id") for item in access_classes}) or any(not item.get("id") for item in access_classes):
        raise ValueError("Weight access classes must have unique ids.")
    for source in artifact_sources:
        parsed = urlsplit(str(source.get("url", "")))
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError(f"Artifact source requires an official HTTPS URL: {source.get('id')}")
        if source.get("automatic_download") is not False or source.get("automatic_execution") is not False:
            raise ValueError(f"Model source must remain metadata-first and non-executing: {source.get('id')}")
        if source.get("exact_checkpoint_license_review_required") is not True:
            raise ValueError(f"Exact checkpoint license review is required: {source.get('id')}")
        if source.get("integration_status") not in {"connected_public_metadata_scan", "needs_secret_for_authenticated_sync", "connected_for_repository_metadata_only", "local_runtime_not_verified", "not_connected", "contract_only", "adapter_implemented_needs_secret"}:
            raise ValueError(f"Unknown model source integration status: {source.get('id')}")
    provider_ids = {item.get("connector_id") for item in provider_matrix}
    router_path = ROOT / "config" / "buddy-model-router.json"
    router_payload = json.loads(router_path.read_text(encoding="utf-8"))
    router_connectors = {item.get("id"): item for item in router_payload.get("connectors", [])}
    if provider_ids != set(router_connectors):
        missing = sorted(set(router_connectors) - provider_ids)
        extra = sorted(provider_ids - set(router_connectors))
        raise ValueError(f"Inference provider matrix must exactly match the model router; missing={missing}, extra={extra}")
    for provider in provider_matrix:
        connector = router_connectors[provider["connector_id"]]
        if provider.get("implementation_status") != connector.get("implementation_status") or provider.get("mode") != connector.get("mode"):
            raise ValueError(f"Inference provider matrix is stale against router: {provider['connector_id']}")
    hub_targets_path = ROOT / "config" / "model-hub-scan-targets.json"
    hub_targets = json.loads(hub_targets_path.read_text(encoding="utf-8"))
    artifact_source_ids = {item.get("id") for item in artifact_sources}
    scan_target_ids = {item.get("id") for item in hub_targets.get("hubs", [])}
    if artifact_source_ids != scan_target_ids:
        missing = sorted(artifact_source_ids - scan_target_ids)
        extra = sorted(scan_target_ids - artifact_source_ids)
        raise ValueError(f"Model artifact sources and scan targets must match; missing={missing}, extra={extra}")
    if hub_targets.get("automatic_download") is not False or hub_targets.get("automatic_execution") is not False:
        raise ValueError("Model hub discovery must remain metadata-only and non-executing.")
    for source in artifact_sources:
        connector_id = source.get("router_connector_id")
        if connector_id and connector_id not in router_connectors:
            raise ValueError(f"Artifact source references an unknown router connector: {source.get('id')}")
    if len(provider_ids) != len(provider_matrix) or any(not value for value in provider_ids):
        raise ValueError("Inference provider connector ids must be unique and present.")
    for provider in provider_matrix:
        if provider.get("mode") not in {"free", "premium"} or provider.get("paid_calls_automatic") is not False:
            raise ValueError(f"Provider cost and mode policy is invalid: {provider.get('connector_id')}")
        if provider.get("mode") == "premium" and provider.get("connection_truth") != "adapter_implemented_credentials_unverified":
            if provider.get("implementation_status") == "adapter_implemented" and provider.get("connection_truth") != "adapter_implemented_credentials_unverified":
                raise ValueError(f"Implemented premium adapter must not be presented as live-connected: {provider.get('connector_id')}")
    inventory_policy = payload.get("model_inventory_policy", {})
    if inventory_policy.get("automatic_download") is not False or inventory_policy.get("automatic_paid_inference") is not False or inventory_policy.get("unknown_license_action") != "blocked":
        raise ValueError("Model inventory must block unknown licenses and automatic downloads or paid inference.")
    regions = {str(model.get("developer_region", "")).strip() for model in models}
    if len(regions) < 3:
        raise ValueError("The catalog must represent at least three developer regions.")
    for model in models:
        source = urlsplit(str(model.get("official_source", "")))
        if source.scheme != "https" or not source.netloc:
            raise ValueError(f"Model source must be an official HTTPS URL: {model.get('id')}")
        if not str(model.get("license", "")).strip() or not model.get("exact_checkpoint_review_required"):
            raise ValueError(f"Model license and exact-checkpoint review are required: {model.get('id')}")
    for target in frontier:
        source = urlsplit(str(target.get("official_source", "")))
        if source.scheme != "https" or not source.netloc or not target.get("exact_model_id_required_at_run"):
            raise ValueError(f"Frontier references require an official source and exact model id: {target.get('id')}")
    academy = payload.get("sandbox_academy", {})
    tracking = payload.get("repository_tracking", {})
    if len(academy.get("levels", [])) < 3 or len(academy.get("lesson_stages", [])) < 6:
        raise ValueError("Sandbox Academy needs guided, builder, and contributor curricula.")
    if tracking.get("automatic_pull_or_execution") is not False:
        raise ValueError("Repository tracking must not pull or execute source automatically.")
    policy = payload.get("comparison_policy", {})
    required_policy = {
        "developer_region_is_informational_only",
        "region_is_never_a_quality_score",
        "license_verified_per_exact_revision",
        "no_proprietary_output_harvesting",
        "live_execution_requires_a_sandbox_adapter",
    }
    if any(policy.get(key) is not True for key in required_policy):
        raise ValueError("Required comparison and licensing controls must remain enabled.")
    core = payload.get("buddy_open_core", {})
    if len(core.get("architecture_profiles", [])) < 5 or len(core.get("release_gates", [])) < 12:
        raise ValueError("Buddy Open Core needs complete architecture profiles and release gates.")
    modes = core.get("distribution_modes", [])
    if [mode.get("id") for mode in modes] != ["code_version", "open_source", "open_weights", "private"]:
        raise ValueError("Buddy Open Core must preserve the four distinct distribution modes.")
    learning = core.get("learning_system", {})
    if len(learning.get("methods", [])) < 8 or len(learning.get("required_cycle", [])) < 9:
        raise ValueError("Buddy Open Core needs a complete proof-carrying learning lifecycle.")
    references = learning.get("research_references", [])
    if len(references) < 2 or any(urlsplit(str(item.get("official_source", ""))).scheme != "https" for item in references):
        raise ValueError("Buddy learning research references need official HTTPS sources.")
    if any(item.get("comparison_status") != "design_comparison_only_no_same_task_result" for item in references):
        raise ValueError("Buddy learning references cannot imply unproven benchmark superiority.")
    if learning.get("private_data_policy", {}).get("raw_user_data_global_training_default") is not False:
        raise ValueError("Raw private user data cannot enter global training by default.")
    truth = core.get("truth", {})
    if truth.get("trained_weights_exist") is not False or truth.get("frontier_parity_proven") is not False:
        raise ValueError("Buddy Open Core cannot claim unproven weights or frontier parity.")
    return {
        **payload,
        "summary": {
            "model_families": len(models),
            "frontier_references": len(frontier),
            "developer_regions": len(regions),
            "coding_tasks": len(tasks),
            "local_runtimes": len(runtimes),
            "model_artifact_sources": len(artifact_sources),
            "inference_providers": len(provider_matrix),
            "ai_capabilities": len(capabilities),
            "weight_access_classes": len(access_classes),
            "live_models_called": 0,
            "source_projects_executed": 0,
        },
    }


def serialize(payload: dict[str, Any]) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=True) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    catalog = validate(json.loads(SOURCE.read_text(encoding="utf-8")))
    generated = serialize(catalog)
    public = f"window.BUDDY_OPEN_MODEL_CODING_LAB = {json.dumps(catalog, separators=(',', ':'))};\n"
    if args.check:
        for path, expected in ((GENERATED, generated), (PUBLIC, public)):
            if not path.exists() or path.read_text(encoding="utf-8") != expected:
                raise SystemExit(f"Generated file is stale: {path.relative_to(ROOT)}")
    else:
        GENERATED.parent.mkdir(parents=True, exist_ok=True)
        PUBLIC.parent.mkdir(parents=True, exist_ok=True)
        GENERATED.write_text(generated, encoding="utf-8")
        PUBLIC.write_text(public, encoding="utf-8")
    print(json.dumps(catalog["summary"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
