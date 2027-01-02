Four-domain cryptographic evidence gate

This is an additive certification primitive. It does not replace Buddy's SQLite telemetry ledger or existing production certification. Each domain receipt is HMAC-SHA256 signed using BUDDY_EVIDENCE_SIGNING_KEY (at least 32 bytes). evidence/manifest.json is also signed and binds each receipt's SHA-256 digest. Verification re-hashes raw artifacts, verifies signatures and exact commit identity, and enforces receipt/freshness TTLs.

Required artifacts and validation contracts are declared in four_domain_gate.py. Training requires real loss history, tokenizer, checkpoint provenance digest, and hashed train/holdout inventories. Runtime requires local-checkpoint traces, memory budget, P50/P95 latency, and passing JUnit XML. Live connections require successful live HTTP status, verified credentials/scopes, and fresh nonzero ingestion. Operations require a clean full Git workspace, commit-bound deployment manifest, verified rollback drill, and clean CycloneDX/license/secret scan.

Do not fabricate metrics or create placeholder files. CI must not synthesize receipts on pull requests or use fixtures as production evidence. This library is not production certification until authentic pipeline hooks, secret provisioning, route/UI integration, and exact-head CI are implemented and verified.

Generated proof files are ignored by Git so the mandatory full-workspace clean check remains meaningful. The operational collector must run after source changes are committed and before receipts are sealed; receipts themselves remain ephemeral CI artifacts.


## Artifact emitter and local verification

The atomic producer is `buddy/evidence/emitter.py`. It writes measured training loss and prompt hashes, copies non-empty checkpoint/tokenizer files, records measured runtime latency and RAM, redacts prompt/output content to SHA-256 fingerprints, and labels fixture connector runs as degraded. Operational artifacts must be supplied as actual deployment, rollback-drill, and CycloneDX source files; this helper does not synthesize them.

The CLI collector is `scripts/collect_domain_evidence.py`. It derives metrics from the artifact files and signs each domain receipt only after domain validation. The `BuddyEvidenceLedger` facade rejects caller-supplied metrics. The verifier accepts an explicit artifact directory so tests can use isolated temporary directories.

Run `bash scripts/verify_end_to_end.sh` after the real training, sandbox, connector, and release-operations jobs have emitted the required artifacts. The script first runs offline unit tests, then requires `BUDDY_EVIDENCE_SIGNING_KEY` (32+ bytes) and verifies all four domains against the exact current commit. It intentionally fails closed if a producer has not emitted real evidence.

This repository snapshot does not contain the proposed root-level scripts/train_student.py (planned — not in the repository yet), buddy/runtime/sandbox_runner.py (planned — not in the repository yet), buddy/connectors/sync_runner.py (planned — not in the repository yet), or command_center/routes/evidence.py (planned — not in the repository yet) paths. Existing training documentation points to the Model Foundry stages and signed-manifest trainer. Do not create substitute runners or claim API integration until those actual producer contracts and the separate Command Center service integration are wired and tested. HMAC authenticates possession of a shared key; it is not asymmetric non-repudiation.


Each receipt and the manifest also store the exact canonical JSON bytes in `signed_payload`; HMAC is calculated over those bytes. This lets the TypeScript Command Center verifier authenticate Python-issued receipts without reserializing floating-point values differently across runtimes. The verifier checks that the signed payload parses to the same JSON structure as the visible receipt before accepting the MAC.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_evidence_emitter.py](tests/test_evidence_emitter.py)
