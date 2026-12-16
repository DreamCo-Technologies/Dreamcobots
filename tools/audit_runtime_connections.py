#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "website" / "data" / "buddy-connection-catalog.json"
EVIDENCE = ROOT / "config" / "runtime-connection-evidence.json"
OUT = ROOT / "config" / "generated" / "runtime-connection-readiness.json"
REPORT = ROOT / "reports" / "RUNTIME_CONNECTION_READINESS.md"
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
PROBE_ROOT = Path("artifacts/telemetry/runtime-probes")


def valid_timestamp(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def validate_probe_receipt(root: Path, evidence: dict) -> tuple[bool, str]:
    """Require a committed, hash-pinned probe receipt before trusting a status."""
    status = evidence.get("status")
    if status not in {"runtime_verified", "sandbox_verified"}:
        return False, "status_not_verifiable"
    required = {"connection_id", "status", "tested_at", "probe_type", "evidence_reference", "evidence_sha256", "commit_sha"}
    if not required.issubset(evidence):
        return False, "missing_evidence_fields"
    if not valid_timestamp(evidence.get("tested_at")):
        return False, "invalid_tested_at"
    if not isinstance(evidence.get("probe_type"), str) or not evidence["probe_type"].strip():
        return False, "invalid_probe_type"
    if not isinstance(evidence.get("commit_sha"), str) or not SHA_RE.fullmatch(evidence["commit_sha"]):
        return False, "invalid_commit_sha"
    reference = evidence.get("evidence_reference")
    if not isinstance(reference, str):
        return False, "invalid_evidence_reference"
    relative = Path(reference)
    if relative.is_absolute() or ".." in relative.parts or relative.parts[:len(PROBE_ROOT.parts)] != PROBE_ROOT.parts:
        return False, "probe_reference_outside_allowlisted_directory"
    path = (root / relative).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        return False, "probe_reference_escapes_repository"
    if not path.is_file():
        return False, "probe_receipt_missing"
    raw = path.read_bytes()
    if evidence.get("evidence_sha256") != hashlib.sha256(raw).hexdigest():
        return False, "probe_receipt_hash_mismatch"
    try:
        receipt = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return False, "probe_receipt_invalid_json"
    if not isinstance(receipt, dict) or receipt.get("schema") != "dreamco.runtime_connection_probe.v1":
        return False, "probe_receipt_schema_mismatch"
    for field in ("connection_id", "tested_at", "probe_type", "commit_sha"):
        if receipt.get(field) != evidence.get(field):
            return False, "probe_" + field + "_mismatch"
    expected_environment = "production" if status == "runtime_verified" else "sandbox"
    if receipt.get("environment") != expected_environment:
        return False, "probe_environment_mismatch"
    if receipt.get("result") != "success":
        return False, "probe_not_successful"
    http_status = receipt.get("http_status")
    if isinstance(http_status, bool) or not isinstance(http_status, int) or not 200 <= http_status < 300:
        return False, "probe_http_status_not_successful"
    return True, "verified_probe_receipt"


def build_readiness(catalog: dict, evidence_doc: dict, root: Path) -> dict:
    evidence_by = {
        row.get("connection_id"): row
        for row in evidence_doc.get("evidence", [])
        if isinstance(row, dict) and row.get("connection_id")
    }
    rows, errors = [], []
    for profile in catalog.get("platform_profiles", []):
        cid = profile.get("id")
        evidence = evidence_by.get(cid)
        if evidence and evidence.get("status") in {"runtime_verified", "sandbox_verified"}:
            valid, reason = validate_probe_receipt(root, evidence)
            if valid:
                state = evidence["status"]
            else:
                state = "blocked"
                errors.append({"connection_id": cid, "reason": reason})
        elif evidence and evidence.get("status") in {"blocked", "revoked"}:
            state = evidence["status"]
        else:
            auth = profile.get("auth_method")
            auth_row = next((x for x in catalog.get("auth_methods", []) if x.get("id") == auth), None)
            auth_status = (auth_row or {}).get("status")
            if auth_status == "adapter_ready":
                state = "adapter_ready"
            elif auth_status in {"user_handoff", "configuration_required"}:
                state = "credentials_required"
            else:
                state = "declared"
        rows.append({
            "connection_id": cid, "label": profile.get("label"), "contract": profile.get("contract"),
            "auth_method": profile.get("auth_method"), "state": state,
            "runtime_verified": state == "runtime_verified",
            "evidence_reference": (evidence or {}).get("evidence_reference"),
            "tested_at": (evidence or {}).get("tested_at"),
        })
    verified = sum(1 for row in rows if row["runtime_verified"])
    return {
        "schema": "dreamco.runtime_connection_readiness.v1", "connection_count": len(rows),
        "runtime_verified_count": verified,
        "all_declared_runtime_connections_verified": bool(rows) and verified == len(rows),
        "connections": rows, "evidence_validation_errors": errors,
        "truth_boundary": evidence_doc["truth_rule"],
    }


def main() -> int:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    evidence_doc = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    payload = build_readiness(catalog, evidence_doc, ROOT)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Runtime Connection Readiness", "",
        f"- Declared platform connections: **{payload['connection_count']}**",
        f"- Runtime verified: **{payload['runtime_verified_count']}**",
        f"- All verified: **{'yes' if payload['all_declared_runtime_connections_verified'] else 'no'}**", "",
        "| Connection | State | Auth | Runtime evidence |",
        "| --- | --- | --- | --- |",
    ]
    for row in payload["connections"]:
        lines.append(f"| {row['label']} | {row['state']} | {row['auth_method']} | {row['evidence_reference'] or 'none'} |")
    if payload["evidence_validation_errors"]:
        lines.extend(["", "## Invalid evidence receipts", ""])
        for error in payload["evidence_validation_errors"]:
            lines.append(f"- {error['connection_id']}: {error['reason']}")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({
        "ok": not payload["evidence_validation_errors"], "connections": payload["connection_count"],
        "runtime_verified": payload["runtime_verified_count"],
        "all_verified": payload["all_declared_runtime_connections_verified"],
        "invalid_evidence": len(payload["evidence_validation_errors"]),
    }, indent=2))
    return 0 if not payload["evidence_validation_errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
