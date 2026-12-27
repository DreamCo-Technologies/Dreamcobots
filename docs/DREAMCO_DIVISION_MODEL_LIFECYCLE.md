# DreamCo division model lifecycle

> **Architecture status (APR-021, 2026-12-21):** The 65 MasterBots use the owner-approved topology of vocabulary 32,000, hidden size 512, 12 layers, 8 heads, and FFN 1,376, yielding 54,342,144 formula parameters. The 55 Domain Models remain separate full-weight identities with a 45,038,208 target, but their topology is not approved and training remains blocked pending a separate domain-architecture decision. APR-020's 45,038,208-parameter 512-token shape is a legacy test fixture only. No model is claimed trained and no training execution is authorized.


## Canonical requirement

The canonical fleet comprises 120 independent targets: 65 MasterBots at the APR-021 **54,342,144-parameter** topology and 55 Domain Models with a separate **45,038,208-parameter target** pending their own topology approval. Every identity must own its own weights, tokenizer artifact, dataset lineage, optimizer/run lineage, checkpoint, benchmark record, model card, and release evidence.

x=>x.replace("every division must update and save all 45M parameters independently.","every model must update and save all parameters in its approved family-specific topology independently.")

A LoRA/QLoRA adapter, prompt, retrieval index, API alias, routing rule, or frozen shared backbone is not an independent division model. Adapters may be used for supplemental experiments only and never count toward the 65-model deliverable.

## Native architecture and tokenizer

The canonical MasterBot architecture is APR-021 in `config/model-architecture-decision.json`: vocabulary 32,000, hidden size 512, 12 layers, 8 heads, and FFN 1,376, with 54,342,144 formula parameters. `buddy/models/native_45m.py` and its 512-token/45,038,208-parameter shape are legacy APR-020 test fixtures only; they are not the MasterBot architecture and are not an approved Domain Model topology. Domain-model training remains blocked until a separate topology decision. Each model identity must own and hash its own tokenizer artifact.

The native trainer and ticketed execution paths are implementation artifacts only. MasterBot execution must instantiate the exact APR-021 topology; the legacy 45M fixture cannot satisfy that contract. Domain-model execution remains blocked until its own topology is approved. Signed dataset evidence, a signed per-model run ticket, explicit weight-update authorization, and isolated execution are required. No existing code path proves a completed training run or successful evaluation.

## Training prerequisites

A qualifying training job requires all of the following:

1. Canonical division ownership and an approved domain/data scope.
2. A versioned Dataset Hub card with verified item-level training rights, privacy review, content hash, and train/validation split hashes.
3. A separate evaluation-only private holdout with its own rights and hash evidence; the training worker must never receive the holdout path or contents.
4. A pinned architecture/configuration, division-owned tokenizer artifact, reproducible seed, and tested commit.
5. Explicit compute approval and an isolated network-restricted runner.
6. An executor that measures the instantiated tensor count against the approved family-specific target (54,342,144 for MasterBots; 45,038,208 for Domain Models only after topology approval), verifies every parameter is trainable, records actual optimizer updates, and saves resumable full-weight checkpoints.

No 45M Domain Model scratch recipe is eligible until a separate domain-architecture decision approves its topology. MasterBot training must use APR-021 exactly; APR-020 remains a legacy test fixture and is not a qualifying MasterBot recipe. Optimizer execution remains blocked until every per-model authorization gate passes.

## Scheduling semantics

The five-minute planner and six-hour fleet sweep are readiness/preflight cycles. They do not authorize unconditional training or imply that any model was trained. A training job runs only after its data, rights, model, compute, and sandbox requirements are satisfied.

## Evidence and promotion

A division remains blocked until its own checkpoint hashes, measured parameter count, training run, tokenizer hash, dataset lineage, benchmark scores, independent private-holdout result, safety/regression evidence, serving health, rollback test, license review, and independent approval are joined by the release gate. A successful unit test, schedule tick, architecture blueprint, or empty manifest is not a trained model.

## Resource bundles and reverse engineering

Each division references its own resource-readiness bundle. Required services include an isolated dataset catalog, encrypted/versioned object storage and tested backup/restore, rights-cleared ingestion, teacher registry, resource router, isolated training sandbox, benchmark/holdout services, safety/regression suite, serving runtime, and evidence ledger. Resource status remains unprovisioned until live health evidence exists.

Reverse engineering is contract-first and sandbox-only: inspect authorized public interfaces and documentation, extract API/schema behavior, build reproducible fixtures, test failure modes, and record benchmark evidence. Credential/access-control bypass, private-data exfiltration, copying proprietary weights/code, and license circumvention are prohibited.

## Current truth

All 65 model identities remain planned until real division-specific training and release evidence exists. No division is production-ready merely because its registry, recipe, tokenizer, trainer, or architecture tests pass.
