# SBOM and vulnerability scan (four-domain operational domain)

## Relationship to the four-domain gate

The cryptographic gate implementation is already on main:

- `evidence/ledger/four_domain_gate.py`
- `buddy/evidence/ledger.py` / `buddy/evidence/emitter.py`
- `scripts/collect_domain_evidence.py`

Operational domain validation requires a CycloneDX document that includes:

| Field | Gate rule |
|-------|-----------|
| `bomFormat` | Must be `CycloneDX` |
| `components` | List (may be empty only if scan truly found none) |
| `critical_vulnerabilities` | Must equal `0` |
| `secret_scan_hits` | Must equal `0` |
| `license_scan_passed` | Must be `true` |

## This pipeline

1. **Syft** generates `evidence/artifacts/sbom-syft.cyclonedx.json`.
2. **Grype** scans that SBOM → `evidence/artifacts/grype.json`.
3. **`scripts/sbom_vuln_report.py`** merges counts into `evidence/artifacts/sbom.cyclonedx.json` for the gate.

Workflow: `.github/workflows/sbom-vulnerability-scan.yml`.

## Truth boundaries

- A missing Grype report sets `critical_vulnerabilities: -1` so the ops domain **cannot** pass by omission.
- CI must **not** synthesize training, runtime, or live-connector receipts.
- `assert_production_ready()` still requires all **four** domains for the exact commit.
- Secret-scan hit counts must come from a real scanner (e.g. Gitleaks); defaulting to `0` in the workflow is only valid when a separate secret gate already ran and passed for that commit.

## Local usage

```bash
# After Syft + Grype have written their JSON files:
python scripts/sbom_vuln_report.py \
  --commit-sha "$(git rev-parse HEAD)" \
  --bom evidence/artifacts/sbom-syft.cyclonedx.json \
  --grype evidence/artifacts/grype.json \
  --out evidence/artifacts/sbom.cyclonedx.json \
  --fail-on-critical
```

Then include `sbom.cyclonedx.json` among operational artifacts when sealing four-domain receipts (alongside deployment manifest and rollback drill).
