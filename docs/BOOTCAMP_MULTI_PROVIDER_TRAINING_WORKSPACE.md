# Buddy Bootcamp: multi-provider training workspace

**Status:** architecture and implementation contract. This document does not claim provider accounts are connected, jobs have run, or artifacts have been produced.

## Product promise

A learner may study in DreamCo Bootcamp, use an external learning resource, prepare a training job in DreamCo, and choose where that job executes. DreamCo Bootcamp remains the curriculum, governance, provenance, evaluation, and evidence system; it is not locked to one compute vendor.

Users must be able to choose among:
- **DreamCo Bootcamp + local compute:** run on a user's workstation, Apple Silicon machine, or organization-owned CPU/GPU worker.
- **DreamCo Bootcamp + Hugging Face:** use Hub assets after rights review and run supported jobs through Hugging Face Jobs or a user-managed compatible environment.
- **DreamCo Bootcamp + Google:** export a reproducible notebook for Google Colab, or use a separately configured Google Cloud Vertex AI training project.
- **Other managed compute:** Kaggle Notebooks, AWS SageMaker, Azure Machine Learning, RunPod, Vast.ai, Modal, and other providers added through the same adapter contract.
- **Bring your own environment:** export a portable job bundle and run it on a compatible machine, cluster, notebook, or institution's infrastructure.

Availability, free quotas, supported hardware, regions, pricing, and provider terms vary. A provider being listed does not mean it is connected, free, available, or approved for a particular job.

## Keep learning resources separate from execution providers

These are different choices and must never be conflated in the UI or data model:

1. **Curriculum/source:** where the learner studies or obtains reference material (DreamCo-authored lessons, Hugging Face documentation, Google learning resources, university materials, official vendor documentation, and other approved sources).
2. **Model/data origin:** where a base model or dataset is hosted. Each artifact has its own license, revision, provenance, and use restrictions.
3. **Training framework:** the software that performs optimization (PyTorch, Transformers/Accelerate, PEFT, TRL, MLX, Unsloth, Axolotl, LLaMA-Factory, torchtune, or a compatible custom trainer).
4. **Execution provider:** the machine or service that supplies compute (local, Hugging Face Jobs, Colab, Vertex AI, Kaggle, AWS, Azure, RunPod, Vast, Modal, self-hosted, or custom).
5. **Artifact destination:** where the user stores the resulting checkpoint, adapter, tokenizer, logs, and evaluation evidence.

For example, a user can study a DreamCo lesson, use an approved model hosted on Hugging Face, train with PyTorch in Google Colab, save the checkpoint to their own storage, then return the artifact to DreamCo for independent evaluation. None of those steps requires DreamCo to own the external account.

## Provider capability registry

The existing `buddy/bootcamp/training_methods_hub.py` is the discovery/catalog foundation. Extend it with versioned provider capability records and adapters rather than creating a second provider catalog.

| Execution option | Intended role | Integration mode | Important boundary |
|---|---|---|---|
| DreamCo local CPU/GPU | Private/local training and evaluation | Native local runner | Hardware and installed dependencies must pass preflight |
| Apple Silicon / MLX | Local Mac training and evaluation | Native MLX runner | Validate supported model architectures, memory and precision |
| Hugging Face Jobs | Managed container training | Authenticated provider adapter | User-owned token, pinned image/commit, cost and time ceilings |
| Google Colab | Notebook experiments and small jobs | Export/import notebook bundle; optional user-mediated launch | Free resources are quota-limited and not guaranteed; never assume an API can launch arbitrary notebooks |
| Google Cloud Vertex AI | Managed production training | Authenticated Vertex AI adapter | Explicit project, region, IAM scope, budget and resource approval |
| Kaggle Notebooks | Reproducible notebook experiments | Export/import notebook bundle; supported API only when verified | Quotas, internet access and accelerator availability vary |
| AWS SageMaker | Managed training jobs | Authenticated AWS adapter | Least-privilege role, region, instance ceiling, storage and budget |
| Azure Machine Learning | Managed training jobs | Authenticated Azure adapter | Workspace, identity, region, compute quota and budget |
| RunPod / Vast.ai / Modal | On-demand GPU execution | Provider-specific adapters | Verify current pricing, persistence, shutdown, data location and security |
| Self-hosted / institutional cluster | Organization-controlled compute | Signed job bundle + runner agent | Isolate untrusted jobs; attest runner identity and software image |
| Custom provider | Future extensibility | Adapter implementing common contract | Must pass conformance and security tests before appearing as executable |

A provider record must expose: stable ID, display name, execution modes, supported training methods, hardware classes, supported model formats, regions (if known), authentication mechanism, secret scopes, data residency notes, pricing source and checked-at timestamp, quota/availability status, job timeout, storage behavior, cancellation behavior, artifact return mechanism, capability verification status, and docs URL.

Use explicit states: `catalog_only`, `setup_required`, `connected_unverified`, `preflight_passed`, `job_submitted`, `running`, `completed_unverified`, `artifact_verified`, `evaluation_passed`, `released`, `failed`, `cancelled`. Never jump a state based on a provider catalog entry or a successful API connection.

## Common job bundle and adapter contract

Every backend consumes the same portable, versioned job manifest. The manifest references (rather than embeds) sensitive values:

- Job ID, schema version, division ID, course/lesson/exercise IDs, owner and initiating user.
- Training method: evaluation-only, SFT, LoRA, QLoRA, DPO, GRPO, distillation, continued pretraining, tokenizer or other explicitly supported method.
- Base model ID and immutable revision; tokenizer ID/revision; architecture and precision.
- Dataset manifest ID/version/hash, split hashes, provenance, rights decision and permitted purpose.
- Frozen validation and private holdout references, inaccessible to the trainer.
- Tested source commit, pinned container/image digest, dependency lockfile and entrypoint.
- Hardware request, estimated duration, maximum wall time, maximum spend, storage limit and cancellation policy.
- Signed owner authorization, signed run ticket, approval reference and expiry.
- Output destination and required evidence files.

An adapter implements the conceptual operations `validate_config`, `estimate_resources`, `submit`, `get_status`, `stream_logs`, `cancel`, `download_artifacts`, and `verify_result`. Provider-specific SDKs stay behind adapters. The shared orchestrator must not contain provider-specific credential handling.

### Adapter safety requirements

- Use scoped credentials from the approved secret manager; never put tokens in notebooks, job manifests, logs, URLs, source control, or artifacts.
- Require explicit user approval before paid resource creation, data upload, or job submission. Show provider, region, hardware, data sent, maximum cost, maximum runtime and storage/retention behavior.
- Default to no external dataset/model upload. A local-only option must remain available.
- Do not send private holdouts, private user data, secrets, or unreleased training corpora to third parties.
- Pin model/dataset revisions, container digests and dependencies. Do not execute mutable remote scripts by default.
- Use isolated workers, non-root containers where possible, network egress restrictions, per-job storage, and teardown after completion.
- Enforce provider-side budget and timeout controls as well as local watchdogs. Cancellation must be explicit and status must be verified.
- Treat provider logs and downloaded artifacts as untrusted input. Scan archives for path traversal, symlinks, oversized files, malware, unexpected file types and secrets.
- Verify every returned file hash against the provider manifest. A job marked completed is not proof that weights changed.
- Never allow a pull-request workflow or untrusted repository contribution to access training credentials or privileged GPU runners.

## User experience

1. **Choose a goal:** learn a topic, evaluate a model, train an adapter, fine-tune a model, or train from scratch.
2. **Choose learning path:** DreamCo Bootcamp lessons, approved external resources, or both. External references are transformed into original DreamCo-authored exercises; copyrighted course content is not copied into DreamCo datasets.
3. **Choose model/data:** browse local assets or connected catalogs. Display revision, license, restrictions, provenance and download size before selection.
4. **Choose compute:** recommend a compatible local or cloud option based on RAM/VRAM, disk, architecture, expected duration, current quotas and budget. Let the user override recommendations after seeing tradeoffs.
5. **Preflight:** validate dataset rights, model license, holdout separation, hardware, framework compatibility, dependencies, credentials, cost ceiling and authorization.
6. **Review and approve:** show an exact execution summary. No implicit uploads, purchases, account changes or training.
7. **Run and monitor:** queue, logs, resource usage, elapsed time, estimated/actual cost, checkpoint progress, cancellation and failure recovery.
8. **Import and verify:** fetch output to a quarantine area; verify hashes, checkpoint readability, tokenizer compatibility, training-result evidence and provenance.
9. **Evaluate in DreamCo:** run domain tests, general capability tests, independent holdouts, safety, privacy, transfer and regression. Provider-native metrics are supplementary, not sufficient.
10. **Graduate or retry:** award course mastery separately from model-training completion and model-release approval. Explain failures and suggest local, smaller, cheaper or alternative-provider retries.

The user can complete a Bootcamp course without training any model. The user can also bring an externally trained artifact into DreamCo for evaluation without claiming DreamCo performed that training.

## Google Colab and notebook portability

For Colab and other notebook-first services, export a notebook plus a machine-readable job manifest, pinned dependencies, dataset acquisition instructions, environment checks, bounded training cell, checkpoint-save cell, and result-export cell. Use environment variables or the notebook platform's secret manager for credentials. The notebook must not contain credentials or private holdout data. Require the learner to review and manually start the notebook unless a supported, permissioned launch API has been verified.

On import, require the manifest, executed notebook or job logs, environment summary, checkpoint hashes, dataset/model revisions, compute usage, and a declaration of any manual edits. Mark notebook-supplied claims as unverified until independently checked.

## Hugging Face integration

Support two distinct workflows:
- **Hub discovery/import/export:** browse metadata first; pin immutable model/dataset revisions; review model and dataset cards, licenses, gated access and intended-use restrictions; import/export only after explicit approval.
- **Hugging Face Jobs:** submit an approved, pinned container job through a dedicated adapter; enforce cost/runtime limits; capture job ID and logs; verify downloaded artifacts independently.

A Hugging Face Space or model page is not automatically a training backend. A model upload is not proof of training, and a Hub license field alone is not a legal determination for every intended use.

## Course and assessment portability

Every DreamCo course has a provider-neutral lesson, lab contract, expected inputs/outputs, rubric, deterministic checks where possible, and holdout assessment. Provider-specific setup guides are optional course modules. The same exercise should work locally and, where supported, in Colab, Kaggle, Hugging Face Jobs, Vertex AI or a custom runner. Differences in accelerator, package versions or provider restrictions must be reported rather than silently changing the exercise.

Course completion, compute execution, model mastery and production release are four separate records.

## Rollout and acceptance gates

### Phase 1 — provider-neutral local contract
- Define and validate job manifest schema.
- Build a fake/test adapter for deterministic orchestration tests; it must never report a real job or create external resources.
- Add local CPU and supported Apple Silicon/MLX preflight paths.
- Test cancellation, timeouts, retries, duplicate submissions, hash mismatch and malformed artifacts.

### Phase 2 — portable notebook workflows
- Export/import Colab and Kaggle notebook bundles.
- Add documented manual handoff and result verification.
- Test with toy/public-domain fixtures only.

### Phase 3 — authenticated managed providers
- Implement Hugging Face Jobs and Vertex AI adapters behind opt-in feature flags.
- Add provider credential scopes, budget approval, region controls and audit logs.
- Use provider sandbox/dry-run where available; do not call a real paid endpoint in ordinary CI.

### Phase 4 — additional providers
- Add AWS, Azure, RunPod, Vast, Modal and self-hosted adapters only after the same conformance/security suite passes.
- Allow third-party/custom adapters only through a reviewed plugin contract.

### Release acceptance
- Offline core tests pass with no network or provider SDK installed.
- Provider adapters have mocked contract tests and separate opt-in integration tests.
- No provider is displayed as connected unless an authenticated health check succeeds.
- No training job is displayed as completed without a job receipt and logs.
- No checkpoint is displayed as verified without hash and format validation.
- No model is displayed as graduated without independent holdout, safety and regression evidence.
- Users can choose DreamCo-only/local execution and are never forced to create a Hugging Face, Google or other provider account.

## Existing DreamCo components to reuse

- `buddy/bootcamp/training_methods_hub.py`: training method and provider discovery catalog.
- `buddy/bootcamp/resource_categories.py` and `buddy/bootcamp/training_taxonomy.py`: learning-resource categorization.
- `buddy/bootcamp/local_first_orchestrator.py`: offline 65-division readiness planning.
- `docs/BUDDY_BOOTCAMP_FREE_TRAINING_ECOSYSTEM.md`: resource taxonomy and curriculum.
- `docs/bootcamp/HUGGING_FACE_OLLAMA_TRAINING_ACADEMY.md`: model training lessons and method distinctions.
- `docs/GPU_TRAINING_FACTORY.md` and `docs/DREAMCO_APPROVED_TRAINING_EXECUTION.md`: current GPU/authorization boundaries.
- Existing Foundry signed manifests, run tickets, training-result evidence and independent release gates.

This integration must extend those systems rather than creating a parallel orchestrator, duplicate provider catalog, or second authorization mechanism.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/bootcamp/resource_categories.py](../buddy/bootcamp/resource_categories.py); focused test: [tests/test_buddy_bootcamp_resource_categories.py](../tests/test_buddy_bootcamp_resource_categories.py).
- Component: [buddy/bootcamp/training_methods_hub.py](../buddy/bootcamp/training_methods_hub.py); focused test: [tests/test_buddy_training_methods_hub.py](../tests/test_buddy_training_methods_hub.py).
- Component: [buddy/bootcamp/training_taxonomy.py](../buddy/bootcamp/training_taxonomy.py); focused test: [tests/test_buddy_training_taxonomy.py](../tests/test_buddy_training_taxonomy.py).
