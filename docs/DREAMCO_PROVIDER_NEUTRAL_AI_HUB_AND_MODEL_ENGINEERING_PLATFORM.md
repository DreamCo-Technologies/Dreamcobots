# DreamCo Provider-Neutral AI Hub and Model Engineering Platform

**Status:** architecture and requirements registered. The live Hub service, SDK, provider connections, performance measurements, and public surfaces are not certified as implemented by this document.

## Product direction

DreamCo should own its own AI Hub and model-building experience. Customers should be able to build with DreamCo-native infrastructure or optionally connect Hugging Face and other supported providers. External-provider access must be an opt-in adapter, not a hard dependency or the only way to build a model.

The customer experience should unify model discovery, dataset management, app/Space projects, training jobs, checkpoints, tokenizers, adapters, inference endpoints, benchmark results, permissions, usage, and cost. A customer should be able to export or migrate supported artifacts without confusing a third-party model with a DreamCo-trained model.

## Engineering foundations to teach and support

- **Transformers:** model architectures, loading, inference, training, fine-tuning, evaluation, and deployment.
- **Reinforcement learning for LLMs:** reward and preference signals, SFT foundations, DPO/GRPO and other supported methods, reward hacking, offline evaluation, and safe sandboxed experiments.
- **Fast Tokenizers:** tokenizer training and use, throughput profiling, normalization, chat templates, reproducible preprocessing, and compatibility with pinned model revisions.
- **Safetensors:** safer tensor-weight serialization and loading. Safetensors is not a complete supply-chain security system; also verify hashes, signatures, provenance, licenses, and artifact origins.
- **Hugging Face Hub Python client:** an optional connector for customer-authorized access to Hub models, datasets, Spaces, revisions, and supported endpoint workflows. DreamCo must also provide its own first-party API and Python client.
- **Diffusers:** diffusion pipelines, supported model families, inference, fine-tuning/training recipes, memory management, and evaluation.
- **PyTorch:** foundations for research, model implementation, training, profiling, and production runtime.

These libraries should be taught and integrated where appropriate, not treated as interchangeable products. DreamCo's adapter layer should hide provider-specific differences without hiding capabilities, limits, licensing, pricing, or provenance.

## Research and production optimization

Research optimization should include reproducible experiments, pinned revisions, controlled ablations, data-loader and compute profiling, bounded hyperparameter searches, and immutable experiment records.

Production optimization should include latency, throughput, batching, caching, quantization, memory use, GPU utilization, scheduling, autoscaling, reliability, observability, rollback, and cost per request/token/training step. Every optimization must compare quality and safety as well as speed and cost.

## Speed test

The Speed Test must not be one ambiguous number. It should separately report network upload/download and round-trip latency; API latency percentiles; time to first token; generated tokens per second; inference requests per second; tokenization throughput; training examples per second; artifact transfer throughput; endpoint cold-start time; and job queue wait.

Every result must show timestamp, region, units, sample count, hardware/model/precision/batch conditions, and whether the test is a network, API, inference, or training measurement. No placeholder or simulated values may be presented as live measurements.

## Public and customer-facing surfaces

The platform should provide clearly navigable pages or equivalent surfaces for:

- Brand assets and approved press materials.
- Careers and job/application opportunities.
- Privacy, data handling, consent, retention, and user rights.
- Press information and media contact.
- Terms of service and acceptable-use rules.
- Learn, Bootcamp, and guided courses.
- Product, API, SDK, model, and integration documentation.
- Blog and engineering/research updates.
- Community forums and moderation.
- Service status backed by real component monitoring and incident history.
- Speed Test with transparent measurement conditions.
- Official social/community links: GitHub, X/Twitter, LinkedIn, and Discord.

Do not publish invented addresses, social profiles, job openings, uptime, service status, or performance measurements. Owner-confirmed destinations and operational data are required.

## Security, privacy, and trust

- Store provider credentials server-side in managed secrets storage; never expose tokens to browser code or logs.
- Use least-privilege scopes, explicit customer consent, clear connection status, and revocation.
- Enforce tenant isolation for models, datasets, Spaces, endpoints, jobs, and artifacts.
- Treat discovery as metadata-only until a separate permissioned action is approved.
- Require rights, license, consent, privacy, and provenance checks before ingestion or training.
- Do not execute untrusted Space code or model repository code merely because it was discovered.
- Use Safetensors where compatible, plus hashes, signatures, artifact scanning, and provenance verification.
- Require explicit approval for paid compute, external publication, and consequential actions.

## Competitive positioning

DreamCo may describe its goal as building a competitive provider-neutral AI platform. It must not claim parity, superiority, state-of-the-art performance, or production readiness until it has repeatable evidence against named competitors and exact model/service revisions. Comparisons must disclose benchmark datasets and rights, prompts/settings, hardware, repeated-run variance, quality, safety, latency, throughput, memory, cost, and limitations.

## Implementation order

1. Define canonical records for models, datasets, Spaces/apps, endpoints, training jobs, artifacts, and evaluations.
2. Implement the DreamCo-owned Hub API, Python client, CLI, permissions, and artifact lifecycle.
3. Add Hugging Face as an optional customer-authorized adapter.
4. Add other providers through the same tested adapter interface.
5. Build sandboxed workflows for Transformers, TRL, Tokenizers, Safetensors, Diffusers, and PyTorch.
6. Add research and production optimization benchmarks.
7. Implement transparent network/API/model speed tests.
8. Publish the careers, brand, privacy, press, terms, learning, documentation, blog, forums, service-status, and community surfaces.
9. Promote each capability only after repository tests, integration tests, security review, and live evidence pass.

## Relationship to existing DreamCo work

This registry complements rather than replaces:

- `config/dreamco-model-capability-bootcamp.json` — what Buddy and learners should learn to build.
- `config/huggingface-task-taxonomy.json` — task-family reference taxonomy.
- `config/buddy-huggingface-full-learning-map.json` — Hugging Face courses and ecosystem modules.
- `config/buddy-open-secure-ai-defense.json` — security tools and artifact-safety references.
- `docs/DREAMCO_FIRST_PARTY_TRAINING_FACTORY_AND_BOOTCAMP.md` — first-party data, training, and ownership rules.
- `docs/bootcamp/HUGGING_FACE_OLLAMA_TRAINING_ACADEMY.md` — training curriculum and execution boundaries.

Curriculum presence, provider metadata, a connector definition, and a working live service are separate states. Never report one as another.