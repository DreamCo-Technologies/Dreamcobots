# DreamCo Model Platform: Local Runtime + Open Model Hub

**Product direction:** combine the best operational ideas of Ollama's local-first model execution and Hugging Face's model/dataset discovery, versioning and ecosystem—while adding DreamCo's differentiator: governed training, provenance, approvals, specialist routing and evidence-backed releases.

This is an architecture target, not a claim that DreamCo already matches either ecosystem's breadth, scale, community, or hosted infrastructure.

## 1. Product surfaces

### A. Local model runtime (Ollama-like)
- One local daemon with model inventory, pull/import/export, run/chat, embeddings, structured outputs, tool calling and OpenAI-compatible API.
- Support local CPU/GPU backends through capability-detected adapters: Ollama/llama.cpp, MLX on Apple silicon, CUDA, ROCm and CPU execution.
- Model packaging with immutable manifest, digest, quantization, architecture, tokenizer, context, license, runtime requirements and verified backend compatibility.
- Offline-first cache, resumable downloads, storage quotas, model lifecycle, health probes and safe rollback.
- No silent network fallback. Local/private data stays local unless the user explicitly selects an approved remote provider.

### B. Model and dataset hub (Hugging Face-like)
- Searchable model, dataset, tokenizer, adapter, benchmark, evaluation and runtime registries.
- Immutable revisions, cards, files, checksums, provenance, license/terms, owners, tags, tasks and hardware requirements.
- Signed manifests, SBOM, dependency/license inventory, vulnerability status, safetensors-first weight policy and explicit remote-code denial by default.
- Private/public visibility, organization and user namespaces, access controls, audit trail, gated downloads and takedown/version revocation.
- Dataset lineage and splits; private holdouts are never exposed to model authors or training jobs.

### C. DreamCo Foundry
- Reproducible training recipes for from-scratch, full-weight SFT/continued pretraining, LoRA/QLoRA as supplemental methods, preference optimization and multimodal workflows.
- CPU smoke tests and planning are distinct from real GPU training. Compute is provisioned only with a signed budget/authorization.
- Every run binds base revision, tokenizer, dataset manifest, rights decision, teacher terms, code revision, config, seed, worker, budget, checkpoint hashes and independent evaluation.
- Model promotion is a separate signed decision; registry state never implies trained weights.

### D. Buddy orchestration
- Route by task difficulty, data classification, latency/cost budget, local availability and capability evidence.
- Prefer local inference for eligible private/low-risk tasks; use approved frontier APIs for hard reasoning only when policy and user settings permit.
- Specialist agents share tool contracts and audit receipts, not model weights or user data by default.
- ApprovalGate before every external write, spend, publication, provider upload or destructive action.

## 2. Canonical 120-model Foundry

The target is exactly 120 distinct model identities:
- 65 independent MasterBot models.
- 55 independent domain models.

Each target requires its own full-weight parameter set (54,342,144 parameters), tokenizer artifact, dataset/split lineage, optimizer and training history, checkpoint lineage, private holdout, independent evaluation, model card and serving identity. The approved 45 primary mappings, 10 collaborator mappings and 20 shared-platform MasterBots are routing/collaboration relationships only. They do not collapse identities or weights.

A shared runtime, scheduler, codebase, hardware pool, artifact store or evaluator is allowed. A shared frozen backbone plus 120 adapters does not satisfy the independent-model requirement. The unified registry bridge validates the two canonical registries; it does not imply any training has occurred.

## 3. Interoperability

- Ollama-compatible local API and model import/export where format/backend compatibility is verified.
- Hugging Face Hub-compatible metadata and revision concepts; avoid claiming protocol compatibility until contract tests pass.
- OpenAI-compatible inference API for tools and clients.
- Safetensors-first checkpoint storage; GGUF for supported inference packaging; explicit conversion receipts and parity tests.
- OCI-like immutable artifact manifests and content-addressed storage; never trust mutable tags as the only identity.
- Provider-neutral training adapters and compute-worker interface.

## 4. Security and governance

- Fail closed on unknown license, missing rights, untrusted model card, unsigned manifest, unpinned revision, unsafe remote code, unsupported tensor format, missing worker attestation or missing run authorization.
- Scan model files and archives for path traversal, decompression bombs, malicious pickle payloads and oversized artifacts. Never load pickle-based model weights in the normal import path.
- Keep signing keys in KMS/HSM or local OS keychain; do not commit secrets.
- Enforce tenant isolation, encrypted storage, access logs, data retention, user deletion and withdrawal workflows.
- Separate user-private memory/data from shared platform training. Cross-tenant distillation requires a separate opt-in, rights and privacy decision.
- Verify downloaded artifacts before activation and preserve known-good rollback versions.

## 5. Delivery gates

1. Registry bridge and metadata contracts.
2. Local runtime contract tests against an installed Ollama instance and supported backends.
3. Model/dataset manifest validation, signature verification and artifact safety scanner.
4. User/org permissions, private storage, versioned downloads and revocation.
5. Training worker authorization, run receipts and 120-target independent identity enforcement.
6. End-to-end Golden Suite for install, pull/import, run, tool use, upgrade, rollback, offline mode, tenant isolation and rights denial.
7. Live operational monitoring and recovery evidence.

## 6. Product truth

The repository currently has a local Ollama read/inference adapter, model/provider registries, training and distillation primitives, a Hugging Face/Ollama curriculum, a 65-MasterBot registry and a separate 55-domain registry. The missing product is the cohesive, integrated and verified end-to-end experience: model hub UX/API, artifact distribution, trust/signature enforcement, runtime parity, user/org controls, live health and release operations. Do not advertise feature parity until these gates are passed.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/learning/model_architecture_preflight.py](buddy/learning/model_architecture_preflight.py)
- [server/open-model-lab-policy.ts](server/open-model-lab-policy.ts)
- [tools/generate_buddy_open_model_lab.py](tools/generate_buddy_open_model_lab.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/open-model-lab-policy.test.ts](tests/open-model-lab-policy.test.ts)
- [tests/test_buddy_model_architecture_preflight.py](tests/test_buddy_model_architecture_preflight.py)
