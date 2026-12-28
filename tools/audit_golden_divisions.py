#!/usr/bin/env python3
"""Read-only audit for the Golden Division Blueprint and canonical MasterBot registry."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "config" / "masterbot-65-registry.json"
DEFAULT_CONFIG_DIR = ROOT / "config" / "divisions"
DEFAULT_LAYOUT_DIR = ROOT / "divisions"
REQUIRED_LAYOUT_FILES = (
    ".dreamco/capability.json", "src/__init__.py", "src/engine.py",
    "src/synthesizer.py", "src/evaluator.py", "schemas/io_contract.json",
    "tests/test_contract.py", "tests/test_execution.py", "README.md",
)
LIFECYCLE = (
    "DISCOVERED", "CONFIGURED", "IMPLEMENTED", "REPOSITORY_TESTED",
    "SANDBOX_VERIFIED", "INTEGRATION_VERIFIED", "LIVE_VERIFIED", "PRODUCTION_READY",
)
EVIDENCE_REQUIRED_FROM = LIFECYCLE.index("SANDBOX_VERIFIED")


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def _normal(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def _expected_folder(number: int, name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.casefold()).strip("_")
    return f"{number:03d}_{slug}"


def _validate_registry(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    errors: list[str] = []
    data = _read_json(path)
    rows = data.get("divisions") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return [], [f"{path}: divisions must be an array"]
    declared = data.get("canonical_count")
    if declared != len(rows):
        errors.append(f"{path}: canonical_count={declared!r} but divisions contains {len(rows)} rows")
    ids: list[int] = []
    names: list[str] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append(f"{path}: divisions[{index}] must be an object")
            continue
        number, name = row.get("id"), row.get("name")
        if not isinstance(number, int) or isinstance(number, bool) or number < 1:
            errors.append(f"{path}: divisions[{index}].id must be a positive integer")
            continue
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{path}: divisions[{index}].name must be a non-empty string")
            continue
        ids.append(number)
        names.append(name.strip())
    if len(ids) != len(set(ids)):
        errors.append(f"{path}: duplicate division IDs")
    if len({_normal(name) for name in names}) != len(names):
        errors.append(f"{path}: duplicate normalized division names")
    if sorted(ids) != list(range(1, len(rows) + 1)):
        errors.append(f"{path}: IDs must be contiguous from 1 through {len(rows)}")
    if declared != 65:
        errors.append(f"{path}: expected canonical_count 65, found {declared!r}")
    return rows, errors


def _audit_config_manifests(config_dir: Path, registry_rows: list[dict[str, Any]]) -> tuple[int, list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    known = {_normal(row["name"]) for row in registry_rows if isinstance(row, dict) and isinstance(row.get("name"), str)}
    paths = sorted(config_dir.glob("*.json")) if config_dir.is_dir() else []
    for path in paths:
        try:
            data = _read_json(path)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        identity = data.get("identity") if isinstance(data, dict) else None
        if not isinstance(identity, dict):
            errors.append(f"{path}: missing identity object")
            continue
        division_name = identity.get("division") or identity.get("displayName")
        if not isinstance(division_name, str) or _normal(division_name) not in known:
            errors.append(f"{path}: division identity does not map to the canonical 65-entry registry")
    if len(paths) < len(registry_rows):
        warnings.append(
            f"{len(paths)} Division Superbot config files exist for {len(registry_rows)} canonical MasterBots; "
            "configuration coverage is partial and is not treated as runtime readiness."
        )
    return len(paths), errors, warnings


def _validate_manifest(path: Path, expected_number: int, expected_name: str) -> list[str]:
    errors: list[str] = []
    try:
        data = _read_json(path)
    except ValueError as exc:
        return [str(exc)]
    required = (
        "schema_version", "division_id", "division_number", "division_name", "owner_repo",
        "lifecycle_stage", "capabilities", "forbidden_actions", "required_permissions", "entrypoint", "evidence",
    )
    for key in required:
        if key not in data:
            errors.append(f"{path}: missing {key}")
    if data.get("schema_version") != "1.0.0":
        errors.append(f"{path}: schema_version must be 1.0.0")
    if data.get("division_number") != expected_number:
        errors.append(f"{path}: division_number does not match canonical registry")
    if data.get("division_name") != expected_name:
        errors.append(f"{path}: division_name does not match canonical registry")
    expected_id = _expected_folder(expected_number, expected_name)
    if data.get("division_id") != expected_id:
        errors.append(f"{path}: division_id must be {expected_id}")
    if data.get("owner_repo") != "DreamCo-Technologies/Dreamcobots":
        errors.append(f"{path}: owner_repo must be DreamCo-Technologies/Dreamcobots")
    if data.get("entrypoint") != "src.engine:DivisionEngine":
        errors.append(f"{path}: entrypoint must be src.engine:DivisionEngine")
    stage = data.get("lifecycle_stage")
    if stage not in LIFECYCLE:
        errors.append(f"{path}: invalid lifecycle_stage {stage!r}")
    for key in ("capabilities", "forbidden_actions", "required_permissions", "evidence"):
        if not isinstance(data.get(key), list):
            errors.append(f"{path}: {key} must be an array")
    evidence = data.get("evidence", [])
    if isinstance(stage, str) and stage in LIFECYCLE and LIFECYCLE.index(stage) >= EVIDENCE_REQUIRED_FROM:
        valid = any(
            isinstance(item, dict)
            and item.get("result") == "PASS"
            and isinstance(item.get("verifier"), str) and item["verifier"].strip()
            and isinstance(item.get("verifier_version"), str) and item["verifier_version"].strip()
            and re.fullmatch(r"[0-9a-f]{40}", str(item.get("commit_sha", "")))
            and re.fullmatch(r"[0-9a-f]{64}", str(item.get("receipt_sha256", "")))
            and isinstance(item.get("timestamp_utc"), str) and len(item["timestamp_utc"]) >= 20
            for item in evidence if isinstance(evidence, list)
        )
        if not valid:
            errors.append(f"{path}: {stage} requires a passing, commit-pinned verifier receipt")
    return errors


def _audit_layout(layout_dir: Path, registry_rows: list[dict[str, Any]], require_layout: bool) -> tuple[int, list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    if not layout_dir.exists():
        if require_layout:
            errors.append(f"{layout_dir}: required division folder layout does not exist")
        else:
            warnings.append(f"{layout_dir}: folder rollout has not started; canonical registry audit only")
        return 0, errors, warnings
    expected = {_expected_folder(int(row["id"]), str(row["name"])): row for row in registry_rows}
    found = {entry.name: entry for entry in layout_dir.iterdir() if entry.is_dir() and not entry.name.startswith(".")}
    for extra in sorted(set(found) - set(expected)):
        errors.append(f"{found[extra]}: directory is not in the canonical MasterBot registry")
    for folder_name, row in expected.items():
        folder = found.get(folder_name)
        if folder is None:
            if require_layout:
                errors.append(f"{layout_dir / folder_name}: missing canonical division folder")
            continue
        if folder.is_symlink():
            errors.append(f"{folder}: symlinked division folders are not permitted")
            continue
        for relative in REQUIRED_LAYOUT_FILES:
            target = folder / relative
            if not target.is_file() or target.is_symlink():
                errors.append(f"{target}: required regular file is missing")
        manifest = folder / ".dreamco" / "capability.json"
        if manifest.is_file() and not manifest.is_symlink():
            errors.extend(_validate_manifest(manifest, int(row["id"]), str(row["name"])))
        contract = folder / "schemas" / "io_contract.json"
        if contract.is_file() and not contract.is_symlink():
            try:
                value = _read_json(contract)
                if value.get("schema_version") != "1.0.0":
                    errors.append(f"{contract}: schema_version must be 1.0.0")
                for key in ("input_schema", "output_schema"):
                    if not isinstance(value.get(key), dict) or value[key].get("type") != "object":
                        errors.append(f"{contract}: {key} must be a JSON Schema object")
            except ValueError as exc:
                errors.append(str(exc))
    if not require_layout and len(found) < len(expected):
        warnings.append(f"{len(found)} of {len(expected)} canonical division folders currently exist")
    if require_layout and len(found) != len(expected):
        errors.append(f"expected {len(expected)} division folders, found {len(found)}")
    return len(found), errors, warnings


def audit(registry_path: Path, config_dir: Path, layout_dir: Path, require_layout: bool = False) -> dict[str, Any]:
    rows, errors = _validate_registry(registry_path)
    config_count, config_errors, config_warnings = _audit_config_manifests(config_dir, rows)
    folder_count, folder_errors, folder_warnings = _audit_layout(layout_dir, rows, require_layout)
    errors.extend(config_errors)
    errors.extend(folder_errors)
    warnings = config_warnings + folder_warnings
    return {
        "schema": "dreamco.golden_division_audit.v1",
        "status": "FAIL" if errors else ("PASS_WITH_PENDING_ROLLOUT" if warnings else "PASS"),
        "canonical_count": len(rows),
        "division_config_count": config_count,
        "division_folder_count": folder_count,
        "layout_required": require_layout,
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--config-dir", type=Path, default=DEFAULT_CONFIG_DIR)
    parser.add_argument("--layout-dir", type=Path, default=DEFAULT_LAYOUT_DIR)
    parser.add_argument("--require-layout", action="store_true", help="fail unless all 65 canonical division folders exist and validate")
    args = parser.parse_args()
    report = audit(args.registry, args.config_dir, args.layout_dir, args.require_layout)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 1 if report["status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
