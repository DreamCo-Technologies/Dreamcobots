# Canonical 120-model fleet — family-specific architecture contracts

**Decision:** APR-021 (owner-approved MasterBot architecture, 2026-12-21); the 55 Domain Model topology remains unapproved. APR-020 remains historical evidence for the independent 120-model population and a noncanonical test fixture, not the MasterBot specification.

**Scope:** Architecture only. This is not permission for training, compute spending, deployment, dataset use, or a claim of measured runtime parameters or trained weights.

## Family contracts

| Family | Independent model identities | Formula/registered parameter target | Architecture status |
|---|---:|---:|---|
| MasterBot | 65 | 54,342,144 | APR-021 topology owner-approved; runtime/optimizer execution remains blocked pending evidence and authorization |
| Domain Model | 55 | 45,038,208 | Separately registered target; topology and optimizer execution blocked pending separate owner approval |

The approved MasterBot decoder-only transformer uses vocabulary 32,000, hidden width 512, 12 transformer layers, 8 attention heads and 8 key/value heads, and FFN intermediate width 1,376. It assumes tied input/output embeddings, bias-free projections, three-projection SiLU/SwiGLU feed-forward, two RMSNorm vectors per layer, one final RMSNorm vector and parameter-free rotary position encoding.

Under these assumptions, the formula in `config/model-architecture-decision.json` gives:
```text
32000 × 512 + 12 × (4 × 512² + 3 × 512 × 1376 + 2 × 512) + 512
= 54,342,144
```
This is a formula count, not evidence of an instantiated model or checkpoint. The legacy APR-020 512-token, 384-hidden, 19-layer recipe remains a noncanonical test fixture. A 512-token Domain Model recipe candidate is not approval of a Domain Model topology; never accidentally apply it to MasterBots.

## Source of truth and evidence gates

- [Owner architecture decision](../../config/model-architecture-decision.json) and [independent fleet registry](../../config/model-fleet-120-registry.json).
- [MasterBot local/offline policy](../../config/masterbot-65-offline-policy.json) and [separate Domain Model training policy](../../config/division-model-training-policy.json).
- [Historical APR-020 fixture and decision chronology](CANONICAL_120_MODEL_FLEET_45038208.md).
- [Contributor readiness contract](../PRODUCTION_READY_DEFINITION_AND_CONTRIBUTOR_CONTRACT.md) and [owner approval register](../CONVERSATION_APPROVAL_REGISTER.md).

Maintain 120 separate model IDs, initializations, weights, tokenizer artifacts, dataset and split lineage, optimizer state, checkpoints, holdouts, evaluations and release identities. Shared infrastructure is permissible; shared trainable weights or adapter-only substitutes are not. Training remains disabled until rights-cleared corpus/splits, isolated private holdout, runtime parameter measurement, approved compute and signed per-model run tickets are in place. A model factory, tokenizer, recipe, formula, test fixture, or green static gate alone is not training evidence. Actual positive optimizer steps, changed tensors, reloadable full-weight checkpoint digests and independent evaluations are required before any training or production claim. Domain Models additionally require their own architecture approval. Preserve prior decisions and historical evidence.

The MasterBot approval source is the owner's explicit conversation decision dated 2026-12-21, as recorded in the architecture decision registry. It does not imply approval of other model architectures.
