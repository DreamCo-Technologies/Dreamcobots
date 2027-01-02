# Capability Release Validation

The release validator composes existing DreamCo validators instead of replacing them:

- Dataset rights, owner/license evidence, local content hashes and training permissions: buddy.learning.model_foundry.validate_manifest.
- Model candidate/checkpoint/tokenizer provenance: tools/build_model_release_candidate.py output contract.
- Asset provenance, rights, attribution, evidence and owner approval: tools/license_provenance_gate.py report.
- Repeated domain/general/safety/privacy/robustness/regression/performance benchmark runs: buddy.benchmarks.division_benchmark_contract.
- Independent holdout review: Ed25519 verifier in stages/05_model_foundry/verify_independent_benchmark.py.
- Frontier comparison claimability: tools/verify_frontier_evidence.py.
- Repository secret scan: Gitleaks JSON report.
- Dependency inventory: CycloneDX SBOM from Syft.

## Request manifest

The exact schema is schemas/capability-release-request.schema.json. All repository artifact paths are relative to the repository root. The private dataset root is passed separately and is never copied into the release evidence.

## Generate supply-chain evidence

On a controlled release runner, generate a full Git history secret report and CycloneDX SBOM with pinned tool versions, then bind both reports to the exact checkout commit. The release scanner uses a strict configuration rather than the convenience scanner’s legacy global allowlists; no credential patterns are silently excluded. The synthetic probe must detect both generic hexadecimal and provider-shaped credentials before either scan runs. All unresolved current-tree or history findings continue to block release:

~~~bash
go install github.com/zricethezav/gitleaks/v8@v8.25.1
python tools/verify_release_scanner.py
go install github.com/anchore/syft/cmd/syft@v1.22.0
mkdir -p artifacts/release
COMMIT=$(git rev-parse HEAD)
gitleaks detect --config tools/release-gitleaks.toml --source . --report-format json --report-path artifacts/release/gitleaks.raw.json --redact --no-banner
syft dir:. -o cyclonedx-json=artifacts/release/sbom.cdx.json
python - <<'PY'
import json, subprocess
from pathlib import Path
root = Path("artifacts/release")
commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
version = subprocess.check_output(["gitleaks", "version"], text=True).strip()
findings = json.loads((root / "gitleaks.raw.json").read_text(encoding="utf-8"))
if not isinstance(findings, list):
    raise SystemExit("unexpected Gitleaks report format")
(root / "gitleaks.json").write_text(json.dumps({
    "schema": "dreamco.secret_scan_receipt.v1",
    "tested_commit_sha": commit,
    "tool": "gitleaks",
    "tool_version": version,
    "findings": findings,
}, indent=2) + "\n", encoding="utf-8")
sbom_path = root / "sbom.cdx.json"
sbom = json.loads(sbom_path.read_text(encoding="utf-8"))
metadata = sbom.setdefault("metadata", {})
properties = metadata.setdefault("properties", [])
properties = [item for item in properties if item.get("name") != "dreamco:tested_commit_sha"]
properties.append({"name": "dreamco:tested_commit_sha", "value": commit})
metadata["properties"] = properties
sbom_path.write_text(json.dumps(sbom, indent=2) + "\n", encoding="utf-8")
PY
~~~

The validator rejects a secret-scan receipt or SBOM bound to a different commit. A secret finding blocks release. The SBOM must be valid CycloneDX JSON and contain components. The SBOM is an inventory, not a license approval.

## Validate a release request

~~~bash
python tools/validate_capability_release.py \
  --manifest config/release-candidates/example-request.json \
  --data-root /path/to/private/DreamCo-data \
  --output artifacts/release/example-evidence.json
~~~

The validator requires a rights-approved dataset, a real candidate with matching checkpoint/tokenizer hashes, the existing license gate's appropriate outcome, a clean secret scan, a nonempty CycloneDX SBOM, passing repeated benchmark evidence, a candidate-bound independent Ed25519 attestation, and a claimable frontier comparison. Private checkpoint and tokenizer paths are resolved only beneath the supplied private data root and are never written into the evidence package.

A successful result is only eligible for human release review. It does not authorize deployment, sale, checkout, or publication. Commercial release evidence requires DREAMCO_RELEASE_EVIDENCE_HMAC_KEY and is HMAC-signed; private-channel evidence may be unsigned when that key is unavailable.

## Current boundary

No current release request or complete live evidence bundle is fabricated by this change. The repository's verified model inventory and frontier run bundle remain empty. The release validator therefore cannot certify a model until real artifacts and independent review records exist.


## Multi-dataset training provenance

Release requests may select either the legacy single `dataset_id` or a non-empty unique `dataset_ids` array. Every selected dataset must be present in the signed rights-approved manifest and have locally verified source bytes.

For multi-dataset releases, the model candidate's `dataset_provenance.dataset_ids` must match the sorted selected IDs. Its `dataset_provenance.dataset_sha256` is the SHA-256 of canonical JSON for the sorted list of `{dataset_id, sha256}` entries, serialized with sorted keys and compact separators. The independent Ed25519 attestation must bind that aggregate training hash and a distinct holdout dataset hash. A missing or invalid Ed25519 attestation is a hard release blocker, not merely a failed informational check.

Legacy single-dataset requests retain their existing raw dataset SHA-256 contract. A missing, duplicate, unapproved, or changed dataset blocks release.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [tools/build_model_release_candidate.py](../tools/build_model_release_candidate.py); focused test: [tests/test_model_release_candidate.py](../tests/test_model_release_candidate.py).
- Component: [tools/license_provenance_gate.py](../tools/license_provenance_gate.py); focused test: [tests/test_license_provenance_gate.py](../tests/test_license_provenance_gate.py).
- Component: [tools/validate_capability_release.py](../tools/validate_capability_release.py); focused test: [tests/test_validate_capability_release.py](../tests/test_validate_capability_release.py).
- Component: [tools/verify_release_scanner.py](../tools/verify_release_scanner.py); focused test: [tests/test_verify_release_scanner.py](../tests/test_verify_release_scanner.py).
