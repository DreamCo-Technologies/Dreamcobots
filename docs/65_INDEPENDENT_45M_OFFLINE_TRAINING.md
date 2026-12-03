# 65 Independent DreamCo 45M Division Models

## Target

The canonical `config/masterbot-65-registry.json` is the source of truth. The generator creates exactly one uniquely identified scratch-model recipe for each of its 65 divisions. Every recipe targets a full, independently initialized 45-million-parameter decoder-only model. Shared training code is allowed; shared trainable model weights are not.

The generated recipes use the v2 contract so they cannot accidentally be passed to the existing v1 Transformers-based trainer. Each model has its own model ID, division ID, tokenizer destination, dataset manifest path, artifact directory, seed, and checkpoint identity.

## Exact 45,000,000-parameter architecture contract

The canonical recipe policy specifies a bias-free decoder with tied embeddings, parameter-free rotary positions, RMSNorm, hidden size 576, 12 layers, 8 attention heads (72 dimensions per head), intermediate size 1,394, and a 268-token native byte-fallback vocabulary (256 byte values plus the reserved special tokens). Sequence length is 1,024 byte-level tokens. The deterministic architecture formula is:

`vocab_size × hidden_size + layers × (4 × hidden_size² + 3 × hidden_size × intermediate_size + 2 × hidden_size) + hidden_size`

This resolves to exactly 45,000,000 parameters. The recipe generator calculates this value and rejects any policy drift. The byte-fallback tokenizer is deliberately self-contained for offline training; it trades a smaller tokenizer artifact and simple byte coverage for longer sequences than a subword tokenizer. The 1,024-token context therefore must be evaluated in bytes, not assumed to represent 1,024 words. If domain benchmarks show inadequate context efficiency, a separately reviewed subword-tokenizer alternative must recalculate the full parameter budget and pass tokenizer, dataset-rights, and holdout checks. This is a formula-level contract only: the native model factory still must instantiate the architecture and independently count actual tensors before training. It is not tensor-measurement evidence or a trained model.

## Offline requirement

The intended training runtime is native PyTorch on supported Linux hardware or Apple MLX / verified PyTorch MPS on Apple Silicon. Hugging Face Hub, Transformers, Tokenizers, Datasets, TRL, and PEFT are prohibited runtime dependencies. Hugging Face may be used only as an optional export destination after local training and release review.

All dependencies, authorized datasets, tokenizer artifacts, and run tickets must be staged before training. Optimizer execution must occur with network access denied and produce evidence that the isolation was active.

## Important current boundary

This PR creates policy and reproducible recipes only. It does not implement the native runtime, authorize datasets, provision runners, issue 65 run tickets, train weights, evaluate private holdouts, or certify models. Generated recipe status remains `BLOCKED_UNTIL_NATIVE_RUNTIME_AND_LANE_AUTHORIZATION`.

A 65-model claim is permitted only after 65 independent checkpoint manifests prove their exact parameter counts, distinct weight hashes, division-specific dataset lineage, optimizer updates, and independent holdout results.
