"""Audit connector and data-portability capability metadata without reading user data."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def _load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return data


def build_report(root: Path) -> dict:
    connector_path = root / "config/buddy-connector-registry.json"
    vault_path = root / "config/buddy-portable-vault-program.json"
    connector = _load(connector_path)
    vault = _load(vault_path)
    profiles = connector.get("data_portability_profiles", [])
    if not isinstance(profiles, list):
        raise ValueError("data_portability_profiles must be a list.")
    ids = [item.get("id") for item in profiles if isinstance(item, dict)]
    if len(ids) != len(profiles) or len(ids) != len(set(ids)):
        raise ValueError("Portability profile IDs must be unique objects.")
    required = ("id", "label", "official_url", "auth_method", "status", "capabilities", "data_categories", "write_policy")
    records = []
    blockers = []
    for profile in profiles:
        missing = [key for key in required if key not in profile or profile[key] in (None, "", [])]
        if missing:
            blockers.append({"profile_id": profile.get("id", "unknown"), "missing_fields": missing})
        records.append({
            "profile_id": profile.get("id"),
            "label": profile.get("label"),
            "auth_method": profile.get("auth_method"),
            "status": profile.get("status"),
            "data_categories": profile.get("data_categories", []),
            "capabilities": profile.get("capabilities", []),
            "scopes_declared": profile.get("default_scopes", []),
            "connection_verified": False,
            "export_verified": False,
            "training_allowed": False,
        })
    features = vault.get("features", [])
    if not isinstance(features, list) or "export" not in features or "import" not in features or "restore manifest" not in features:
        blockers.append({"profile_id": "canonical_portable_vault", "missing_fields": ["export/import/restore contract"]})
    return {
        "schema": "dreamco.buddy.connector_capability_audit.v1",
        "status": "CATALOGED_NOT_CONNECTED" if not blockers else "BLOCKED_METADATA",
        "profile_count": len(records),
        "profiles": records,
        "blockers": blockers,
        "connector_registry_sha256": hashlib.sha256(connector_path.read_bytes()).hexdigest(),
        "portable_vault_contract_sha256": hashlib.sha256(vault_path.read_bytes()).hexdigest(),
        "user_data_accessed": False,
        "private_user_content_collected": False,
        "shared_training_enabled": False,
        "truth_boundary": "This audit reads only checked-in connector and vault contracts. It does not connect accounts, inspect user content, or prove provider exports work.",
    }


def render_markdown(report: dict) -> str:
    lines = [
        "# Buddy Connector and Data Portability Capability Audit", "",
        f"- Status: {report['status']}",
        f"- Registered portability profiles: {report['profile_count']}",
        "- User data accessed: **No**",
        "- Private user content collected: **No**",
        "- Shared training enabled: **No**", "",
        "| Provider | Auth mode | Catalog status | Categories | Scopes | Connected | Export verified |",
        "|---|---|---|---|---|---|---|",
    ]
    for item in report["profiles"]:
        lines.append(
            f"| {item['label']} ({item['profile_id']}) | {item['auth_method']} | {item['status']} | "
            f"{', '.join(item['data_categories'])} | {', '.join(item['scopes_declared']) or 'User portal'} | No | No |"
        )
    lines.extend(["", "## Blockers", ""])
    if report["blockers"]:
        for item in report["blockers"]:
            lines.append(f"- {item}")
    else:
        lines.append("- No structural metadata omissions detected; provider connection and export verification remain unproven.")
    lines.extend(["", "## Source fingerprints", "",
                  f"- Connector registry: {report['connector_registry_sha256']}",
                  f"- Portable vault contract: {report['portable_vault_contract_sha256']}",
                  "", "## Truth boundary", "", report["truth_boundary"], ""])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--out-json", type=Path, default=Path("reports/buddy-connector-capability-audit.json"))
    parser.add_argument("--out-markdown", type=Path, default=Path("reports/BUDDY_CONNECTOR_CAPABILITY_AUDIT.md"))
    args = parser.parse_args()
    report = build_report(args.root)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.out_markdown.parent.mkdir(parents=True, exist_ok=True)
    args.out_markdown.write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("status", "profile_count", "blockers")}, indent=2))
    return 0 if not report["blockers"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
