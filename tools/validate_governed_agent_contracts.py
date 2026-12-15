#!/usr/bin/env python3
"""Validate Buddy's locked ten-contract governed-agent schema registry."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker


ROOT = Path(__file__).resolve().parents[1]
REGISTRY = "schemas/governed-agent-contract-registry.json"
EXPECTED_CONTRACTS = {
    "capability_manifest",
    "execution_evidence",
    "approval_record",
    "repository_health",
    "capability_release_request",
    "dataset_manifest",
    "division_model_manifest",
    "benchmark_result",
    "golden_division_capability",
    "buddy_benchmark_evidence",
}


class ContractRegistryError(ValueError):
    """The canonical contract registry is invalid or incomplete."""


def _load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ContractRegistryError(f"cannot_read_json:{path.as_posix()}") from exc


def load_registry(root: Path = ROOT) -> dict[str, Path]:
    payload = _load_json(root / REGISTRY)
    if not isinstance(payload, dict) or payload.get("schema") != "dreamco.governed_agent_contract_registry.v1":
        raise ContractRegistryError("registry_schema_mismatch")
    contracts = payload.get("contracts")
    if payload.get("contract_count") != 10 or not isinstance(contracts, list) or len(contracts) != 10:
        raise ContractRegistryError("registry_must_lock_exactly_ten_contracts")
    ids = [item.get("id") for item in contracts if isinstance(item, dict)]
    if len(ids) != 10 or len(set(ids)) != 10 or set(ids) != EXPECTED_CONTRACTS:
        raise ContractRegistryError("registry_contract_ids_do_not_match_canonical_set")
    result: dict[str, Path] = {}
    seen_paths: set[str] = set()
    seen_schema_ids: set[str] = set()
    for item in contracts:
        contract_id, relative = item["id"], item.get("path")
        if not isinstance(relative, str) or not relative or relative.startswith("/") or ".." in Path(relative).parts:
            raise ContractRegistryError(f"unsafe_schema_path:{contract_id}")
        if relative in seen_paths:
            raise ContractRegistryError(f"duplicate_schema_path:{relative}")
        seen_paths.add(relative)
        schema_path = (root / relative).resolve()
        if root.resolve() not in schema_path.parents or not schema_path.is_file():
            raise ContractRegistryError(f"schema_file_missing_or_outside_repo:{relative}")
        schema = _load_json(schema_path)
        if not isinstance(schema, dict) or schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
            raise ContractRegistryError(f"schema_draft_mismatch:{relative}")
        schema_id = schema.get("$id")
        if schema_id is not None:
            if not isinstance(schema_id, str) or not schema_id or schema_id in seen_schema_ids:
                raise ContractRegistryError(f"invalid_or_duplicate_schema_id:{relative}")
            seen_schema_ids.add(schema_id)
        try:
            Draft202012Validator.check_schema(schema)
        except Exception as exc:
            raise ContractRegistryError(f"invalid_json_schema:{relative}") from exc
        result[contract_id] = schema_path
    return result


def validate_instance(contract_id: str, instance: Any, root: Path = ROOT) -> list[str]:
    registry = load_registry(root)
    if contract_id not in registry:
        raise ContractRegistryError(f"unknown_contract:{contract_id}")
    schema = _load_json(registry[contract_id])
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(instance), key=lambda item: list(item.path))
    formatted = []
    for error in errors:
        path = ".".join(str(part) for part in error.absolute_path) or "$"
        formatted.append(f"{path}: {error.message}")
    return formatted


def validate_registry(root: Path = ROOT) -> dict[str, Any]:
    registry = load_registry(root)
    return {
        "schema": "dreamco.governed_agent_contract_validation.v1",
        "registry": REGISTRY,
        "contract_count": len(registry),
        "contract_ids": sorted(registry),
        "gate_passed": True,
        "truth_boundary": "This validates the locked schemas and supplied instances; registration adapters must call validate_instance before accepting runtime manifests.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    parser.add_argument("--contract")
    parser.add_argument("--instance", type=Path)
    args = parser.parse_args(argv)
    try:
        if bool(args.contract) != bool(args.instance):
            raise ContractRegistryError("--contract and --instance must be supplied together")
        if args.contract:
            instance = _load_json(args.instance)
            errors = validate_instance(args.contract, instance, args.repo_root.resolve())
            result = {
                "contract": args.contract,
                "instance": str(args.instance),
                "gate_passed": not errors,
                "errors": errors,
            }
        else:
            result = validate_registry(args.repo_root.resolve())
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result["gate_passed"] else 1
    except ContractRegistryError as exc:
        print(json.dumps({"gate_passed": False, "error": str(exc)}, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
}: {error.message}"
        for error in errors
    ]


def validate_registry(root: Path = ROOT) -> dict[str, Any]:
    registry = load_registry(root)
    return {
        "schema": "dreamco.governed_agent_contract_validation.v1",
        "registry": REGISTRY,
        "contract_count": len(registry),
        "contract_ids": sorted(registry),
        "gate_passed": True,
        "truth_boundary": "This validates the locked schemas and supplied instances; registration adapters must call validate_instance before accepting runtime manifests.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    parser.add_argument("--contract")
    parser.add_argument("--instance", type=Path)
    args = parser.parse_args(argv)
    try:
        if bool(args.contract) != bool(args.instance):
            raise ContractRegistryError("--contract and --instance must be supplied together")
        if args.contract:
            instance = _load_json(args.instance)
            errors = validate_instance(args.contract, instance, args.repo_root.resolve())
            result = {
                "contract": args.contract,
                "instance": str(args.instance),
                "gate_passed": not errors,
                "errors": errors,
            }
        else:
            result = validate_registry(args.repo_root.resolve())
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result["gate_passed"] else 1
    except ContractRegistryError as exc:
        print(json.dumps({"gate_passed": False, "error": str(exc)}, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
