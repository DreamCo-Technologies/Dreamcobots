# DreamCo division model lifecycle

> **SUPERSEDED ARCHITECTURE PROPOSAL — NOT CANONICAL OR PRODUCTION-TRAINABLE.** The registered parameter target remains 54,342,144, but the user-specified canonical MasterBot topology (vocabulary 32,000; hidden size 512; 12 layers; 8 heads; FFN 1,376) evaluates to 54,342,144 under the same formula. The 9,303,936 mismatch is unresolved. `config/model-architecture-decision.json` is authoritative and optimizer execution remains blocked. The legacy 32000/512/12/1376/512 APR-020 shape is a test fixture only. Do not use the old topology in this document as a production training recipe.


## Canonical requirement

The canonical fleet comprises 65 MasterBots plus 55 domain-specialist models: 120 independent model targets. Every model must own and train a complete **54,342,144-parameter full-weight model** with its own unique checkpoint, optimizer/run lineage, tokenizer artifact, dataset manifest, benchmark record, model card, and release evidence.

Shared training code, schedulers, hardware pools, storage services, evaluation harnesses, and approved compatible initialization sources may be reused. Trainable model weights may not be shared between divisions. If a compatible initialization is used, it must match the exact architecture and parameter contract; every division must update and save all 54M parameters independently.

A LoRA/QLoRA adapter, prompt, retrieval index, API alias, routing rule, or frozen shared backbone is not an independent division model. Adapters may be used for supplemental experiments only and never count toward the 65-model deliverable.

## Native architecture and tokenizer

The reference implementation is \`buddy/models/native_45m.py\`. Its exact configuration is hidden size 512, 12 layers, 8 heads, intermediate size 1,376, and a 32,000-token byte-fallback vocabulary (12 structural tokens, 256 byte IDs, 244 reserved domain-token IDs). The module graph is checked against the exact 54,342,144-parameter formula. The tokenizer maps UTF-8 bytes directly and defines twelve structural tokens; each division stores and hashes its own tokenizer snapshot.

The native trainer is wired through the v2 recipe path in `stages/05_model_foundry/train_weights.py`; it requires signed dataset evidence, a signed run ticket, explicit weight-update authorization, and Linux network-namespace isolation. The v2 path is implementation evidence only. It does not mean any of the 65 divisions has completed a run or passed evaluation.

## Training prerequisites

A qualifying training job requires all of the following:

1. Canonical division ownership and an approved domain/data scope.
2. A versioned Dataset Hub card with verified item-level training rights, privacy review, content hash, and train/validation split hashes.
3. A separate evaluation-only private holdout with its own rights and hash evidence; the training worker must never receive the holdout path or contents.
4. A pinned architecture/configuration, division-owned tokenizer artifact, reproducible seed, and tested commit.
5. Explicit compute approval and an isolated network-restricted runner.
6. An executor that measures the instantiated tensor count, verifies all 54M parameters are trainable, records actual optimizer updates, and saves resumable full-weight checkpoints.

Only the exact v2 scratch recipe is eligible for the independent 54M program. The legacy v1 scratch recipe and its permissive parameter tolerance are not qualifying evidence and must be blocked or migrated before use.

## Scheduling semantics

The five-minute planner and six-hour fleet sweep are readiness/preflight cycles. They do not authorize unconditional training or imply that any model was trained. A training job runs only after its data, rights, model, compute, and sandbox requirements are satisfied.

## Evidence and promotion

A division remains blocked until its own checkpoint hashes, measured parameter count, training run, tokenizer hash, dataset lineage, benchmark scores, independent private-holdout result, safety/regression evidence, serving health, rollback test, license review, and independent approval are joined by the release gate. A successful unit test, schedule tick, architecture blueprint, or empty manifest is not a trained model.

## Resource bundles and reverse engineering

Each division references its own resource-readiness bundle. Required services include an isolated dataset catalog, encrypted/versioned object storage and tested backup/restore, rights-cleared ingestion, teacher registry, resource router, isolated training sandbox, benchmark/holdout services, safety/regression suite, serving runtime, and evidence ledger. Resource status remains unprovisioned until live health evidence exists.

Reverse engineering is contract-first and sandbox-only: inspect authorized public interfaces and documentation, extract API/schema behavior, build reproducible fixtures, test failure modes, and record benchmark evidence. Credential/access-control bypass, private-data exfiltration, copying proprietary weights/code, and license circumvention are prohibited.

## Current truth

All 65 model identities remain planned until real division-specific training and release evidence exists. No division is production-ready merely because its registry, recipe, tokenizer, trainer, or architecture tests pass.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/dreamco_division_mastery_orchestrator.py](tools/dreamco_division_mastery_orchestrator.py)
- [buddy/datasets/migrate_division_lifecycle.py](buddy/datasets/migrate_division_lifecycle.py)
- [buddy/models/division_model_registry.py](buddy/models/division_model_registry.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_division_model_registry.py](tests/test_division_model_registry.py)
- [tests/test_dreamco_division_mastery_orchestrator.py](tests/test_dreamco_division_mastery_orchestrator.py)
