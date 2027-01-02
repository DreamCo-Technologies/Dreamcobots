# Buddy Fault-Tolerant Division Runtime

**Status:** implementation foundation; not a production certification.

## Canonical identity and scope

The 65 MasterBot identities remain defined by `config/masterbot-65-registry.json`. This runtime is shared infrastructure; it does not generate replacement division directories, rewrite canonical identity, or set lifecycle states to `PRODUCTION_READY`.

## Execution contract

A division implements `RevolutionaryDivisionBase.synthesize_deliverable` and returns structured `artifacts` plus boolean `verification_checks`. The base class enforces explicit permissions, produces a plan, critiques structure, and hashes a canonical receipt. The receipt hash is tamper-evident, not proof of sender identity or a digital signature.

Transient transport failures may be retried. Deterministic quality failures are returned as `DEGRADED`, not retried until they appear to pass. Repeated failures open the in-process circuit breaker. A future shared breaker must persist state and coordinate across workers.

## Evidence ledger

`BuddyEvidenceLedger` stores receipts in local SQLite with WAL mode, uniqueness on receipt hash, indexes, request metadata, and dispatch status. It is local telemetry, not a substitute for a server-side append-only audit service or signed remote attestations. Training ingestion must independently re-check rights, provenance, deduplication, split isolation, and holdout exclusion.

## Cross-repository dispatch

Remote dispatch is opt-in (`allow_remote=True`) and requires `DREAMCO_DISPATCH_TOKEN`. The dispatcher uses the GitHub REST API host and a fixed allowlist. A successful HTTP 204 means GitHub accepted the event; it does not mean the specialist workflow passed. Receiver workflows and callback verification are a separate rollout phase.

## Promotion policy

No manifest is marked production-ready by code generation. Production readiness requires repository tests, integration tests, sandbox evidence, live health checks, rollback evidence, independent review, and the existing division release evidence gate.


## Verification scope clarification

A runtime receipt with `status=VERIFIED` means only that the base class structural self-critique met its configured threshold. Its `verification_scope=STRUCTURAL_ONLY` field is included in the canonical receipt hash and persisted in the SQLite ledger. It is not evidence of domain correctness, real sandbox isolation, integration, live service health, independent review, or production readiness. Those stages require separate evidence and approval. Legacy local ledgers are migrated with an explicit `STRUCTURAL_ONLY` scope for existing records.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_buddy_division_curricula.py](tools/build_buddy_division_curricula.py)
- [tools/train_buddy_division_model.py](tools/train_buddy_division_model.py)
- [tools/validate_buddy_division_masterbot_learning_paths.py](tools/validate_buddy_division_masterbot_learning_paths.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_train_buddy_division_model_cli.py](tests/test_train_buddy_division_model_cli.py)
