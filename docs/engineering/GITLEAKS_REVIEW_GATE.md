# Owner-reviewed secret-scan evidence

The Release Supply Chain Evidence workflow scans every PR and every main push with pinned Gitleaks v8.24.2 and the exact existing marker-only configuration (SHA-256 9a019c7809909a7eac1434e4c267865896662a1a1c4748fa57a544393f9bde), current tree and all fetched history. Its process returns failure for any unreviewed, changed, duplicated, unsupported, invalid, or real credential detection, malformed report, tool/config mismatch, shallow history, or scanner error. Both scanner modes are attempted even if the first fails. The existing capability-release validator continues to require zero findings; this change only introduces an independently verified supply-chain review gate, not permission to deploy or release a model.

## Trust boundary

Owner reviews are individual Ed25519 signatures over canonical JSON, not scanner ignore rules. The repository's protected administrator-controlled Actions variable DREAMCO_GITLEAKS_OWNER_PUBLIC_KEYS supplies the owner verification-key map (public keys only). A key supplied by a PR, review payload, scanner artifact, or model is not trusted. A key record has exactly owner_id and public_key (base64-encoded 32-byte Ed25519 public verification key). No owner key or approval is provisioned by this code. If the variable is absent, nonzero detections cannot clear. Owner signing keys remain outside the repository and CI.

The tracked config/security/gitleaks-reviewed-findings.json starts empty. A protected optional Actions variable DREAMCO_GITLEAKS_REVIEW_MANIFEST can supply detached signed reviews instead of committing them into the scanned tree. Signed manifests may also be provided offline via the CLI. Neither source can self-authorize its signing keys. A configured manifest is accepted only with its exact schema and signature verification; review lifetime is at most 30 days. Removing an owner key revokes its outstanding approvals.

Protect the review workflow, verifier, trust settings, and release gates with the existing repository owner/security review and branch protection. Never merge a PR that can modify such controls solely on its own reported CI pass. In a stronger deployment, run the approved verifier from a protected trusted revision against PR content treated as data; do not execute untrusted PR code in pull_request_target with privileged credentials.

## Review process

1. Run the pinned scanner gate on an exact checked-out revision. Inspect the redacted current-tree/history triage and gitleaks-reviewed-gate.json artifact. Gitleaks 8.24.2 writes its fully redacted report to an owner-only temporary directory outside the checkout, parsed in memory and deleted even on errors. Unredacted Secret values are rejected. Match context is never persisted in repository artifacts or emitted; scanner stderr/stdout are discarded. The original detection count and scanner exit status remain visible.
2. An owner/security reviewer independently checks a finding and its nonsecret typed provenance. Never approve an actual credential; revoke/rotate it with its issuer and remediate exposure separately. Do not approve an unsupported proof or unavailable evidence.
3. For each finding, the artifact supplies a binding and binding_sha256. The digest covers only scanner/location/Git metadata, never a credential or raw match. The binding includes repository, exact scanner version/policy/config digest, scan mode, rule, path, start/end line/column, history commit (actual history findings), immutable file Git blob ID and redacted occurrence group.
4. Construct a payload with fields schema (dreamco.gitleaks.individual_review.v1), repository, review_id, reviewer_id, reviewer_role (REPOSITORY_OWNER), issued_at, expires_at, decision (NON_SECRET_FALSE_POSITIVE), binding, binding_sha256, reviewed_source_commit, and proof. The owner signs the existing canonical_bytes(payload) with their trusted offline Ed25519 signing key. Envelope fields are signer_id, payload, signature (base64). The review manifest has schema dreamco.gitleaks.review_manifest.v1 and reviews array.
5. Current-tree approvals require the reviewed source commit to be an ancestor of the scanned commit and exact file blob unchanged. This avoids the self-referential problem of including a signed receipt in the same commit while still rejecting any changed matching file. History approvals bind the exact scanner-reported commit and file blob. Unrelated findings always require their own approval. Revoked/expired/malformed/duplicate receipts fail closed.

## Supported typed proof checks

- git_blob_reference: specific engineering-recovery Git reference fields; reviewed reference must equal the actual tracked reverse-engineering parser blob at the supplied commit.
- artifact_sha256: a generated study-plan or historical tokenizer digest must recompute from exact tracked artifact bytes at the reviewed source commit. Missing artifacts block approval.
- controlled_gate_outcome: exact generated study-plan identifier exists in the manifest; matched text lies in controlled outcome/ceiling fields rather than arbitrary warnings.
- registry_selector: exact module ID and controlled requested division selector match registry schema and review status.
- public_capability_pair: exact adjacent natural-language capability labels in the reviewed codelab source match the direct/generated public occurrence, with uniquely compatible redacted scanner context and pinned fragment coordinates.

Credential-specific rules (including private-key, GitHub PAT and AWS access-token) are never reviewable by this mechanism. Unsupported provenance, externally sourced abstracts, public commitment claims without independently verifiable evidence, ambiguous fragments, and missing historical artifacts remain blocked. Shape-only values are not a proof. No approvals are prefilled. No broad ignores, path exclusions, scanner regex changes (the existing byte-pinned exact redaction marker is the only repository config allowed), credential-pattern weakening, secret-derived matching digest, scanner exit-code suppression, or history rewrite is permitted.

## Offline execution

With the pinned scanner installed and trusted owner verification keys supplied by the operator, run:
python -m tools.review_gitleaks_findings --repository-root . --reviews config/security/gitleaks-reviewed-findings.json --output artifacts/release

Inspect both original scan statuses, finding_count, approved_count, unresolved_count, and pass in the gate output. Exact signed proven findings may be accepted by this supply-chain gate but remain recorded findings. A zero or reviewed result from one scan mode cannot substitute for the other. Production rollout, account key enrollment, actual credential rotation, and full release certification remain separate approvals and checks.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/master_teacher_evidence_gate.py](tools/master_teacher_evidence_gate.py)
- [tools/build_division_owner_review_queue.py](tools/build_division_owner_review_queue.py)
- [tools/review_gitleaks_findings.py](tools/review_gitleaks_findings.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_master_teacher_evidence_gate.py](tests/test_master_teacher_evidence_gate.py)
- [tests/test_review_gitleaks_findings.py](tests/test_review_gitleaks_findings.py)
