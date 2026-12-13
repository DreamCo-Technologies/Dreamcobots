Four-domain cryptographic evidence gate

This is an additive certification primitive. It does not replace Buddy's SQLite telemetry ledger or existing production certification. Each domain receipt is HMAC-SHA256 signed using BUDDY_EVIDENCE_SIGNING_KEY (at least 32 bytes). evidence/manifest.json is also signed and binds each receipt's SHA-256 digest. Verification re-hashes raw artifacts, verifies signatures and exact commit identity, and enforces receipt/freshness TTLs.

Required artifacts and validation contracts are declared in four_domain_gate.py. Training requires real loss history, tokenizer, checkpoint provenance digest, and hashed train/holdout inventories. Runtime requires local-checkpoint traces, memory budget, P50/P95 latency, and passing JUnit XML. Live connections require successful live HTTP status, verified credentials/scopes, and fresh nonzero ingestion. Operations require a clean full Git workspace, commit-bound deployment manifest, verified rollback drill, and clean CycloneDX/license/secret scan.

Do not fabricate metrics or create placeholder files. CI must not synthesize receipts on pull requests or use fixtures as production evidence. This library is not production certification until authentic pipeline hooks, secret provisioning, route/UI integration, and exact-head CI are implemented and verified.

Generated proof files are ignored by Git so the mandatory full-workspace clean check remains meaningful. The operational collector must run after source changes are committed and before receipts are sealed; receipts themselves remain ephemeral CI artifacts.
