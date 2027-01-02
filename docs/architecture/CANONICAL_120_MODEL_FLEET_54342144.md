# 120-Model Fleet Architecture (APR-022)

**Decision ID:** APR-022 (supersedes APR-020 and APR-021)
**Decided:** 2026-12-31 by the project owner: "54 m is for all the models and masterbots"
**Status:** Owner approved. No model is trained. Training is not authorized yet.

The machine-readable record is `config/model-architecture-decision.json`. If this page and that file disagree, the file wins and this page should be fixed.

## What the fleet is

There are 120 independent models:

- 65 MasterBot models, one for each ID in `config/masterbot-65-registry.json`.
- 55 domain models, one for each profile in `config/domain-55-training-registry.json`.

Each model has its own weights, tokenizer, dataset lineage, optimizer state, checkpoints, private holdout, evaluation and model card. A domain model that shares a name with a MasterBot is still a separate model. Shared or frozen backbones, and adapter-only models (LoRA, QLoRA), do not count as one of the 120.

## One shape for all 120

| Setting | Value |
|---|---:|
| Vocabulary | 32,000 |
| Hidden size | 512 |
| Layers | 12 |
| Attention heads | 8 (8 key/value heads) |
| Head size | 64 |
| SwiGLU feed-forward size | 1,376 |
| RMSNorm vectors per layer | 2, plus a final norm |
| Embeddings | tied input and output |
| Positions | rotary, no learned parameters |
| Biases | none |
| Context length | 1,024 |

Parameter count:

```
vocab*hidden + layers*(4*hidden^2 + 3*hidden*ffn + 2*hidden) + hidden
= 32,000*512 + 12*(4*512^2 + 3*512*1,376 + 2*512) + 512
= 16,384,000 + 12*3,163,136 + 512
= 54,342,144
```

`buddy/models/architecture_contract.py` checks this formula. A run must also count the real tensors of the built model and get exactly 54,342,144; no tolerance is allowed.

## Tokenizer

Each model fits its own byte-level BPE tokenizer on its own training split only: 12 special tokens, 256 byte tokens and 31,732 learned merges, for 32,000 tokens in total. The checkpoint verifiers (`tools/verify_model_fleet_120_checkpoints.py`, `tools/verify_45m_checkpoints.py`) reject any other size.

## What is still blocked

Settling the shape does not start training. Before any optimizer step, each model still needs:

1. Rights-cleared training data listed in `data/training/source_registry.json` (it lists none today).
2. A private holdout that is never used for training.
3. Approved compute and a signed run ticket.
4. The owner turning `training_execution_allowed` on in the decision file.

Until then `require_resolved_architecture()` refuses to run the optimizer, and the recipes say `OWNER_APPROVED_ARCHITECTURE_TRAINING_NOT_AUTHORIZED`.

## History

- APR-019: 65 models at 45,000,000. Superseded.
- APR-020: 120 models at 45,038,208 (vocab 512, hidden 384, 19 layers, FFN 1,536). Superseded; see [the old page](CANONICAL_120_MODEL_FLEET_45038208.md).
- APR-021: 54,342,144 for the 65 MasterBots only, with domain models on a separate tokenizer. Superseded.
- APR-022: 54,342,144 for all 120 models with one tokenizer size. Current.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/learning/model_architecture_preflight.py](buddy/learning/model_architecture_preflight.py)
- [buddy/models/unified_model_fleet.py](buddy/models/unified_model_fleet.py)
- [tools/build_division_model_fleet.py](tools/build_division_model_fleet.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_model_architecture_preflight.py](tests/test_buddy_model_architecture_preflight.py)
- [tests/test_unified_model_fleet.py](tests/test_unified_model_fleet.py)
