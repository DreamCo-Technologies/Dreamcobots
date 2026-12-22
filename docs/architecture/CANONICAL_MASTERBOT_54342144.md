# Canonical MasterBot Architecture — 54,342,144 Parameters

**Decision:** APR-021  
**Scope:** 65 independent MasterBots only  
**Status:** Owner-approved specification; not trained; runtime parameter count not measured  
**Domain models:** 55 separate targets, independently registered at 45,038,208 parameters. Their architecture approval remains a separate gate.

## Approved MasterBot topology

| Parameter | Value |
|---|---:|
| Vocabulary size | 32,000 |
| Hidden size | 512 |
| Transformer layers | 12 |
| Attention heads | 8 |
| Key/value heads | 8 |
| SwiGLU intermediate size | 1,376 |
| RMSNorm vectors per layer | 2 |
| Input/output embeddings | Tied |
| Attention and MLP biases | Disabled |
| Normalization | RMSNorm |
| Positional encoding | Parameter-free RoPE |

The declared tied-embedding, bias-free formula evaluates to exactly **54,342,144 parameters**. This is a formula-derived target, not a measured runtime tensor count.

## Fleet identity

- 65 MasterBots remain 65 distinct model identities.
- 55 domain-specialist models remain 55 distinct identities.
- Total: **120 independent full-weight training targets**.
- No shared trainable weights, shared optimizer state, shared checkpoint identity, or adapter-only substitution qualifies as an independent target.
- MasterBot model IDs use the approved 54,342,144 target suffix. Domain model IDs and their separate 45,038,208 target remain unchanged.

## Training and evidence boundary

Owner approval of the MasterBot architecture does not authorize optimizer steps or paid compute. Every target remains `SPECIFIED_NOT_TRAINED` until it has its own rights-cleared data manifest, signed run ticket, tokenizer, measured loss and gradients, checkpoint, pre/post weight hashes, private holdout evaluation, and release evidence.

Planned artifact paths are not artifacts. A generated recipe is not a training run. A formula count is not a measured tensor count. CI success is not model training.

## Domain model boundary

The 55 domain models remain separately registered and independently specified at 45,038,208 parameters. Their topology is not approved by APR-021, which applies only to the 65 MasterBots. They remain training-blocked until a domain architecture decision and per-model authorization are recorded.

## Required migration

The registry and recipe generator must use per-target parameter counts:
- MasterBots: 54,342,144.
- Domain models: 45,038,208.

All generated catalog and recipe outputs must be regenerated from those source registries. Any test or validator that assumes one shared parameter target across all 120 models must be updated to validate the two independent groups separately.
## Verification and execution boundary

The architecture contract independently recalculates the declared formula and rejects a mismatched target. The legacy 45,038,208 fixture remains noncanonical. The current branch's test suite covers the owner-approved topology, geometry rejection, grouped-query formula rejection, and the fail-closed training authorization boundary. This documentation and the formula tests do not establish a measured runtime tensor count, trained weights, or an authorized optimizer run.
