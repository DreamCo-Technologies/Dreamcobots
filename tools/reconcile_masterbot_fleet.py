#!/usr/bin/env python3
"""Reconcile 65 MasterBot identities against fleet profiles without inventing coverage."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config/masterbot-65-registry.json"
CATALOG = ROOT / "config/generated/bots.catalog.json"
MODEL_FLEET = ROOT / "config/model-fleet-120-registry.json"
JSON_OUTPUT = ROOT / "config/generated/masterbot-fleet-reconciliation.json"
REPORT_OUTPUT = ROOT / "reports/MASTERBOT_FLEET_RECONCILIATION.md"


def build_reconciliation(registry: dict[str, Any], catalog: dict[str, Any], model_fleet: dict[str, Any]) -> dict[str, Any]:
    rows = registry.get("divisions")
    if registry.get("canonical_count") != 65 or not isinstance(rows, list) or len(rows) != 65:
        raise ValueError("canonical MasterBot registry must contain exactly 65 divisions")
    ids, names = [x.get("id") for x in rows], [x.get("name") for x in rows]
    if sorted(ids) != list(range(1, 66)) or len(set(names)) != 65 or any(not isinstance(x, str) or not x.strip() for x in names):
        raise ValueError("canonical MasterBot IDs must be 1..65 with unique non-empty names")
    catalog_rows = catalog.get("divisions")
    if not isinstance(catalog_rows, list):
        raise ValueError("generated bot fleet catalog must contain a divisions list")
    by_name = {x.get("name"): x for x in catalog_rows}
    if len(by_name) != len(catalog_rows):
        raise ValueError("generated bot fleet catalog contains duplicate division names")
    bots_by_name: dict[str, list[dict[str, Any]]] = {}
    for bot in catalog.get("bots", []):
        name = (bot.get("identity") or {}).get("division")
        if isinstance(name, str):
            bots_by_name.setdefault(name, []).append(bot)
    model_rows = model_fleet.get("masterbot_models", [])
    model_by_id = {x.get("masterbot_id"): x for x in model_rows}
    if len(model_by_id) != len(model_rows):
        raise ValueError("120-model registry contains duplicate MasterBot IDs")
    divisions = []
    for source in sorted(rows, key=lambda x: x["id"]):
        number, name = source["id"], source["name"]
        entry, bots, model = by_name.get(name), bots_by_name.get(name, []), model_by_id.get(number)
        count = entry.get("profile_count", 0) if entry else 0
        if not isinstance(count, int) or count < 0:
            raise ValueError(f"invalid profile count for {name}")
        contract = entry.get("domain_contract") if entry else None
        contract_ok = isinstance(contract, dict) and bool(str(contract.get("purpose", "")).strip())
        divisions.append({
            "masterbot_id": number, "name": name,
            "model_id": model.get("model_id") if model else None,
            "model_status": model.get("model_status", "MISSING") if model else "MISSING",
            "profile_count": count,
            "profile_inventory_status": "PRESENT" if count else "MISSING",
            "domain_contract_status": "PRESENT" if contract_ok else "MISSING",
            "runtime_routed_profile_count": sum(b.get("readiness", {}).get("buddy_chat_route") == "verified" for b in bots),
            "runtime_route_status": "VERIFIED" if bots and all(b.get("readiness", {}).get("buddy_chat_route") == "verified" for b in bots) else "NOT_EVIDENCED",
        })
    canonical_names = set(names)
    supplemental = [{"name": x["name"], "profile_count": x.get("profile_count", 0), "classification": "SUPPLEMENTAL_NOT_MASTERBOT"} for x in catalog.get("supplemental_divisions", [])]
    supplemental.sort(key=lambda x: x["name"])
    if canonical_names.intersection(x["name"] for x in supplemental):
        raise ValueError("supplemental portfolios must remain separate from canonical MasterBot divisions")
    unknown = sorted(set(by_name) - canonical_names)
    missing_profiles = sum(x["profile_inventory_status"] != "PRESENT" for x in divisions)
    missing_contracts = sum(x["domain_contract_status"] != "PRESENT" for x in divisions)
    registered_models = sum(bool(x["model_id"]) for x in divisions)
    trained_models = sum(x["model_status"] == "TRAINED" for x in divisions)
    summary = {
        "canonical_masterbot_divisions": 65,
        "profile_covered_divisions": 65 - missing_profiles,
        "registry_only_divisions": missing_profiles,
        "missing_domain_contracts": missing_contracts,
        "masterbot_model_identities_registered": registered_models,
        "masterbot_models_trained": trained_models,
        "supplemental_divisions": len(supplemental),
        "unregistered_catalog_divisions": len(unknown),
    }
    status = "RECONCILIATION_REQUIRED" if missing_profiles or missing_contracts or registered_models != 65 or unknown else "IDENTITY_AND_CATALOG_RECONCILED"
    return {
        "schema": "dreamco.masterbot_fleet_reconciliation.v1",
        "source_of_truth": {"masterbot_registry": "config/masterbot-65-registry.json", "bot_fleet_catalog": "config/generated/bots.catalog.json", "model_fleet_registry": "config/model-fleet-120-registry.json"},
        "status": status,
        "policy": {"registry_identity_is_not_profile_implementation": True, "missing_profiles_are_not_synthesized": True, "missing_domain_contracts_are_not_inferred": True, "training_status_requires_signed_full_weight_evidence": True},
        "summary": summary, "divisions": divisions, "supplemental_divisions": supplemental, "unregistered_catalog_divisions": unknown,
    }


def render_report(payload: dict[str, Any]) -> str:
    s = payload["summary"]
    lines = [
        "# MasterBot 65-Division Fleet Reconciliation", "",
        "Generated from the canonical MasterBot registry, generated bot fleet catalog, and independent 120-model registry.", "",
        "## Reconciliation status", "", f"- Status: **{payload['status']}**",
        f"- Canonical MasterBot identities: {s['canonical_masterbot_divisions']}",
        f"- Divisions with catalog profile inventory: {s['profile_covered_divisions']}",
        f"- Registry-only divisions with missing profile inventory: {s['registry_only_divisions']}",
        f"- Missing domain contracts: {s['missing_domain_contracts']}",
        f"- Independent MasterBot model identities registered: {s['masterbot_model_identities_registered']}",
        f"- MasterBot models with trained evidence: {s['masterbot_models_trained']}",
        f"- Supplemental portfolios kept separate: {s['supplemental_divisions']}", "",
        "A registry entry is an identity, not proof of a bot profile, domain contract, runtime route, training run, or production release. Missing profiles and contracts remain explicit gaps; this report does not fabricate them.", "",
        "## Canonical divisions", "",
        "| ID | Division | Profile inventory | Domain contract | Runtime-routed profiles | Model status |",
        "|---:|---|---|---|---:|---|",
    ]
    for x in payload["divisions"]:
        lines.append(f"| {x['masterbot_id']} | {x['name']} | {x['profile_inventory_status']} ({x['profile_count']}) | {x['domain_contract_status']} | {x['runtime_routed_profile_count']} | {x['model_status']} |")
    lines.extend(["", "## Supplemental portfolios", "", "These portfolios are not silently counted as canonical MasterBot divisions.", "", "| Portfolio | Profiles |", "|---|---:|"])
    lines.extend(f"| {x['name']} | {x['profile_count']} |" for x in payload["supplemental_divisions"])
    lines.extend(["", "## Required closure evidence", "", "For every registry-only division: add an owner-approved domain contract and source-backed profile inventory, map runtime routes, add division-specific tests, then regenerate the catalog. Training remains SPECIFIED_NOT_TRAINED until independent full-weight training and checkpoint evidence exists.", ""])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    payload = build_reconciliation(json.loads(REGISTRY.read_text()), json.loads(CATALOG.read_text()), json.loads(MODEL_FLEET.read_text()))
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
    print(json.dumps({"status": payload["status"], **payload["summary"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
