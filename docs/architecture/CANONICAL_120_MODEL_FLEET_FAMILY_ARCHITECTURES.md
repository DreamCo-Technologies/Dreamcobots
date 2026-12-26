# Canonical 120 Model Fleet: Family-Specific Architecture Specifications

**Status:** MasterBot architecture owner-approved; training not authorized or evidenced.  
**Decision:** APR-021  
**Repository:** DreamCo-Technologies/Dreamcobots

## Scope and fleet identity

The canonical fleet contains exactly **120 independent model targets**:

- **65 MasterBots** — each has its own model identity, tokenizer, initialization, full weights, training receipts, and evaluation evidence.
- **55 Domain Models** — separately registered and independently specified. They do not inherit the MasterBot architecture by implication.

A shared trainable backbone or adapter-only derivative does not count as an independent target.

## 65 MasterBots: approved APR-021 architecture

The owner-approved MasterBot architecture is **54,342,144 parameters**:

| Dimension | Approved value |
|---|---:|
| Vocabulary | 32,000 |
| Hidden size | 512 |
| Transformer layers | 12 |
| Attention heads | 8 |
| Key/value heads | 8 |
| Feed-forward intermediate size | 1,376 |
| Normalization | RMSNorm |
| Norm vectors per layer | 2 |
| Input/output embeddings | Tied |
| Attention and MLP biases | Disabled |
| Positional encoding | Parameter-free rotary |
| Activation | SiLU |
| Sequence length | 1,024 |

The approved count follows the repository's declared formula:

`vocab_size × hidden_size + layers × (4 × hidden_size² + 3 × hidden_size × intermediate_size + 2 × hidden_size) + hidden_size`

For APR-021 this evaluates to **54,342,144**. This is a formula-derived architecture count, not a measured runtime tensor count.

The source of truth is `config/model-architecture-decision.json`. The fleet registry records the same value for all 65 MasterBot rows.

## 55 Domain Models: separate specification boundary

The 55 Domain Models remain separately registered with a **45,038,208 parameter target** in `config/domain-55-training-registry.json` and `config/model-fleet-120-registry.json`.

APR-021 explicitly applies to the 65 MasterBots only. It does not approve a Domain Model topology. The historical 45,038,208 architecture object is retained only as a noncanonical legacy/test fixture; it must not be presented as the approved MasterBot architecture or as an approved Domain Model topology.

Domain Model training remains blocked until its own architecture specification is approved and its per-model training prerequisites are satisfied.

## Training and evidence truth

Architecture approval is not training authorization.

- `training_execution_allowed` remains `false`.
- No model is marked trained by this architecture decision.
- No formula-derived parameter count is presented as a measured runtime tensor count.
- No weights, tokenizer artifacts, loss curves, gradient receipts, holdout results, or checkpoint hashes are fabricated.
- Model readiness remains `SPECIFIED_NOT_TRAINED`; planned artifact paths remain `PLANNED_PATHS_NOT_CREATED` until real artifacts exist.
- Training requires rights-cleared per-model data, private holdouts, approved compute, a signed run ticket, a verified worker, and independent evaluation.

## Required registry invariants

1. The fleet has exactly 65 MasterBot rows and 55 Domain Model rows.
2. Every model ID and artifact root is unique.
3. Every MasterBot row targets exactly 54,342,144 parameters under APR-021.
4. Every Domain Model row retains its separate 45,038,208 target; this does not approve its topology.
5. No model is marked trained without actual checkpoint, tokenizer, training, and holdout evidence.
6. Family-specific recipes and validators must never apply one family's architecture or tokenizer to the other family.

