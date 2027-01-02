# DreamCo independent division model lifecycle

> **SUPERSEDED ARCHITECTURE PROPOSAL — NOT CANONICAL OR PRODUCTION-TRAINABLE.** The registered parameter target remains 54,342,144, but the user-specified canonical MasterBot topology (vocabulary 32,000; hidden size 512; 12 layers; 8 heads; FFN 1,376) evaluates to 54,342,144 under the same formula. The 9,303,936 mismatch is unresolved. `config/model-architecture-decision.json` is authoritative and optimizer execution remains blocked. The legacy 32000/512/12/1376/512 APR-020 shape is a test fixture only. Do not use the old topology in this document as a production training recipe.


## Product requirement

The canonical \`config/masterbot-65-registry.json\` defines 65 independently owned specialist-model lanes: 45 domain divisions and 20 shared platform MasterBots. Every model must produce its own complete, independently trainable **54,342,144-parameter full-weight model**. A prompt, retrieval index, routing rule, hosted API alias, shared frozen backbone, or adapter-only artifact does not satisfy this requirement.

Shared orchestration, source code, hardware pools, evaluation harnesses, and approved initialization sources may be reused. Every division must nevertheless train and retain its own complete parameter tensors, checkpoint lineage, optimizer state or documented non-resumable policy, dataset lineage, tokenizer artifact, benchmarks, and release record. If a common initialization is used, all 54M parameters must be trainable during the independent division run and the resulting checkpoint must be independently loadable and trainable.

## Architecture and tokenizer contract

The reference native decoder is defined in \`buddy/models/native_45m.py\`:

- 54,342,144 parameters exactly, measured from the instantiated PyTorch module graph.
- Hidden size 384, 19 decoder layers, 8 attention heads, 48 dimensions per head, SwiGLU intermediate size 1,536, and vocabulary size 512.
- Bias-free Q/K/V/O and SwiGLU projections, pre-norm RMSNorm, parameter-free rotary positions, and tied token embedding/output projection.
- A 512-token native byte-fallback vocabulary: 12 structural tokens, 256 UTF-8 byte IDs, and 244 reserved domain-token IDs.
- A division-owned tokenizer file and checkpoint snapshot for each lane. The tokenizer implementation may be shared as code; stored artifacts and dataset lineage remain lane-specific.
- No separate adapter-only model qualifies as an independent 54M model.

The Foundry contract tests instantiate the reference architecture and measure exactly 54,342,144 parameters. The native worker uses the v2 recipe path, signed data manifests, a signed run ticket, and Linux network-namespace isolation before optimizer steps. These implementation and test results do not prove that any division has completed a training run, passed evaluation, or been deployed.

## Current implementation boundary

The native PyTorch scratch trainer, tokenizer, and ticketed execution path already exist. The legacy v1 scratch recipe and its permissive tolerance are not acceptable for the independent 54M program; only the exact v2 contract is eligible. The following remain separate work and evidence gates:

- Immutable division-owned dataset manifests, item-level rights evidence, privacy review, and isolated private holdouts.
- A pinned training recipe, reproducible seed/configuration, optimizer and checkpoint-resume behavior, and compute approval.
- 65 independent, actually executed training runs and checkpoint manifests with distinct hashes and exact measured parameter counts.
- Division-specific general/domain/safety/regression benchmarks and independent private-holdout results.
- Model cards, license and distribution reviews, serving health, rollback tests, and independent release approval.

The existing job planner and evidence validators remain fail-closed. A planned job, blueprint, CI test, or architecture instantiation must never be reported as a trained model.

## Training sequence

1. Resolve and review the division's canonical owner and exact data scope.
2. Verify the division's isolated dataset namespace and least-privilege service identity.
3. Ingest only rights-cleared, privacy-reviewed data assigned to that division.
4. Pin train and validation manifests; keep private evaluation holdouts in a separate data plane inaccessible to the training worker.
5. Generate the division-owned tokenizer artifact and hash it with the model configuration.
6. Obtain explicit compute approval and reserve an isolated, network-restricted training slot.
7. Instantiate the native 54M architecture and measure actual tensor parameters before training; reject any mismatch or frozen parameter.
8. Train all parameters for that division, save reproducible checkpoints, and record the optimizer/update evidence, seed, hardware, duration, memory, tokens, and cost.
9. Evaluate against pre-registered general, domain, safety, privacy, regression, and private holdout suites.
10. Package the model card, rights manifest, immutable hashes, serving configuration, health checks, rollback evidence, and independent reviewer decision.
11. Promote only through a separate explicit release approval; never auto-promote on a passing unit test.

## Lifecycle evidence

| Stage | Minimum evidence |
|---|---|
| Catalogued | Canonical division ID and owner mapping |
| Designed | Architecture/configuration and tokenizer contract |
| Implemented | Native model factory and executable contract tests |
| Repository-tested | Exact commit CI and test evidence |
| Sandbox-tested | Isolated full-weight training and load/resume evidence |
| Integration-tested | Dataset, benchmark, serving, and telemetry integration |
| Live-verified | Real endpoint smoke test and health evidence |
| Production-ready | Independent review, rights, safety, rollback, monitoring, and release approval |

A stage may advance only when its own evidence exists and is bound to the exact division, model version, dataset, checkpoint, and tested commit.

## Current truth

The repository currently has 65 planned model identities. The native architecture factory in this change is an implementation milestone, not a trained release. No division is production-ready merely because the architecture or registry passes tests. Training, datasets, private holdouts, compute approvals, benchmarks, serving endpoints, and release approvals must be evidenced independently for all 65 divisions.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/dreamco_division_mastery_orchestrator.py](tools/dreamco_division_mastery_orchestrator.py)
- [buddy/datasets/migrate_division_lifecycle.py](buddy/datasets/migrate_division_lifecycle.py)
- [buddy/models/division_model_registry.py](buddy/models/division_model_registry.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_division_model_registry.py](tests/test_division_model_registry.py)
- [tests/test_dreamco_division_mastery_orchestrator.py](tests/test_dreamco_division_mastery_orchestrator.py)
