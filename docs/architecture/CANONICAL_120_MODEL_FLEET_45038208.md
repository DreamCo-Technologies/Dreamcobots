> **Superseded on 2026-12-31 by APR-022.** The current design is in [CANONICAL_120_MODEL_FLEET_54342144.md](CANONICAL_120_MODEL_FLEET_54342144.md). This page is kept as history only.

# Legacy APR-020 Proposal — 120-Target Fleet Architecture Conflict

**Decision ID:** APR-020  
**Approved:** 2026-12-07 by the DreamCo project owner in this conversation  
**Status:** LEGACY NONCANONICAL 45M PROPOSAL; SUPERSEDED BY LATER USER-SPECIFIED TOPOLOGY; TRAINING BLOCKED

## 1. Binding fleet target

DreamCo's fleet still contains **120 independent model identities** (65 MasterBots + 55 domain models), and the registered parameter target remains **45,038,208**. The architecture that once accompanied APR-020 is now retained only as a historical test fixture; it is not the canonical MasterBot topology and is not production-training eligible.

- **65 MasterBot models** — one independently trainable model for every stable ID in `config/masterbot-65-registry.json`.
- **55 domain-specialist models** — one independently trainable model for every domain profile in `shared/division-production-contract.ts` (excluding non-domain utility objects).

The 55 domain profiles are not merely curriculum labels or routing aliases. Each gets its own complete model identity, full trainable weights, tokenizer artifact, dataset/split lineage, training run, checkpoint lineage, independent evaluation, model card and release identity—equivalent to the requirements applied to each MasterBot.

Where a domain profile maps to a same-named or collaborator MasterBot, the two model identities remain distinct and independently trained. The approved crosswalk defines collaboration and routing relationships only; it does not merge models, datasets, weights, checkpoints or training histories.

## 2. Parameter target and architecture blueprint

The per-model target is **45,038,208**, not 45,000,000. The legacy APR-020 decoder-only test-fixture configuration is:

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

the configuration evaluates to exactly **45,038,208 parameters**. The instantiated model and serialized checkpoint must independently confirm this exact count; a formula or metadata label alone is insufficient.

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

The project owner explicitly corrected the previous target in this conversation: “45,038,208 is a better target” and clarified that “The 55 domain names should be training like the masterbots.” This supersedes APR-019's 65-model / 45,000,000-parameter decision. Approval is conversational provenance, not a cryptographic signature.


## Biomedical category extension

DreamHealth (domain division 48) and DreamScience (domain division 47) remain independent 45,038,208-parameter domain model targets already included in the 55-domain/120-model fleet. DreamBiotech (domain division 23) is recorded as a 45M specialist category under the DreamScience collaboration, not as an additional independent full-weight model; this preserves the 120-model count. Its category is not trained, and no model weights or production readiness are claimed.


## 7. Conflicting architecture request — training blocked pending owner resolution

The historical APR-020 proposal used vocabulary 512, hidden size 384, 19 layers, 8 heads, and intermediate size 1,536. Its declared formula evaluates to exactly 45,038,208, but this shape is now classified as a legacy noncanonical test fixture.

The user-specified canonical MasterBot topology is vocabulary 32,000, hidden size 512, 12 layers, 8 heads, and intermediate size 1,376, while the registered parameter target remains 45,038,208. Under the same tied-embedding, bias-free formula, that topology evaluates to 54,342,144 parameters, a difference of 9,303,936. The requirements cannot both be true.

The machine-readable decision file `config/model-architecture-decision.json` records both alternatives. Until the owner explicitly resolves the target topology and parameter count, canonical 120-target optimizer execution is blocked. Recipe inspection and non-mutating preflight remain available. No topology is silently changed and no training claim is made.

The formula counts above are derived architecture counts, not measured runtime tensor counts. The decision record currently sets runtime evidence to `NOT_MEASURED_NO_VERIFIED_MODEL_INSTANCE` with no checkpoint SHA or evidence reference. The existing scratch trainer measures `sum(parameter.numel() for parameter in model.parameters())` and validates it against the recipe target before optimizer steps; that runtime receipt still needs to be captured from an authorized, exact-revision training run after the architecture decision is resolved.

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
