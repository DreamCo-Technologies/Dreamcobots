"""Validate the canonical 65 MasterBot mission contracts against the registry and JSON Schema."""
from __future__ import annotations
import json
import re
from pathlib import Path
from jsonschema import Draft202012Validator
ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = ROOT / "config/masterbot-65-mission-contracts.json"
SCHEMA = ROOT / "config/schemas/masterbot-65-mission-contracts.schema.json"
REGISTRY = ROOT / "config/masterbot-65-registry.json"
PRIORITY = ["CommandCore", "DreamCodeLab", "DreamAIInfra", "DreamAgents", "DreamData", "DreamResearch", "DreamKnowledge", "DreamBenchmark", "DreamAutomation", "DreamSecurity", "DreamIntegration", "DreamEvolution", "DreamFinance", "DreamProduct", "DreamOperations"]
def validate(document: dict, registry: dict, schema: dict) -> list[str]:
    errors = []
    schema_errors = sorted(Draft202012Validator(schema).iter_errors(document), key=lambda err: list(map(str, err.absolute_path)))
    errors.extend("JSON Schema: " + err.message for err in schema_errors)
    rows = document.get("divisions", [])
    canonical = registry.get("divisions", [])
    expected = [(x.get("id"), x.get("name")) for x in canonical]
    actual = [(x.get("masterbot_id"), x.get("masterbot_name")) for x in rows if isinstance(x, dict)]
    if len(rows) != 65 or len(actual) != 65: errors.append("exactly 65 division contracts are required")
    if actual != expected: errors.append("contracts must match canonical registry IDs, names, and order exactly")
    if document.get("canonical_count") != 65: errors.append("canonical_count must equal 65")
    if document.get("priority_sequence") != PRIORITY: errors.append("priority sequence does not match the approved first 15")
    slugs = [x.get("slug") for x in rows if isinstance(x, dict)]
    if len(slugs) != len(set(slugs)): errors.append("package slugs must be unique")
    priorities = [x.get("masterbot_name") for x in sorted(rows, key=lambda item: item.get("priority") or 999) if x.get("priority") is not None]
    if priorities != PRIORITY: errors.append("exactly the prioritized 15 contracts must have ordered priority values")
    for row in rows:
        name = row.get("masterbot_name", "UNKNOWN")
        for key in ("mission", "outcome", "authority_boundary"):
            if not isinstance(row.get(key), str) or len(row[key].strip()) < 20: errors.append(f"{name}: {key} is missing or too short")
        if not row.get("serves") or not row.get("focus_areas"): errors.append(f"{name}: serves and focus_areas are required")
        if row.get("routing", {}).get("primary_masterbot_id") != row.get("masterbot_id"): errors.append(f"{name}: route identity mismatch")
        if row.get("routing", {}).get("domain_ownership") != "identity_only_until_crosswalk_owner_approval": errors.append(f"{name}: unapproved domain ownership must remain blocked")
        if row.get("package", {}).get("status") != "SPEC_ONLY": errors.append(f"{name}: package cannot claim implementation status")
    if schema.get("$id") != "https://dreamco-technologies.github.io/Dreamcobots/schemas/masterbot-65-mission-contracts.schema.json": errors.append("unexpected schema identity")
    required = schema.get("required", [])
    for key in required:
        if key not in document: errors.append(f"schema: missing required top-level field {key}")
    if document.get("schema") != schema.get("properties", {}).get("schema", {}).get("const"):
        errors.append("schema: unsupported contract schema version")
    for row in rows:
        if not isinstance(row, dict): continue
        required_division = schema.get("$defs", {}).get("division", {}).get("required", [])
        for key in required_division:
            if key not in row: errors.append(f"{row.get('masterbot_name', 'UNKNOWN')}: schema field {key} is required")
    return errors
def main() -> int:
    doc=json.loads(CONTRACTS.read_text(encoding="utf-8"))
    registry=json.loads(REGISTRY.read_text(encoding="utf-8"))
    schema=json.loads(SCHEMA.read_text(encoding="utf-8"))
    errors=validate(doc,registry,schema)
    print(json.dumps({"status":"invalid" if errors else "valid","contract_count":len(doc.get("divisions",[])),"priority_count":sum(x.get("priority") is not None for x in doc.get("divisions",[])),"errors":errors},indent=2))
    return 1 if errors else 0
if __name__ == "__main__": raise SystemExit(main())
