# Legacy APR-020 Proposal — 120-Target Fleet Architecture Conflict

**Decision ID:** APR-020  
**Approved:** 2026-12-07 by the DreamCo project owner in this conversation  
**Status:** LEGACY NONCANONICAL 45M PROPOSAL; SUPERSEDED BY LATER USER-SPECIFIED TOPOLOGY; TRAINING BLOCKED

## 1. Historical proposal and current architecture boundary

DreamCo's fleet contains **120 independent model identities** (65 MasterBots + 55 domain models). This historical APR-020 proposal is retained only as a formula/test fixture. APR-021 supersedes it for the 65 MasterBots, whose approved formula target is **54,342,144**. The 55 domain models remain separate full-weight identities with a separately registered **45,038,208** target, but their topology still requires an independent domain-architecture decision. This document does not authorize training or establish runtime parameter-count evidence.

- **65 MasterBot models** — one independently trainable model for every stable ID in `config/masterbot-65-registry.json`.
- **55 domain-specialist models** — one independently trainable model for every domain profile in `shared/division-production-contract.ts` (excluding non-domain utility objects).

The 55 domain profiles are not merely curriculum labels or routing aliases. Each gets its own complete model identity, full trainable weights, tokenizer artifact, dataset/split lineage, training run, checkpoint lineage, independent evaluation, model card and release identity—equivalent to the requirements applied to each MasterBot.

Where a domain profile maps to a same-named or collaborator MasterBot, the two model identities remain distinct and independently trained. The approved crosswalk defines collaboration and routing relationships only; it does not merge models, datasets, weights, checkpoints or training histories.

## 2. Parameter target and architecture blueprint

The legacy APR-020 fixture count is **45,038,208**, not 45,000,000. It is not the current MasterBot target and must not be applied fleet-wide. The decoder-only test-fixture configuration is:

| Parameter | Value |
|---|---:|
| Vocabulary size | 512 |
| Hidden size | 384 |
| Transformer layers | 19 |
| Attention heads | 8 |
| Head dimension | 48 |
| SwiGLU intermediate size | 1,536 |
| RMSNorm vectors per layer | 2 |
| Tied token embeddings / LM head | Yes |
| Attention and MLP biases | No |
| Positional encoding | Parameter-free RoPE |
| Context window | 1,024 tokens |

Under the declared tied-embedding, bias-free decoder formula:

`vocab × hidden + layers × (4 × hidden² + 3 × hidden × intermediate + 2 × hidden) + hidden`

the fixture configuration evaluates to exactly **45,038,208 parameters**. This arithmetic result is retained for historical test coverage only; it is not a runtime model measurement or a production checkpoint requirement.

**Historical fixture boundary:** this 512/384/19/1536/512 configuration is retained solely to test formula arithmetic and native model tensor construction. It is marked noncanonical, test-fixture-only and not production eligible. The production loader rejects it unless an explicit test-only flag is passed.

## 3. Independent identity and artifact contract

Every one of the 120 models must have:
1. Stable immutable model ID, owner/scope, semantic version and lifecycle state.
2. Its own complete full-weight tensor set; every parameter is eligible for training.
3. Its own tokenizer snapshot, vocabulary/configuration and immutable hashes.
4. Its own rights-cleared dataset manifest, provenance, license/terms evidence, train/validation/private-holdout split hashes, deduplication and contamination record.
5. Its own training run ID, seed, code revision, dependency lock, hardware, budget, optimizer/scheduler configuration, actual steps/loss, logs and resume state.
6. Its own full-weight checkpoint lineage, SHA-256 digest, independent benchmark and safety/privacy evaluation.
7. Its own model card, license/notice manifest, release record and independently addressable inference identity.

Shared orchestration, training code, schedulers, compute pools, storage, CI, evaluation harnesses, security controls and serving clusters are allowed. **Shared trainable weights, adapter-only substitutes, shared optimizer state and shared checkpoint identities are not.** LoRA/QLoRA, prompts, retrieval and routing may be supplemental only.

## 4. Domain and MasterBot taxonomy

Preserve the exact 65 MasterBot IDs/names and 55 domain-profile names. Preserve the owner-approved mapping: 45 primary domain mappings, 10 supplemental collaborator mappings, and 20 shared-platform MasterBots (IDs 46–65). There are zero unresolved domain mappings and zero unresolved MasterBot role mappings in the approved crosswalk. Ten supplemental domains intentionally do not acquire a new primary MasterBot ID; they still each receive their own independent domain-specialist model.

The 20 shared-platform MasterBots also each receive a separate full-weight model. Their shared-platform scope does not authorize shared weights.

## 5. Training, rights, compute and release gates

This architecture approval does not grant data rights, authorize a particular dataset, approve paid compute, or claim any training has occurred. Each of the 120 models remains individually blocked until its own data manifest, rights review, compute budget, run ticket, tokenizer, runtime, private holdout and evaluation prerequisites are satisfied.

A model is not trained because a recipe, registry row, course, synthetic fixture, architecture calculation or generated catalog exists. Training evidence requires real optimizer steps, measured loss, full-weight checkpoint files and hash-bound run evidence. Production release requires independent evaluation, security review, integration tests, live verification, owner approval and rollback evidence.

## 6. Approval provenance

Historical note: the project owner previously approved the 45,038,208 proposal on 2026-12-07 and required all 120 identities to remain independently trainable. APR-021 later superseded that parameter target for the 65 MasterBots. The earlier approval remains relevant to independent full-weight identity, not to the current MasterBot topology. Approval is conversational provenance, not a cryptographic signature.


## Biomedical category extension

DreamHealth (domain division 48) and DreamScience (domain division 47) remain independent 45,038,208-parameter domain model targets already included in the 55-domain/120-model fleet. DreamBiotech (domain division 23) is recorded as a 45M specialist category under the DreamScience collaboration, not as an additional independent full-weight model; this preserves the 120-model count. Its category is not trained, and no model weights or production readiness are claimed.


## 7. Supersession by APR-021

APR-021 in `config/model-architecture-decision.json` records the owner's explicit 2026-12-21 approval of the 54,342,144-parameter MasterBot topology. The approval applies to the 65 independent MasterBots only and supersedes the former 45,038,208 MasterBot target.

The 55 domain models remain separately registered at 45,038,208 parameters. APR-021 does not approve their topology, so their training remains blocked pending a separate domain-architecture decision.

The fleet registry now records per-class targets instead of claiming one shared parameter count across all 120 models:
- 65 MasterBots: 54,342,144.
- 55 domain models: 45,038,208.

The formula-derived MasterBot count is not a measured runtime tensor count. The architecture decision explicitly keeps runtime measurement false and training authorization false. All 120 models remain `SPECIFIED_NOT_TRAINED` until each has independent rights-cleared data, authorization, actual optimizer evidence, hash-bound checkpoints and evaluation receipts.


## 8. Generated division profile scope

The generated `config/divisions/*.json` profiles represent the domain-division population. Their 45,038,208 parameter target and 512-token tokenizer candidate are sourced from the 55-Domain-Model policy in `config/division-model-training-policy.json`; they are not MasterBot architecture authority. `tools/build_division_superbot_manifests.py` propagates that domain-only scope into the generated profiles. The 65 MasterBots must use APR-021 from `config/model-architecture-decision.json` (54,342,144 formula parameters and 32,000-token vocabulary). Never infer that the domain profile's 45M/512 configuration applies to a MasterBot.
