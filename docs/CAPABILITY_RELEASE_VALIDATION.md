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

On a controlled release runner, generate a full Git history secret report and CycloneDX SBOM with pinned tool versions:

~~~bash
go install github.com/zricethezav/gitleaks/v8@v8.24.2
gitleaks detect --source . --report-format json --report-path artifacts/release/gitleaks.json --redact --no-banner

go install github.com/anchore/syft/cmd/syft@v1.22.0
syft dir:. -o cyclonedx-json=artifacts/release/sbom.cdx.json
~~~

A secret finding blocks release. The SBOM must be valid CycloneDX JSON and contain components. The SBOM is an inventory, not a license approval.

## Validate a release request

~~~bash
python tools/validate_capability_release.py \
  --manifest config/release-candidates/example-request.json \
  --data-root /path/to/private/DreamCo-data \
  --output artifacts/release/example-evidence.json
~~~

The validator requires a rights-approved dataset, a real candidate with matching checkpoint/tokenizer hashes, the existing license gate's appropriate outcome, a clean secret scan, a nonempty CycloneDX SBOM, passing repeated benchmark evidence, a candidate-bound independent Ed25519 attestation, and a claimable frontier comparison. Private checkpoint and tokenizer paths are resolved only beneath the supplied private data root and are never written into the evidence package.

A successful result is only eligible for human release review. It does not authorize deployment, sale, checkout, or publication. If DREAMCO_RELEASE_EVIDENCE_HMAC_KEY is configured, the output evidence receives an HMAC receipt; otherwise it is explicitly unsigned.

## Current boundary

No current release request or complete live evidence bundle is fabricated by this change. The repository's verified model inventory and frontier run bundle remain empty. The release validator therefore cannot certify a model until real artifacts and independent review records exist.


## Multi-dataset training provenance

Release requests may select either the legacy single `dataset_id` or a non-empty unique `dataset_ids` array. Every selected dataset must be present in the signed rights-approved manifest and have locally verified source bytes.

For multi-dataset releases, the model candidate's `dataset_provenance.dataset_ids` must match the sorted selected IDs. Its `dataset_provenance.dataset_sha256` is the SHA-256 of canonical JSON for the sorted list of `{dataset_id, sha256}` entries, serialized with sorted keys and compact separators. The independent Ed25519 attestation must bind that aggregate training hash and a distinct holdout dataset hash.

Legacy single-dataset requests retain their existing raw dataset SHA-256 contract. A missing, duplicate, unapproved, or changed dataset blocks release.
