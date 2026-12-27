# DreamCo independent division model lifecycle

> **Architecture status (APR-021, 2026-12-21):** The 65 MasterBots use the owner-approved topology of vocabulary 32,000, hidden size 512, 12 layers, 8 heads, and FFN 1,376, yielding 54,342,144 formula parameters. The 55 Domain Models remain separate full-weight identities with a 45,038,208 target, but their topology is not approved and training remains blocked pending a separate domain-architecture decision. APR-020's 45,038,208-parameter 512-token shape is a legacy test fixture only. No model is claimed trained and no training execution is authorized.


## Product requirement

The canonical `config/masterbot-65-registry.json` defines 65 independently owned MasterBot lanes: 45 domain-aligned MasterBots and 20 shared-platform MasterBots. Each MasterBot uses APR-021's **54,342,144-parameter** full-weight target. The 55 Domain Models are a separate population with a **45,038,208-parameter target**, but their topology remains unapproved and their training is blocked pending a separate architecture decision. A prompt, retrieval index, routing rule, hosted API alias, shared frozen backbone, or adapter-only artifact does not satisfy either independent-model requirement.

Shared orchestration, source code, hardware pools, and evaluation harnesses may be reused. Every model identity must retain its own parameter tensors, checkpoint lineage, optimizer state or documented non-resumable policy, dataset lineage, tokenizer artifact, benchmarks, and release record. If an approved initialization is used, every parameter in the applicable family-specific topology must be trainable during the independent run and the resulting checkpoint must be independently loadable and trainable.

## Architecture and tokenizer contract

The canonical MasterBot decoder contract is APR-021 in `config/model-architecture-decision.json`: 54,342,144 formula parameters, vocabulary 32,000, hidden size 512, 12 layers, 8 heads, and FFN 1,376. The legacy `buddy/models/native_45m.py` shape (45,038,208 parameters, vocabulary 512, hidden size 384, 19 layers, FFN 1,536) is an APR-020 test fixture only; it is not canonical for MasterBots and is not an approved Domain Model topology. Domain-model training remains blocked pending a separate topology decision. Every model identity requires its own tokenizer file, checkpoint snapshot, and dataset lineage. No adapter-only model qualifies as an independent full-weight target.

APR-021 MasterBot contract tests must instantiate and measure exactly 54,342,144 parameters. Legacy APR-020 tests are retained only as fixture coverage. The native worker's ticketed execution path is not evidence that any model has completed training, passed evaluation, or been deployed.

## Current implementation boundary

Native PyTorch trainer and ticketed execution code exist, but that alone does not establish an approved training recipe. MasterBots must use APR-021 exactly; Domain Models remain blocked until their separate topology is approved. The following remain separate work and evidence gates:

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
7. Instantiate the exact family-specific architecture and measure actual tensor parameters before training; reject any mismatch or frozen parameter. MasterBots use 54,342,144 under APR-021; Domain Models remain blocked pending topology approval.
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
