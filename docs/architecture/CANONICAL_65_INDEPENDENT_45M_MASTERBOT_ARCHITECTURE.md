> **SUPERSEDED ARCHITECTURE PROPOSAL — NOT CANONICAL OR PRODUCTION-TRAINABLE.** The registered parameter target remains 54,342,144, but the user-specified canonical MasterBot topology (vocabulary 32,000; hidden size 512; 12 layers; 8 heads; FFN 1,376) evaluates to 54,342,144 under the same formula. The 9,303,936 mismatch is unresolved. `config/model-architecture-decision.json` is authoritative and optimizer execution remains blocked. The legacy 32000/512/12/1376/512 APR-020 shape is a test fixture only. Do not use the old topology in this document as a production training recipe.

> **SUPERSEDED BY APR-020 (2026-12-07).** This document records the earlier 65-model / 45,000,000-parameter decision. The current canonical target is 120 independent models—65 MasterBots plus 55 domain-specialist models—each targeting exactly 54,342,144 trainable parameters. See `docs/architecture/CANONICAL_120_MODEL_FLEET_54342144.md`; do not use the historical requirements below for new implementation.

# Canonical Model Architecture Decision — 65 Independent 54M MasterBots

**Decision ID:** APR-019  
**Approved:** 2026-12-07 by the DreamCo project owner in the current ChatGPT conversation  
**Status:** CANONICAL — OWNER APPROVED  
**Applies to:** all 65 registered MasterBot identities in `config/masterbot-65-registry.json`, their training recipes, model artifacts, evaluation, serving, release and product claims

## 1. Binding architecture decision

DreamCo will build **65 independent, fully trainable, 45,000,000-parameter MasterBot models**: one model for each of the 65 canonical MasterBot IDs.

Each MasterBot must own and produce its own complete trainable parameter set. Every model must be independently initialized or independently loaded from a rights-approved compatible initialization and then trained across its complete parameter set. Every model must have its own training run, checkpoint lineage, tokenizer artifact, dataset/split lineage, evaluation record, model card, release manifest and independently addressable model identity.

This decision supersedes the former proposal of one shared 54M backbone plus 65 LoRA adapters as the preferred staged architecture. The shared-backbone/adapter design is not the canonical product or training architecture and **does not count** toward the 65-model deliverable. It may be retained only as a separately labelled research comparison or supplemental experiment.

## 2. Model identity and taxonomy

- Model fleet target: exactly **65 independent MasterBot models**.
- Registry authority: `config/masterbot-65-registry.json`; preserve all existing MasterBot IDs and names.
- The current 55 domain profiles are a separate mapping layer, not the model-count denominator. Preserve the approved crosswalk: 45 primary domain mappings, 10 supplemental collaborator mappings, and 20 shared-platform MasterBots (IDs 46–65).
- Every one of the 65 MasterBot identities—including each shared-platform MasterBot—gets its own independent 54M full-weight model.
- Shared platform responsibilities do not authorize sharing trainable weights between MasterBots.

## 3. Per-model implementation contract

Each of the 65 models must have:

1. Stable immutable MasterBot/model ID, display name, owner, semantic version and lifecycle state.
2. A native architecture configuration whose instantiated tensor count is **exactly 45,000,000 trainable parameters**. Count actual tensors at initialization and checkpoint load; do not rely only on a formula or label.
3. A complete full-weight tensor set with all parameters eligible for training; no frozen shared backbone and no adapter-only substitute.
4. A distinct tokenizer artifact, vocabulary/configuration and immutable hashes, fitted only from that model's rights-cleared training split. Tokenizer implementation code may be shared; fitted tokenizer state may not be shared for this initial fleet contract.
5. A separate authorized dataset manifest, provenance/rights evidence, train/validation/private-holdout split hashes and contamination/deduplication record.
6. An independent training run with seed, code revision, dependency lock, hardware, budget, optimizer/scheduler configuration, actual steps/loss, logs, checkpoints and resume state or documented non-resumable policy.
7. A unique full-checkpoint digest, independent benchmark and safety/privacy evaluation, model card, license/notice manifest and signed release evidence.
8. An independently addressable inference identity with model/version pinning, authorization scope, telemetry, health checks and rollback target. A shared serving cluster is allowed; shared trainable model weights are not.

Shared orchestration, training code, schedulers, compute pools, storage services, evaluation harnesses, CI, security controls and deployment infrastructure are allowed. They must not collapse model identity, parameter ownership, training lineage or release evidence.

LoRA/QLoRA, prompts, retrieval indexes, routing rules and hosted API aliases may be supplemental tools only. None counts as one of the 65 independent models or replaces any of its full-weight parameters.

## 4. Parameter-count migration and compatibility

Existing artifacts or contracts that declare 54,342,144 parameters are not silently grandfathered as compliant with the exact 45,000,000 target. Inventory them, mark their architecture version and status accurately, and create a tested migration/rebuild plan. Do not rewrite historical evidence or relabel an old checkpoint. The canonical acceptance gate must compare the actual instantiated and serialized tensor counts to 45,000,000 with zero tolerance.

## 5. Training, rights, cost and release gates

This architecture decision does not itself authorize a training run, grant data rights, provision compute or approve paid usage. Each model remains blocked until its own data rights, owner authorization, compute budget, runner, holdout isolation and training ticket are approved. GitHub Actions may orchestrate bounded validation and evidence checks; long-running training must use an explicitly authorized runner and budget.

A model is not trained because a recipe, manifest, registry row, synthetic fixture, test, generated catalog or architecture calculation exists. Training status requires real logs and measured steps/loss plus full-weight checkpoint files and hashes. Evaluation and production release require separate independent evidence and approval.

## 6. Required repository reconciliation

All conflicting plans, contributor instructions, registries, JSON/YAML contracts, generators, validators, workflows, training queues, benchmarks and product descriptions must be reconciled to this decision. Any old shared-backbone/adapter plan must be marked superseded/non-canonical. Any implementation whose measured parameter count is not exactly 45,000,000 must fail the canonical acceptance gate until migrated and verified.

## 7. Approval provenance

The project owner explicitly selected this architecture in the 2026-12-07 conversation: “Set the canonical model architecture to 65 independent, fully trainable 45-million-parameter MasterBot models. Update conflicting plans and implementation contracts accordingly.” This is a recorded conversational approval, not a cryptographic signature.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/learning/model_architecture_preflight.py](buddy/learning/model_architecture_preflight.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_model_architecture_preflight.py](tests/test_buddy_model_architecture_preflight.py)
