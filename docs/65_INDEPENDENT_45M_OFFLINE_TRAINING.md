# 65 Independent DreamCo 45M Division Models

## Target

The canonical `config/masterbot-65-registry.json` is the source of truth. The generator creates exactly one uniquely identified scratch-model recipe for each of its 65 divisions. Every recipe targets a full, independently initialized 45-million-parameter decoder-only model. Shared training code is allowed; shared trainable model weights are not.

The generated recipes use the v2 contract and can execute only through the native `local_torch` backend. They cannot be passed to the legacy v1 Transformers-based trainer. Each model has its own model ID, division ID, tokenizer destination, dataset manifest path, artifact directory, seed, and checkpoint identity.

## Exact 45,000,000-parameter architecture contract

The canonical recipe policy specifies a bias-free decoder with tied embeddings, parameter-free rotary positions, RMSNorm, hidden size 576, 12 layers, 8 attention heads (72 dimensions per head), intermediate size 1,394, and a 268-token native byte-fallback vocabulary (256 byte values plus the reserved special tokens). Sequence length is 1,024 byte-level tokens. The deterministic architecture formula is:

`vocab_size × hidden_size + layers × (4 × hidden_size² + 3 × hidden_size × intermediate_size + 2 × hidden_size) + hidden_size`

This resolves to exactly 45,000,000 parameters. The recipe generator calculates this value and rejects any policy drift. The byte-fallback tokenizer is deliberately self-contained for offline training; it trades a smaller tokenizer artifact and simple byte coverage for longer sequences than a subword tokenizer. The 1,024-token context therefore must be evaluated in bytes, not assumed to represent 1,024 words. If domain benchmarks show inadequate context efficiency, a separately reviewed subword-tokenizer alternative must recalculate the full parameter budget and pass tokenizer, dataset-rights, and holdout checks. The recipe generator verifies the parameter formula, and the native scratch-model tests instantiate the model and measure its tensors/trainable parameters. Those are code-contract checks, not a trained checkpoint, real optimizer run, or independent holdout result.

## Offline requirement

The production 65-lane runtime is native PyTorch on a protected Linux GPU worker. The current network-isolation guard rejects macOS, so Apple M5/MPS execution is not certified or enabled; Apple MLX is future-only. Hugging Face Hub, Transformers, Tokenizers, Datasets, TRL, and PEFT are prohibited runtime dependencies for this v2 scratch-training path. Hugging Face may be used only as a separately approved post-training export destination.

The ticketed preparation workflow uses a minimal offline dependency set, generates a division-specific byte tokenizer, and packs signed train/validation shards inside a verified network namespace. The ticketed weight workflow uses a preinstalled CUDA-enabled PyTorch worker, a second verified network namespace, signed run tickets, exact source-commit binding, native full-weight optimization, and isolated private-holdout evaluation.

## Current execution boundary

The native local PyTorch runtime is implemented in `stages/05_model_foundry/local_scratch_trainer.py` and selected by `stages/05_model_foundry/train_weights.py --backend local_torch` for v2 scratch recipes. The ticketed workflows now target the generated 65-lane v2 recipes and enforce Linux network namespaces. This is executable infrastructure, not evidence that a model has trained.

No training run is started by CI or by this PR. The ticketed workflows read the signed Foundry manifest from `$HOME/DreamCo-private-data/authorization_manifest.json` on each protected runner, or from the root configured by the `DREAMCO_AUTHORIZED_DATA_ROOT` repository variable. The manifest and corpus stay outside Git. Every lane needs its own signed, rights-cleared dataset manifest, at least one authorized training-category dataset and one private holdout benchmark dataset, a complete train/validation/private-holdout split, tokenizer and shard tickets, a protected approval reference, a CUDA-enabled self-hosted Linux worker with verified namespace isolation, and independent holdout/benchmark review. The workflow fails before preparation if the private manifest or selected lane's required dataset categories are missing. The current Apple M5 laptop is not a supported training host for this isolated runtime.

The checked-in `config/authorized-training-datasets/manifest.json` currently contains zero dataset records; it is not an authorization for any model-training run. A 65-model claim is permitted only after 65 independent checkpoint manifests prove measured parameter counts, distinct full-weight hashes, division-specific dataset lineage, actual optimizer updates, immutable checkpoint hashes, and independent holdout results. Generated recipe status is `RECIPE_ONLY_AWAITING_SIGNED_LANE_AUTHORIZATION`; it is not a training status.
