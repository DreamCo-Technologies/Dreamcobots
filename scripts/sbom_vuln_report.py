#!/usr/bin/env python3
"""Build or enrich a CycloneDX SBOM for the four-domain operational evidence gate.

The gate (evidence/ledger/four_domain_gate.py) requires sbom.cyclonedx.json with:
  - bomFormat == "CycloneDX"
  - components: list
  - critical_vulnerabilities == 0
  - secret_scan_hits == 0
  - license_scan_passed is True

This script never invents vulnerability results. Counts come from a Grype (or
compatible) JSON report when provided. Without a scan report, critical count is
recorded as unknown and the ops domain must fail closed.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _load_json(path: Path) -> dict[str, Any]:
    if not path.is_file() or path.stat().st_size == 0:
        raise SystemExit(f"Missing or empty JSON: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit(f"Expected JSON object: {path}")
    return data


def count_grype_severities(grype_report: dict[str, Any]) -> dict[str, int]:
    """Count matches by severity from a Grype JSON document."""
    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0, "negligible": 0, "unknown": 0}
    matches = grype_report.get("matches")
    if not isinstance(matches, list):
        return counts
    for match in matches:
        if not isinstance(match, dict):
            continue
        vuln = match.get("vulnerability") or {}
        severity = str(vuln.get("severity") or "unknown").strip().lower()
        if severity in counts:
            counts[severity] += 1
        else:
            counts["unknown"] += 1
    return counts


def minimal_cyclonedx(
    *,
    commit_sha: str,
    components: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "metadata": {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "component": {
                "type": "application",
                "name": "Dreamcobots",
                "version": commit_sha[:12] if commit_sha else "unknown",
            },
            "properties": [
                {"name": "dreamco:commit_sha", "value": commit_sha},
                {"name": "dreamco:sbom_producer", "value": "scripts/sbom_vuln_report.py"},
            ],
        },
        "components": components if components is not None else [],
    }


def enrich_for_four_domain_gate(
    bom: dict[str, Any],
    *,
    critical_vulnerabilities: int | None,
    high_vulnerabilities: int = 0,
    secret_scan_hits: int,
    license_scan_passed: bool,
    grype_scanned: bool,
    fail_on_critical: bool = True,
) -> dict[str, Any]:
    """Attach gate-required fields. Does not hide missing scans."""
    if bom.get("bomFormat") != "CycloneDX":
        raise SystemExit("Input SBOM must have bomFormat CycloneDX")
    if not isinstance(bom.get("components"), list):
        bom["components"] = []

    # Gate requires an integer critical count. If no scan ran, use -1 so validation
    # cannot be satisfied by accident (gate checks == 0).
    if critical_vulnerabilities is None:
        critical_field = -1
        scan_status = "not_scanned"
    else:
        critical_field = int(critical_vulnerabilities)
        scan_status = "scanned"

    bom["critical_vulnerabilities"] = critical_field
    bom["high_vulnerabilities"] = int(high_vulnerabilities)
    bom["secret_scan_hits"] = int(secret_scan_hits)
    bom["license_scan_passed"] = bool(license_scan_passed)
    bom["dreamco_sbom_meta"] = {
        "grype_scanned": bool(grype_scanned),
        "scan_status": scan_status,
        "fail_on_critical": bool(fail_on_critical),
        "gate_compatible": (
            critical_field == 0
            and int(secret_scan_hits) == 0
            and bool(license_scan_passed)
            and grype_scanned
        ),
    }
    return bom


def build_report(
    *,
    commit_sha: str,
    bom_path: Path | None,
    grype_path: Path | None,
    secret_hits: int,
    license_ok: bool,
    fail_on_critical: bool,
) -> dict[str, Any]:
    if bom_path and bom_path.is_file():
        bom = _load_json(bom_path)
        if bom.get("bomFormat") != "CycloneDX":
            raise SystemExit(f"Not a CycloneDX document: {bom_path}")
    else:
        bom = minimal_cyclonedx(commit_sha=commit_sha)

    critical: int | None = None
    high = 0
    grype_scanned = False
    if grype_path and grype_path.is_file():
        grype = _load_json(grype_path)
        counts = count_grype_severities(grype)
        critical = counts["critical"]
        high = counts["high"]
        grype_scanned = True

    return enrich_for_four_domain_gate(
        bom,
        critical_vulnerabilities=critical,
        high_vulnerabilities=high,
        secret_scan_hits=secret_hits,
        license_scan_passed=license_ok,
        grype_scanned=grype_scanned,
        fail_on_critical=fail_on_critical,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit-sha", required=True, help="Full 40-char commit SHA")
    parser.add_argument("--bom", type=Path, help="Existing CycloneDX JSON from Syft")
    parser.add_argument("--grype", type=Path, help="Grype JSON report")
    parser.add_argument("--out", type=Path, required=True, help="Output path for gate-shaped SBOM")
    parser.add_argument("--secret-hits", type=int, default=0)
    parser.add_argument("--license-ok", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument(
        "--fail-on-critical",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Exit non-zero when critical vulnerabilities > 0",
    )
    args = parser.parse_args(argv)

    if len(args.commit_sha) != 40:
        print("warning: commit SHA is not 40 characters", file=sys.stderr)

    report = build_report(
        commit_sha=args.commit_sha,
        bom_path=args.bom,
        grype_path=args.grype,
        secret_hits=args.secret_hits,
        license_ok=args.license_ok,
        fail_on_critical=args.fail_on_critical,
    )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote {args.out} components={len(report.get('components') or [])} "
          f"critical={report.get('critical_vulnerabilities')} "
          f"gate_compatible={report.get('dreamco_sbom_meta', {}).get('gate_compatible')}")

    critical = report.get("critical_vulnerabilities")
    if args.fail_on_critical and isinstance(critical, int) and critical > 0:
        print(f"FAIL: {critical} critical vulnerabilities", file=sys.stderr)
        return 2
    if critical == -1:
        print("FAIL: no Grype scan attached; cannot satisfy four-domain ops gate", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
