#!/usr/bin/env python3
"""Build a schema-checked taxonomy index for all builder bots and 120 model targets.

Bot profiles and specialist agents are catalogued individually. The canonical
65 MasterBots and 55 domain models remain a separate 120-target collection.
Missing permissions, tests, contracts, training, and readiness evidence remain
explicitly unverified; this tool never fabricates health or production status.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "DreamCo-Technologies/Dreamcobots"


def _record(
    record_id: str,
    capability_domain: str,
    role: str,
) -> dict[str, Any]:
    return {
        "id": record_id,
        "capability_domain": capability_domain or "UNCLASSIFIED",
        "role": role or "UNCLASSIFIED",
        "lifecycle_stage": "CATALOGUED",
        "readiness_state": "UNCLASSIFIED",
        "repository": REPOSITORY,
        "modes": [],
        "controls": [],
        "permission_profile": "UNVERIFIED",
        "input_contract_ref": None,
        "output_contract_refs": [],
        "test_suites": [],
        "evidence_refs": [],
        "failure_families": ["UNCLASSIFIED"],
    }


def validate_record(record: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    required = schema.get("required", [])
    missing = sorted(set(required) - set(record))
    if missing:
        errors.append(f"{record.get('id', '<unknown>')}: missing required fields {missing}")
    if schema.get("additionalProperties") is False:
        extra = sorted(set(record) - set(schema.get("properties", {})))
        if extra:
            errors.append(f"{record.get('id', '<unknown>')}: unexpected fields {extra}")
    for field in ("lifecycle_stage", "readiness_state"):
        allowed = schema.get("properties", {}).get(field, {}).get("enum", [])
        if record.get(field) not in allowed:
            errors.append(f"{record.get('id', '<unknown>')}: invalid {field}")
    repository_pattern = schema.get("properties", {}).get("repository", {}).get("pattern")
    if repository_pattern and not re.fullmatch(repository_pattern, str(record.get("repository", ""))):
        errors.append(f"{record.get('id', '<unknown>')}: invalid repository")
    controls = schema.get("properties", {}).get("controls", {}).get("items", {}).get("enum", [])
    if any(value not in controls for value in record.get("controls", [])):
        errors.append(f"{record.get('id', '<unknown>')}: invalid controls")
    families = schema.get("properties", {}).get("failure_families", {}).get("items", {}).get("enum", [])
    if any(value not in families for value in record.get("failure_families", [])):
        errors.append(f"{record.get('id', '<unknown>')}: invalid failure families")
    return errors


def summary_profile_count(bot_audit: dict[str, Any]) -> int:
    return len(bot_audit.get("canonical_profiles", [])) + len(bot_audit.get("supplemental_profiles", []))


def build_index(
    bot_audit: dict[str, Any],
    model_fleet: dict[str, Any],
    domain_registry: dict[str, Any],
    crosswalk: dict[str, Any],
    schema: dict[str, Any],
    source_commit: str = "unknown",
) -> dict[str, Any]:
    records: list[dict[str, Any]] = []
    source_map: dict[str, dict[str, Any]] = {}
    ids: set[str] = set()
    category_counts: Counter[str] = Counter()

    for cohort_field in ("canonical_profiles", "supplemental_profiles"):
        for index, profile in enumerate(bot_audit.get(cohort_field, [])):
            division = str(profile.get("division") or "UNCLASSIFIED")
            slug = str(profile.get("slug") or "").strip()
            source = str(profile.get("source") or "UNAVAILABLE")
            seed = f"{division}|{slug}|{source}|{index}"
            stable = slug if slug else hashlib.sha256(seed.encode()).hexdigest()[:16]
            record_id = f"bot:{division}:{stable}"
            if record_id in ids:
                record_id = f"{record_id}:{hashlib.sha256(seed.encode()).hexdigest()[:8]}"
            ids.add(record_id)
            category = str(profile.get("category") or "UNCLASSIFIED")
            records.append(_record(record_id, category, "UNCLASSIFIED"))
            category_counts[category] += 1
            source_map[record_id] = {
                "source": source,
                "cohort": profile.get("cohort", cohort_field.removesuffix("_profiles")),
                "division": division,
                "source_classification": profile.get("source_classification", "UNCLASSIFIED"),
                "category": category,
            }

    for agent in bot_audit.get("specialist_agents", []):
        filename = str(agent.get("file") or "").strip()
        if not filename:
            continue
        record_id = f"agent:{filename}"
        if record_id in ids:
            continue
        ids.add(record_id)
        owner = str(agent.get("owner_division") or "UNCLASSIFIED")
        records.append(_record(record_id, owner, "specialist_agent"))
        source_map[record_id] = {
            "source": str(agent.get("source") or f".github/agents/{filename}"),
            "agent_name": str(agent.get("name") or filename),
            "owner_division": owner,
            "source_classification": "specialist_agent",
        }

    masterbots = model_fleet.get("masterbot_models", [])
    domains = domain_registry.get("domains", [])
    model_targets: list[dict[str, Any]] = []
    for model in masterbots:
        model_targets.append({
            "target_type": "masterbot",
            "target_name": model.get("masterbot_name"),
            "target_id": model.get("masterbot_id"),
            "model_id": model.get("model_id"),
            "model_status": model.get("model_status", "UNCLASSIFIED"),
            "training_status": "NOT_TRAINED" if "NOT_TRAINED" in str(model.get("model_status", "")) else "UNVERIFIED",
            "parameter_count_target": model.get("parameter_count_target"),
            "training_scope": model.get("training_scope"),
            "independent_initialization": model.get("independent_initialization"),
            "shared_trainable_weights": model.get("shared_trainable_weights"),
        })
    for model in domains:
        model_targets.append({
            "target_type": "domain_model",
            "target_name": model.get("domain_name"),
            "target_id": model.get("domain_id"),
            "model_id": model.get("model_id"),
            "model_status": model.get("model_status", "UNCLASSIFIED"),
            "training_status": "NOT_TRAINED" if "NOT_TRAINED" in str(model.get("model_status", "")) else "UNVERIFIED",
            "parameter_count_target": model.get("parameter_count_target"),
            "training_scope": model.get("training_scope"),
            "independent_initialization": model.get("independent_initialization"),
            "shared_trainable_weights": model.get("shared_trainable_weights"),
        })

    validation_errors: list[str] = []
    for record in records:
        validation_errors.extend(validate_record(record, schema))
    model_ids = [str(item.get("model_id") or "") for item in model_targets]
    if len(masterbots) != 65:
        validation_errors.append(f"expected 65 MasterBot model records, found {len(masterbots)}")
    if len(domains) != 55:
        validation_errors.append(f"expected 55 domain-model records, found {len(domains)}")
    if len(model_targets) != 120:
        validation_errors.append(f"expected 120 independent model targets, found {len(model_targets)}")
    if model_fleet.get("canonical_model_count") != 120:
        validation_errors.append(f"fleet registry canonical_model_count must be 120, found {model_fleet.get('canonical_model_count')}")
    if domain_registry.get("canonical_count") != 55:
        validation_errors.append(f"domain registry canonical_count must be 55, found {domain_registry.get('canonical_count')}")
    declared_counts = model_fleet.get("counts", {})
    for key, expected in (("masterbot_models", 65), ("domain_specialist_models", 55), ("total_independent_models", 120)):
        if declared_counts.get(key) != expected:
            validation_errors.append(f"fleet registry counts.{key} must be {expected}, found {declared_counts.get(key)}")
    if bot_audit.get("specialist_agent_count") not in (None, len(bot_audit.get("specialist_agents", []))):
        validation_errors.append("specialist_agent_count does not match specialist_agents records")
    if bot_audit.get("total_profile_count") not in (None, summary_profile_count(bot_audit)):
        validation_errors.append("total_profile_count does not match canonical and supplemental profile records")
    if len([value for value in model_ids if value]) != len(set(value for value in model_ids if value)):
        validation_errors.append("duplicate model_id values found across the 120-target registry")
    cross_counts = crosswalk.get("counts", {})
    expected_crosswalk = {
        "masterbots": 65,
        "domain_divisions": 55,
        "approved_primary_domain_mappings": 45,
        "approved_collaborator_mappings": 10,
        "approved_shared_platform_services": 20,
        "unresolved_domain_divisions": 0,
        "unresolved_masterbots": 0,
    }
    for key, expected in expected_crosswalk.items():
        if cross_counts.get(key) != expected:
            validation_errors.append(f"crosswalk {key}: expected {expected}, found {cross_counts.get(key)}")

    summary = {
        "bot_profiles": len(bot_audit.get("canonical_profiles", [])) + len(bot_audit.get("supplemental_profiles", [])),
        "specialist_agents": len(bot_audit.get("specialist_agents", [])),
        "builder_bot_records": len(records),
        "distinct_capability_categories": len(category_counts),
        "masterbot_models": len(masterbots),
        "domain_models": len(domains),
        "independent_model_targets": len(model_targets),
        "production_ready_claims_from_this_inventory": 0,
        "model_targets_claimed_trained": 0,
    }
    return {
        "schema": "dreamco.builder_bot_taxonomy_index.v1",
        "source_commit": source_commit,
        "repository": REPOSITORY,
        "index_status": "PASS" if not validation_errors else "BLOCKED",
        "summary": summary,
        "bot_records": records,
        "bot_source_map": source_map,
        "model_targets": model_targets,
        "model_crosswalk": {
            "status": crosswalk.get("status"),
            "counts": cross_counts,
            "source_refs": crosswalk.get("source_refs", []),
        },
        "validation_errors": validation_errors,
        "truth_boundary": (
            "This index catalogs source inventory only. Every builder record remains CATALOGUED and UNCLASSIFIED "
            "for readiness until its own contracts, permissions, tests, sandbox/integration evidence, and exact-commit receipts are verified. "
            "The 65 MasterBots and 55 domain models remain 120 separate targets; registry specification is not training evidence."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bot-audit", default="config/generated/bot-accounting-placement-audit.json")
    parser.add_argument("--model-fleet", default="config/model-fleet-120-registry.json")
    parser.add_argument("--domain-registry", default="config/domain-55-training-registry.json")
    parser.add_argument("--crosswalk", default="config/generated/masterbot-55-domain-crosswalk.json")
    parser.add_argument("--schema", default="schemas/builder_bot_record.schema.json")
    parser.add_argument("--json-output", default="config/generated/builder-bot-taxonomy-index.json")
    parser.add_argument("--markdown-output", default="reports/BUILDER_BOT_TAXONOMY_INDEX.md")
    args = parser.parse_args()
    read_json = lambda path: json.loads((ROOT / path).read_text(encoding="utf-8"))
    source_commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False
    ).stdout.strip() or "unknown"
    payload = build_index(
        read_json(args.bot_audit), read_json(args.model_fleet),
        read_json(args.domain_registry), read_json(args.crosswalk),
        read_json(args.schema), source_commit,
    )
    json_path = ROOT / args.json_output
    markdown_path = ROOT / args.markdown_output
    json_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    summary = payload["summary"]
    lines = [
        "# Builder-Bot Taxonomy Index", "",
        f"- Builder bot profiles: **{summary['bot_profiles']}**",
        f"- Specialist agents: **{summary['specialist_agents']}**",
        f"- Schema-checked catalog records: **{summary['builder_bot_records']}**",
        f"- Distinct capability categories: **{summary['distinct_capability_categories']}**",
        f"- Independent model targets: **{summary['independent_model_targets']}** (65 MasterBots + 55 domain models)",
        "- Production-ready claims from this inventory: **0**",
        "- Trained-model claims from this inventory: **0**", "",
        f"Index status: **{payload['index_status']}**", "",
        payload["truth_boundary"], "",
    ]
    if payload["validation_errors"]:
        lines.extend(["## Validation errors", *[f"- {error}" for error in payload["validation_errors"]], ""])
    markdown_path.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"index_status": payload["index_status"], **summary, "validation_errors": len(payload["validation_errors"])}, sort_keys=True))
    return 0 if payload["index_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
