# DreamCo Local Model Weights and Hardware-Aware Distribution

## Goal

Let customers run authorized Buddy models on sufficiently capable computers while keeping proprietary weights private and commercially controlled. Git stores manifests and tooling, never large weight binaries or private signing keys.

## Model tiers

These are product targets, not claims that artifacts already exist:
- 45M Edge: low-resource CPU/Apple Silicon/edge use after actual RAM and latency benchmarks.
- 350M Workstation: local workstation tier.
- 1B Sovereign: higher-capability local tier where hardware and runtime benchmarks permit.

The canonical fleet remains 120 independent targets: 65 MasterBots plus 55 separate domain models. A model is downloadable only after its own checkpoint, rights lineage, evaluation, and release approval are verified.

## Artifact storage and release

1. Store immutable model artifacts in private object storage or an access-controlled model registry. Do not commit weights to Git or publish them publicly by default.
2. Store an immutable manifest per artifact with model/target ID, parameter count, architecture, tokenizer/processor revision, base-model identity and license, training dataset lineage, evaluation report, checkpoint SHA-256, format, quantization, minimum RAM/VRAM/storage, runtime support, and release evidence.
3. Generate signed manifests and short-lived download URLs only after entitlement and release approval. Never embed permanent credentials or private URLs in a client app.
4. Provide full precision and quantized variants only when independently validated. Quantized artifacts need their own hashes and benchmarks.
5. Support resumable downloads, integrity verification, disk-space checks, atomic installation, rollback, and explicit user acceptance of model terms.
6. Keep user-specific fine-tunes private to that user/tenant unless they explicitly authorize a separate contribution.
7. Provide offline installation bundles for approved artifacts, with the same signed manifest and hash verification.

## Hardware eligibility

Do not infer compatibility from parameter count alone. Benchmark peak resident memory, KV cache, context length, batch size, runtime overhead, accelerator memory, sustained tokens/second, thermal throttling, and disk footprint on supported hardware.

The client should detect OS, CPU architecture, RAM, disk, accelerator and available VRAM; compare against measured minimum and recommended profiles; show compatible/limited/not-recommended with benchmark basis; require enough temporary extraction space; select only a release-approved quantization/runtime; and refuse installation if manifest signature or SHA-256 verification fails.

Apple Silicon MLX, CPU llama.cpp/Ollama, and supported NVIDIA/AMD backends may be offered as separate tested runtime profiles. Tool support does not change model license obligations.

## Customer-facing metadata

Display purpose, parameter count, modality, context limit, languages, supported runtime, artifact version, quantization, minimum/recommended RAM and VRAM, disk size, measured throughput, evaluation summary, data cutoff, limitations, license/terms, and last verification date.

## Current status

config/model_distribution_registry.json intentionally starts with an empty model list. No downloadable model is advertised until a real artifact and all release evidence exist. The schema is contracts/model_distribution_registry.schema.json. This is a registry contract, not evidence that weights have been trained or stored.
