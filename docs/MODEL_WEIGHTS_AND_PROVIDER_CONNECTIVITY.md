# Model Weights, AI Sources, and Provider Connectivity

Reviewed: 2026-12-11

## Scope

The Buddy Open Model Lab catalogs **23 model artifact and provider sources**, mirrors all **23 connectors** in `config/buddy-model-router.json`, and indexes **29 AI capability areas**. Seven access classes distinguish free public weights, gated weights, paid or entitlement-gated weights, source-only releases, free-quota APIs, metered APIs, and unknown/blocked assets.

This is a maintained discovery registry, not a claim that every model on the internet has been enumerated. The Hugging Face scan queries 21 task families (up to 100 results per task plus a general recent-model query), datasets, and GitHub AI repositories. Other sources are catalogued but remain metadata-only until their source-specific scanners are implemented and tested.

## What "connected" means

A source can be catalogued without having an authenticated account or a working execution adapter. The current status is:

| Resource | Verified state | What remains |
|---|---|---|
| GitHub repository access | Connected for repository metadata and DreamCo repo work | Broader package, org-secret, and billing scopes are not verified |
| Hugging Face public model metadata | Connected through the repository's public metadata scanner | Authenticated sync and gated/private downloads require owner-supplied `HF_TOKEN`; not present in the inspected Actions secret inventory |
| OpenAI | Server adapter implemented in this repository | Runtime API secret is not verified; live provider calls remain unavailable until configured |
| Buddy Native | Local planning/routing contract available | This is not a trained model checkpoint |
| Local open-weight serving | Router contract exists | No verified local server URL or serving adapter; Ollama, llama.cpp, vLLM, and MLX are runtime targets, not proof of a live connection |
| Amazon Bedrock / Ergo | Provider and model are catalogued | Bedrock adapter and AWS identity are not verified; hosted inference is paid |
| Other hosted provider connectors | 23-connector router matrix is catalogued | Providers marked `contract_only` need adapter implementation, credentials, sandbox tests, and live verification |
| ModelScope, Kaggle, NGC, PyTorch Hub, and other artifact sources | Catalogued as official sources | Source-specific scanners and authenticated integrations are not yet verified |

Never display a `contract_only`, `needs_secret`, or `cataloged_not_live_scanned` entry as connected. Never store raw API keys in this catalog or in browser code.

## Model access and licensing rules

- "Open weights" does not automatically mean OSI open-source, unrestricted commercial use, or permission to redistribute.
- Check the exact model revision, publisher, model card, license text, acceptable-use policy, and any gated terms.
- A free download and a paid hosted API are separate offerings. Conversely, a hosted API's free quota does not make its weights downloadable.
- Paid or gated purchases, terms acceptance, downloads, training, and inference require separate owner approval.
- Unknown or ambiguous rights are blocked.
- Pin the exact revision and file manifest; verify hashes; prefer safetensors, GGUF, and ONNX; block pickle formats and remote code by default.
- Never train on hosted provider outputs unless the provider's exact terms expressly permit it.

## AI capability coverage

The registry covers text/chat, coding, reasoning, agents/tool use, retrieval/RAG, embeddings, reranking, image generation/editing/vision, video generation/understanding, speech recognition, text-to-speech, music/audio, translation, OCR/documents, classification, moderation, structured extraction, forecasting, science/research, biomedical, finance/tabular, geospatial, 3D/spatial, robotics/action, simulation/game AI, and accessibility.

The registry does not claim that each capability has a production-ready DreamCo model. Each capability still needs a compatible model, an adapter, a reproducible benchmark, safety checks, and live evidence before it can be promoted.

## Amazon Ergo hardware

Amazon Ergo 1.0 is a 1.1-trillion-parameter mixture-of-experts model with 55 billion active parameters per token. The official MXFP4 checkpoint is about 626 GB; MXFP8 is about 1.17 TB; BF16 is about 2.22 TB. The AWS Labs serving recipe documents an 8-GPU B200 node and reports per-GPU memory use for the 1M-token context configuration.

The user's 24 GB Apple-silicon laptop is not a viable Ergo host. Use it for repository work, small/quantized models, MLX experiments, test orchestration, and remote inference clients—not for hosting Ergo.

For local Ergo serving, budget for a server-class multi-GPU node comparable to the documented 8x B200 configuration, with high-speed GPU interconnect, ample host memory, fast local storage for checkpoint staging, and supported vLLM or SGLang builds. This is an infrastructure purchase, not a normal desktop upgrade. Confirm exact vendor support and current memory requirements before ordering.

## Required promotion gates

1. Source and publisher verified.
2. Exact immutable checkpoint revision and file hashes recorded.
3. License and commercial-use terms reviewed.
4. Format, quantization, architecture, context, and hardware fit validated.
5. Malware, unsafe serialization, dependency, and remote-code checks passed.
6. Adapter and credential state verified without exposing secrets.
7. Sandboxed smoke test and same-fixture benchmark passed.
8. Latency, memory, quality, safety, and cost evidence recorded.
9. Owner approval recorded before download, paid use, training, or production routing.

Catalog presence is discovery evidence only; it is never a production-readiness attestation.

## Primary references

- [Amazon Ergo model card and checkpoint variants](https://huggingface.co/Amazon-FMR/Ergo)
- [AWS Labs Amazon Ergo overview and memory sizing](https://awslabs.github.io/accelerated-compute-tutorials/ai-infra/model-recipes/ergo/)
- [AWS Labs serving Amazon Ergo on an 8-GPU B200 node](https://awslabs.github.io/accelerated-compute-tutorials/ai-infra/model-recipes/ergo/p6-b200/)
- [Hugging Face Hub model download documentation](https://huggingface.co/docs/hub/models-downloading)
- [NVIDIA DGX GB200 platform](https://www.nvidia.com/en-us/data-center/dgx-gb200/)

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [shared/model-provider-sources.ts](shared/model-provider-sources.ts)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
