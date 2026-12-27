# 65 Independent DreamCo APR-021 54.342M MasterBot Models

> **SUPERSEDED ARCHITECTURE PROPOSAL — NOT CANONICAL OR PRODUCTION-TRAINABLE.** APR-021 is now the approved canonical MasterBot architecture: vocabulary 32,000; hidden size 512; 12 layers; 8 heads; FFN 1,376; exactly 54,342,144 parameters. The separate 55 domain models retain their 45,038,208 target pending their own architecture approval. `config/model-architecture-decision.json` is authoritative and optimizer execution remains blocked. The legacy 512/384/19/1536/512 APR-020 shape is a test fixture only. Do not use the old topology in this document as a production training recipe.


## Target

The canonical `config/masterbot-65-registry.json` is the source of truth. The generator creates exactly one uniquely identified scratch-model recipe for each of its 65 MasterBot IDs. Every recipe targets a full, independently initialized 54,342,144-parameter decoder-only model. Shared training code is allowed; shared trainable model weights are not.

The generated recipes use the v3 contract, which routes scratch training to the native local PyTorch worker and requires a train-split corpus-learned tokenizer. Each model has its own MasterBot ID, model ID, domain/collaborator mapping where applicable, tokenizer destination, explicit division scope within the signed authorization manifest, artifact directory, seed, and checkpoint identity.

## APR-021 exact 54,342,144-parameter architecture contract

The canonical recipe policy specifies a bias-free decoder with tied embeddings, parameter-free rotary positions, RMSNorm, hidden size 512, 12 layers, 8 attention heads (64 dimensions per head), intermediate size 1,376, and a 32,000-token native byte-level BPE vocabulary (12 structural tokens, 256 immutable UTF-8 byte IDs, and 31,732 corpus-learned BPE merge IDs). The tokenizer is fitted only on the division's rights-cleared train split; validation and private holdout records are excluded from fitting, and the completed artifact is evaluated on the private holdout without updating its vocabulary. Sequence length is 1,024 learned byte-BPE tokens. The deterministic architecture formula is:

`vocab_size × hidden_size + layers × (4 × hidden_size² + 3 × hidden_size × intermediate_size + 2 × hidden_size) + hidden_size`

This resolves to exactly 54,342,144 parameters. The recipe generator calculates this value and rejects any policy drift. The native byte-level BPE tokenizer remains self-contained and offline: byte IDs guarantee complete UTF-8 fallback, while 31,732 deterministic merge entries are learned from the authorized train split to improve domain-token efficiency. The vocabulary stays fixed at 32,000, so the model's parameter target does not change. The tokenizer manifest records train-corpus provenance, learned merge IDs, tokenizer SHA-256, the signed byte-budget, and independent holdout tokenization metrics. A fixed-byte v2 artifact remains readable for backward compatibility, but new Foundry preparation runs must produce the corpus-trained v3 artifact before token packing or weight training. The native worker instantiates the architecture, measures actual tensors, and rejects any mismatch before optimizer steps. Its CI tests verify exactly 54,342,144 parameters. This is implementation/test evidence, not evidence that a division has completed training or produced a trained checkpoint.

## Offline requirement

The currently implemented ticketed worker is Linux-only and requires a verified network-isolated namespace; its protected weight-training workflow also requires the configured CUDA runner. Apple MLX and PyTorch MPS are not enabled training backends yet. The Apple M5 laptop must not be treated as an authorized training runner until a macOS-specific network-isolation adapter, MPS/MLX tests, and checkpoint-resume evidence are implemented. Hugging Face Hub, Transformers, Tokenizers, Datasets, TRL, and PEFT are prohibited runtime dependencies for the native v2 path. Hugging Face may be used only as an optional export destination after local training and release review.

All dependencies, authorized datasets, tokenizer artifacts, and run tickets must be staged before training. Optimizer execution must occur with network access denied and produce evidence that the isolation was active.

## Important current boundary

The native PyTorch runtime and ticketed training entry point are implemented. The policy and recipe generator do not authorize datasets, provision runners, issue 65 run tickets, train weights, evaluate private holdouts, or certify models. Generated recipe status remains `BLOCKED_UNTIL_LANE_DATA_AND_SIGNED_RUN_TICKET` until the exact lane's rights-cleared data and signed approvals exist.

A 65-model claim is permitted only after 65 independent checkpoint manifests prove their exact parameter counts, distinct weight hashes, division-specific dataset lineage, optimizer updates, and independent holdout results.
