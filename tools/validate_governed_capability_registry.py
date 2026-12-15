#!/usr/bin/env python3
"""Validate the governed capability registry against canonical Buddy contracts."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema.validators import validator_for

from buddy.fleet_runtime.engines import ENGINE_FUNCS


ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = ROOT / "config/governed-capability-registry.json"
RECORD_SCHEMA_PATH = ROOT / "config/capability-registry-schema.json"


def validate() -> list[str]:
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    schema = json.loads(RECORD_SCHEMA_PATH.read_text(encoding="utf-8"))
    Validator = validator_for(schema)
    Validator.check_schema(schema)
    errors: list[str] = []
    if registry.get("schema") != "dreamco.governed_capability_registry.v1":
        errors.append("unsupported_registry_schema")
    records = registry.get("capabilities")
    if not isinstance(records, list) or not records:
        return errors + ["capabilities_missing_or_empty"]
    seen: set[str] = set()
    fleet_engines: set[str] = set()
    for index, record in enumerate(records):
        capability_id = record.get("capabilityId") if isinstance(record, dict) else None
        if not isinstance(capability_id, str) or capability_id in seen:
            errors.append(f"duplicate_or_missing_capability_id:{index}")
            continue
        seen.add(capability_id)
        for error in Validator(schema).iter_errors(record):
            errors.append(f"{capability_id}:schema:{error.json_path}:{error.message}")
        contract = record.get("contract", {})
        mode = contract.get("executionMode")
        budget = contract.get("budget", {})
        required_budget = (
            "max_input_bytes", "max_output_bytes", "max_latency_ms",
            "max_steps", "max_cost_usd", "max_provider_calls",
        )
        if any(key not in budget for key in required_budget):
            errors.append(f"{capability_id}:budget_fields_incomplete")
        else:
            for key in required_budget:
                value = budget[key]
                if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
                    errors.append(f"{capability_id}:invalid_budget:{key}")
        if mode == "trusted_deterministic":
            engine = contract.get("engine")
            fleet_engines.add(engine)
            if contract.get("runtimeAdapter") != "buddy.fleet_runtime.FleetExecutor":
                errors.append(f"{capability_id}:trusted_runtime_mismatch")
            if contract.get("networkAccess") != "disabled" or contract.get("externalSideEffects") is not False:
                errors.append(f"{capability_id}:trusted_runtime_must_be_offline_and_side_effect_free")
            if contract.get("requiresApproval") is not False:
                errors.append(f"{capability_id}:deterministic_engine_must_not_request_external_approval")
        elif mode == "sandbox":
            if contract.get("runtimeAdapter") != "tools.run_capability_sandbox.execute":
                errors.append(f"{capability_id}:sandbox_adapter_mismatch")
            if contract.get("networkAccess") != "disabled" or contract.get("requiresApproval") is not True:
                errors.append(f"{capability_id}:candidate_sandbox_must_be_offline_and_approved")
        elif mode == "approved_adapter":
            if contract.get("runtimeAdapter") != "buddy.capabilities.runtime.Session":
                errors.append(f"{capability_id}:session_adapter_mismatch")
            if contract.get("networkAccess") != "adapter_scoped" or contract.get("externalSideEffects") is not True:
                errors.append(f"{capability_id}:session_adapter_must_be_explicitly_scoped")
            if contract.get("requiresApproval") is not True:
                errors.append(f"{capability_id}:session_adapter_must_require_approval")
        else:
            errors.append(f"{capability_id}:unsupported_execution_mode")
        for evidence in record.get("evidence", []):
            source = ROOT / str(evidence.get("path", ""))
            if not source.is_file():
                errors.append(f"{capability_id}:evidence_source_missing:{evidence.get('path')}")
    if fleet_engines != set(ENGINE_FUNCS):
        errors.append("fleet_engine_registry_does_not_match_canonical_engine_functions")
    return errors


def main() -> int:
    errors = validate()
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("PASS: governed capability registry schema, engine bindings, budgets and source evidence")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
