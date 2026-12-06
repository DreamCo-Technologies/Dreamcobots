#!/usr/bin/env python3
"""Audit the canonical 65 MasterBot contracts without granting readiness.

This is an inventory/evidence gate, not a runtime certification. It deliberately
fails closed when implementation or evidence is absent and never edits source data.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config/masterbot-65-registry.json"
CONTRACTS = ROOT / "config/masterbot-65-mission-contracts.json"
BASE_CLASS = "RevolutionaryDivisionBase"
LIFECYCLE = (
    "DISCOVERED", "CONFIGURED", "CONNECTED", "AUTHORIZED", "HEALTHY",
    "SANDBOX_VERIFIED", "PRODUCTION_VERIFIED",
)
PLACEHOLDER_NAMES = {"TODO", "FIXME", "NotImplementedError"}
PLACEHOLDER_RETURNS = {"TODO", "IMPLEMENT_ME", "NOT_IMPLEMENTED", "DUMMY", "PLACEHOLDER"}


def load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"required file missing: {path.relative_to(ROOT)}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"expected JSON object: {path.relative_to(ROOT)}")
    return value


def add_issue(issues: list[dict[str, str]], severity: str, code: str,
              message: str, path: str = "") -> None:
    issues.append({"severity": severity, "code": code, "message": message, "path": path})


def parse_frontmatter(path: Path) -> dict[str, Any] | None:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\s*\n(.*?)\n---\s*(?:\n|$)", text, re.S)
    if not match:
        return None
    # Avoid a YAML dependency: only scalar key/value fields are relevant here.
    fields: dict[str, Any] = {}
    for line in match.group(1).splitlines():
        found = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*?)\s*$", line)
        if found:
            fields[found.group(1)] = found.group(2).strip().strip("'\"")
    return fields


def python_module_issues(path: Path, issues: list[dict[str, str]], division_id: int) -> None:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except (SyntaxError, UnicodeDecodeError) as exc:
        add_issue(issues, "BLOCKER", "PYTHON_PARSE_ERROR", str(exc), path.relative_to(ROOT).as_posix())
        return

    classes = {node.name: node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)}
    inherits_base = any(
        any((isinstance(base, ast.Name) and base.id == BASE_CLASS) or
            (isinstance(base, ast.Attribute) and base.attr == BASE_CLASS)
            for base in cls.bases)
        for cls in classes.values()
    )
    if not inherits_base:
        add_issue(issues, "BLOCKER", "BASE_CLASS_NOT_FOUND",
                  f"module does not declare a class inheriting {BASE_CLASS}",
                  path.relative_to(ROOT).as_posix())

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for child in ast.walk(node):
                if isinstance(child, ast.Pass):
                    add_issue(issues, "BLOCKER", "PASS_STUB",
                              f"{node.name} contains a pass statement",
                              path.relative_to(ROOT).as_posix())
                if isinstance(child, ast.Raise):
                    target = child.exc.func if isinstance(child.exc, ast.Call) else child.exc
                    if isinstance(target, ast.Name) and target.id == "NotImplementedError":
                        add_issue(issues, "BLOCKER", "NOT_IMPLEMENTED",
                                  f"{node.name} raises NotImplementedError",
                                  path.relative_to(ROOT).as_posix())
                if isinstance(child, ast.Name) and child.id in PLACEHOLDER_NAMES:
                    add_issue(issues, "WARNING", "PLACEHOLDER_MARKER",
                              f"{node.name} contains {child.id}", path.relative_to(ROOT).as_posix())
                if isinstance(child, ast.Constant) and isinstance(child.value, str):
                    if child.value.strip().upper() in PLACEHOLDER_RETURNS:
                        add_issue(issues, "BLOCKER", "DUMMY_RETURN",
                                  f"{node.name} returns a placeholder sentinel",
                                  path.relative_to(ROOT).as_posix())


def audit() -> dict[str, Any]:
    global_issues: list[dict[str, str]] = []
    registry = load_json(REGISTRY)
    contracts = load_json(CONTRACTS)
    registry_rows = registry.get("divisions")
    contract_rows = contracts.get("divisions")
    if not isinstance(registry_rows, list) or registry.get("canonical_count") != 65:
        raise ValueError("registry must declare canonical_count=65 and a divisions array")
    if not isinstance(contract_rows, list) or contracts.get("canonical_count") != 65:
        raise ValueError("mission contracts must declare canonical_count=65 and a divisions array")

    by_id: dict[int, dict[str, Any]] = {}
    for row in registry_rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), int):
            add_issue(global_issues, "BLOCKER", "INVALID_REGISTRY_ROW", "registry row lacks integer id")
            continue
        ident = row["id"]
        if ident in by_id:
            add_issue(global_issues, "BLOCKER", "DUPLICATE_DIVISION_ID", f"duplicate registry id {ident}")
        by_id[ident] = row
    expected = set(range(1, 66))
    if set(by_id) != expected:
        add_issue(global_issues, "BLOCKER", "CANONICAL_ID_SET_MISMATCH",
                  f"expected IDs 1..65; missing={sorted(expected-set(by_id))}, extra={sorted(set(by_id)-expected)}")

    contract_by_id: dict[int, dict[str, Any]] = {}
    for row in contract_rows:
        if not isinstance(row, dict) or not isinstance(row.get("masterbot_id"), int):
            add_issue(global_issues, "BLOCKER", "INVALID_CONTRACT_ROW", "contract row lacks integer masterbot_id")
            continue
        ident = row["masterbot_id"]
        if ident in contract_by_id:
            add_issue(global_issues, "BLOCKER", "DUPLICATE_CONTRACT_ID", f"duplicate contract id {ident}")
        contract_by_id[ident] = row
    if set(contract_by_id) != expected:
        add_issue(global_issues, "BLOCKER", "CONTRACT_ID_SET_MISMATCH",
                  f"expected IDs 1..65; missing={sorted(expected-set(contract_by_id))}, extra={sorted(set(contract_by_id)-expected)}")

    lanes: list[dict[str, Any]] = []
    for ident in sorted(expected):
        registry_row = by_id.get(ident, {})
        contract = contract_by_id.get(ident, {})
        issues: list[dict[str, str]] = []
        name = str(registry_row.get("name", "")).strip()
        contract_name = str(contract.get("masterbot_name", "")).strip()
        if not name:
            add_issue(issues, "BLOCKER", "MISSING_CANONICAL_NAME", "registry name is empty")
        if contract_name != name:
            add_issue(issues, "BLOCKER", "IDENTITY_MISMATCH",
                      f"registry name={name!r}, contract name={contract_name!r}")
        for field in ("mission", "authority_boundary"):
            if not str(contract.get(field, "")).strip():
                add_issue(issues, "BLOCKER", "MISSING_CONTRACT_FIELD", f"contract field {field!r} is missing")
        package = contract.get("package") if isinstance(contract.get("package"), dict) else {}
        package_path = str(package.get("path", "")).strip()
        entrypoint = str(package.get("entrypoint", "")).strip()
        if not package_path or not entrypoint:
            add_issue(issues, "BLOCKER", "MISSING_PACKAGE_MAPPING", "package.path and package.entrypoint are required")
            entry_path = None
        else:
            entry_path = ROOT / package_path / entrypoint
            resolved_root = ROOT.resolve()
            resolved_entry = entry_path.resolve()
            if resolved_root not in resolved_entry.parents and resolved_entry != resolved_root:
                add_issue(issues, "BLOCKER", "ENTRYPOINT_PATH_ESCAPE",
                          "declared entrypoint resolves outside the repository root")
                entry_path = None
            elif not entry_path.exists():
                add_issue(issues, "BLOCKER", "ENTRYPOINT_MISSING",
                          f"declared entrypoint does not exist: {package_path}/{entrypoint}")
        package_status = str(package.get("status", "UNKNOWN"))
        if package_status not in {"IMPLEMENTED", "TESTED", "VERIFIED", "PRODUCTION_VERIFIED"}:
            add_issue(issues, "BLOCKER", "PACKAGE_NOT_IMPLEMENTED",
                      f"package status is {package_status!r}; declaration is not runtime evidence")
        if entry_path and entry_path.suffix == ".py" and entry_path.is_file():
            python_module_issues(entry_path, issues, ident)
        if entry_path and entry_path.is_file() and entry_path.suffix == ".json":
            try:
                manifest = load_json(entry_path)
                caps = manifest.get("capabilities", [])
                if isinstance(caps, list):
                    for cap in caps:
                        if isinstance(cap, dict) and cap.get("id") and not re.fullmatch(r"CAP-\d{3}", str(cap["id"])):
                            add_issue(issues, "BLOCKER", "INVALID_CAPABILITY_ID",
                                      f"capability id must match CAP-NNN: {cap.get('id')!r}")
            except ValueError as exc:
                add_issue(issues, "BLOCKER", "INVALID_ENTRYPOINT_JSON", str(exc), entry_path.relative_to(ROOT).as_posix())

        training = contract.get("training") if isinstance(contract.get("training"), dict) else {}
        evidence = contract.get("evidence") if isinstance(contract.get("evidence"), dict) else {}
        status = str(contract.get("status", "UNKNOWN"))
        if status not in {"IMPLEMENTED", "TESTED", "VERIFIED", "PRODUCTION_VERIFIED"}:
            add_issue(issues, "BLOCKER", "CONTRACT_NOT_IMPLEMENTED",
                      f"contract status is {status!r}")
        if evidence.get("independent_holdout_required") is not True:
            add_issue(issues, "BLOCKER", "HOLDOUT_POLICY_MISSING", "independent holdout requirement is not true")
        if training.get("requires_authorized_sources") is not True:
            add_issue(issues, "BLOCKER", "DATA_RIGHTS_POLICY_MISSING", "authorized-source requirement is not true")

        lanes.append({
            "division_id": ident,
            "division_name": name,
            "package_path": package_path or None,
            "entrypoint": f"{package_path}/{entrypoint}" if package_path and entrypoint else None,
            "declared_status": status,
            "readiness": "BLOCKED" if any(i["severity"] == "BLOCKER" for i in issues) else "EVIDENCE_REQUIRED",
            "blocker_count": sum(i["severity"] == "BLOCKER" for i in issues),
            "issues": issues,
        })

    # Markdown in the canonical divisions/ tree is treated as an executable spec.
    spec_root = ROOT / "divisions"
    unmapped: list[str] = []
    if spec_root.exists():
        for path in sorted(spec_root.rglob("*.md")):
            fields = parse_frontmatter(path)
            required = ("division_id", "lane_number", "owner_repo", "input_schema")
            if fields is None or any(not fields.get(key) for key in required):
                unmapped.append(path.relative_to(ROOT).as_posix())
                add_issue(global_issues, "BLOCKER", "UNMAPPED_MARKDOWN_SPEC",
                          "Markdown spec lacks required frontmatter; quarantined, no lane inferred",
                          path.relative_to(ROOT).as_posix())
                continue
            try:
                lane = int(str(fields["lane_number"]))
                division_id = int(str(fields["division_id"]))
            except ValueError:
                lane = division_id = -1
            if lane not in expected or division_id not in expected or lane != division_id:
                add_issue(global_issues, "BLOCKER", "INVALID_MARKDOWN_LANE",
                          "division_id and lane_number must identify the same canonical lane 01..65",
                          path.relative_to(ROOT).as_posix())

    blocker_total = sum(row["blocker_count"] for row in lanes) + sum(
        issue["severity"] == "BLOCKER" for issue in global_issues
    )
    return {
        "schema": "dreamco.division_readiness_audit.v1",
        "source_registry": REGISTRY.relative_to(ROOT).as_posix(),
        "source_contracts": CONTRACTS.relative_to(ROOT).as_posix(),
        "canonical_division_count": 65,
        "audited_division_count": len(lanes),
        "production_ready_count": sum(row["readiness"] == "PRODUCTION_READY" for row in lanes),
        "blocked_division_count": sum(row["readiness"] == "BLOCKED" for row in lanes),
        "blocker_count": blocker_total,
        "unmapped_markdown_specs": unmapped,
        "global_issues": global_issues,
        "divisions": lanes,
        "status": "BLOCKED" if blocker_total else "EVIDENCE_REQUIRED",
        "note": "Static audit only; production readiness additionally requires exact-SHA runtime, sandbox, integration, holdout, security, backup/restore, and owner approval evidence.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json-out", type=Path, help="write the full machine-readable report")
    parser.add_argument("--fail-on-blockers", action="store_true", help="exit 1 when any blocker is found")
    args = parser.parse_args()
    try:
        report = audit()
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "AUDIT_ERROR", "error": str(exc)}, indent=2))
        return 2
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        destination = args.json_out if args.json_out.is_absolute() else ROOT / args.json_out
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(rendered, encoding="utf-8")
    print(json.dumps({key: report[key] for key in (
        "status", "canonical_division_count", "audited_division_count",
        "production_ready_count", "blocked_division_count", "blocker_count",
        "unmapped_markdown_specs"
    )}, indent=2))
    if args.fail_on_blockers and report["blocker_count"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
