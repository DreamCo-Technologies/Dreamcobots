# 65 Independent DreamCo 45M Division Models

## Target

The canonical `config/masterbot-65-registry.json` is the source of truth. The generator creates exactly one uniquely identified scratch-model recipe for each of its 65 divisions. Every recipe targets a full, independently initialized 45-million-parameter decoder-only model. Shared training code is allowed; shared trainable model weights are not.

The generated recipes use the v2 contract so they cannot accidentally be passed to the existing v1 Transformers-based trainer. Each model has its own model ID, division ID, tokenizer destination, dataset manifest path, artifact directory, seed, and checkpoint identity.

## Offline requirement

The intended training runtime is native PyTorch on supported Linux hardware or Apple MLX / verified PyTorch MPS on Apple Silicon. Hugging Face Hub, Transformers, Tokenizers, Datasets, TRL, and PEFT are prohibited runtime dependencies. Hugging Face may be used only as an optional export destination after local training and release review.

All dependencies, authorized datasets, tokenizer artifacts, and run tickets must be staged before training. Optimizer execution must occur with network access denied and produce evidence that the isolation was active.

## Important current boundary

This PR creates policy and reproducible recipes only. It does not implement the native runtime, authorize datasets, provision runners, issue 65 run tickets, train weights, evaluate private holdouts, or certify models. Generated recipe status remains `BLOCKED_UNTIL_NATIVE_RUNTIME_AND_LANE_AUTHORIZATION`.

A 65-model claim is permitted only after 65 independent checkpoint manifests prove their exact parameter counts, distinct weight hashes, division-specific dataset lineage, optimizer updates, and independent holdout results.
