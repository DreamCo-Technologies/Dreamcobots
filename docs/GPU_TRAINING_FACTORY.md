# DreamCo GPU training factory: queue, data, and advanced objectives

## Current boundary
This PR adds a provider-neutral cost estimator/queue planner, a rights-gated dataset mixture compiler, and tested distillation/GRPO loss primitives. The planner does not provision cloud accounts, create a GPU VM, dispatch jobs, or spend money. GPU execution requires an organization-managed self-hosted runner labeled `dreamco-gpu`, provider credentials stored outside source control, a signed run ticket, a signed dataset manifest, and an explicit budget approval.

## GPU worker provisioning and cost-aware scheduling
1. Provision a dedicated GPU VM/worker in an approved provider account; install the repository's pinned Foundry requirements and NVIDIA drivers.
2. Register it as an organization/repository self-hosted GitHub Actions runner with labels `self-hosted,linux,x64,gpu,dreamco-gpu`. Do not expose untrusted PR code to this runner.
3. Create a job request with estimated GPU hours, storage, provider, class, cost ceiling, signed run ticket, rights status, and dataset-manifest SHA-256.
4. Run `python tools/gpu_job_scheduler.py --jobs requests.json --provider runpod --budget-usd 25 --out queue-plan.json`. Review selected/blocked jobs and estimates. Estimates are indicative and must be reconciled with live provider pricing before provisioning.
5. Dispatch only approved job IDs on protected main/manual workflow. Set a concurrency group per GPU worker and a hard provider-side spending limit/auto-shutdown.

The provider rates in the script are illustrative defaults, not live quotes. Update them from the selected provider's current billing schedule before relying on an estimate. `self_hosted` estimates zero marginal GPU cost; it does not mean hardware, power, or storage are free.

## Dataset creation and synthetic-data governance
`tools/build_training_dataset.py` accepts JSONL records only when each record includes source lineage, division, explicit rights status, and training permission. Synthetic examples additionally require teacher model identity, teacher-output rights reference, generator version, and passed quality review. It rejects duplicates, wrong-division rows, short answers, missing provenance, and unapproved records, then creates a deterministic weighted mixture and a hash report. The output still must be placed into the signed manifest flow; a local report is not a signature or rights approval.

## QLoRA and distillation roadmap
The existing Foundry trainer currently supports SFT, LoRA, DPO, and signed packed-token continued pretraining. This PR adds reusable logit-KL and feature-matching losses, group-relative advantage normalization, and clipped GRPO policy loss. It does not yet wire those objectives into a complete generation/rollout optimizer loop, so do not label on-policy GRPO or full teacher/student distillation as production-ready.

QLoRA is not claimed as enabled by this PR. It requires a CUDA-compatible bitsandbytes build, 4-bit NF4 model loading, PEFT k-bit preparation, a QLoRA adapter recipe, and GPU integration tests on the actual worker. Do not schedule a QLoRA run until those checks pass.

## Independent evaluation and artifact release
Every run should produce a checkpoint hash, exact source manifest/recipe/tokenizer/base-model revisions, training authorization reference, cost/runtime metrics, and a benchmark report. Benchmark prompts and private holdouts must be split and signed separately from training data. Compare the student and teacher on the same frozen examples and report accuracy/task success, safety, unsupported-claim rate, latency, throughput, and cost. Do not auto-promote on a single aggregate score; require no critical safety regression and owner review.

## What is not yet completed
- Cloud account/worker creation and registration (requires DreamCo cloud account permissions and budget approval).
- Full advanced distillation/on-policy GRPO training loop and rollout evaluator.
- QLoRA runner integration and GPU hardware validation.
- A live end-to-end training run and independent benchmark result.
- Interactive browser training dashboard with live worker events and downloadable checkpoint artifacts.
