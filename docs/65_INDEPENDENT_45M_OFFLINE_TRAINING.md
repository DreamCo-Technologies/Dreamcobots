# 65 Independent DreamCo 45M MasterBot Models

## Target

The canonical `config/masterbot-65-registry.json` is the source of truth. The generator creates exactly one uniquely identified scratch-model recipe for each of its 65 MasterBot IDs. Every recipe targets a full, independently initialized 45-million-parameter decoder-only model. Shared training code is allowed; shared trainable model weights are not.

The generated recipes use the v2 contract, which routes scratch training to the native local PyTorch worker and rejects legacy v1 scratch recipes. Each model has its own MasterBot ID, model ID, domain/collaborator mapping where applicable, tokenizer destination, explicit division scope within the signed authorization manifest, artifact directory, seed, and checkpoint identity.

## Exact 45,038,208-parameter architecture contract

The canonical recipe policy specifies a bias-free decoder with tied embeddings, parameter-free rotary positions, RMSNorm, hidden size 384, 19 layers, 8 attention heads (48 dimensions per head), intermediate size 1,536, and a 512-token native byte-fallback vocabulary (12 structural tokens, 256 byte IDs, and 244 reserved domain-token IDs). Sequence length is 1,024 byte-level tokens. The deterministic architecture formula is:

`vocab_size × hidden_size + layers × (4 × hidden_size² + 3 × hidden_size × intermediate_size + 2 × hidden_size) + hidden_size`

This resolves to exactly 45,038,208 parameters. The recipe generator calculates this value and rejects any policy drift. The byte-fallback tokenizer is deliberately self-contained for offline training; it trades a smaller tokenizer artifact and simple byte coverage for longer sequences than a subword tokenizer. The 1,024-token context therefore must be evaluated in bytes, not assumed to represent 1,024 words. If domain benchmarks show inadequate context efficiency, a separately reviewed subword-tokenizer alternative must recalculate the full parameter budget and pass tokenizer, dataset-rights, and holdout checks. The native worker instantiates the architecture, measures actual tensors, and rejects any mismatch before optimizer steps. Its CI tests verify exactly 45,038,208 parameters. This is implementation/test evidence, not evidence that a division has completed training or produced a trained checkpoint.

## Offline requirement

The currently implemented ticketed worker is Linux-only and requires a verified network-isolated namespace; its protected weight-training workflow also requires the configured CUDA runner. Apple MLX and PyTorch MPS are not enabled training backends yet. The Apple M5 laptop must not be treated as an authorized training runner until a macOS-specific network-isolation adapter, MPS/MLX tests, and checkpoint-resume evidence are implemented. Hugging Face Hub, Transformers, Tokenizers, Datasets, TRL, and PEFT are prohibited runtime dependencies for the native v2 path. Hugging Face may be used only as an optional export destination after local training and release review.

All dependencies, authorized datasets, tokenizer artifacts, and run tickets must be staged before training. Optimizer execution must occur with network access denied and produce evidence that the isolation was active.

## Important current boundary

The native PyTorch runtime and ticketed training entry point are implemented. The policy and recipe generator do not authorize datasets, provision runners, issue 65 run tickets, train weights, evaluate private holdouts, or certify models. Generated recipe status remains `BLOCKED_UNTIL_LANE_DATA_AND_SIGNED_RUN_TICKET` until the exact lane's rights-cleared data and signed approvals exist.

A 65-model claim is permitted only after 65 independent checkpoint manifests prove their exact parameter counts, distinct weight hashes, division-specific dataset lineage, optimizer updates, and independent holdout results.
