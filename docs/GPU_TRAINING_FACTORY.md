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
`tools/generate_synthetic_candidates.py` can create review-pending candidate examples from approved DreamCo source records using a permitted teacher endpoint. It requires a teacher-output rights evidence reference and writes every candidate as `PENDING_REVIEW` / `NOT_GRANTED`; generated content cannot enter training automatically. A human reviewer must inspect quality, privacy, factuality, source rights and derivative permissions, then create a signed manifest through the existing Foundry authorization process.

`tools/build_training_dataset.py` accepts JSONL records only when each record includes source lineage, division, explicit rights status, and training permission. Synthetic examples additionally require teacher model identity, teacher-output rights reference, generator version, and passed quality review. It rejects duplicates, wrong-division rows, short answers, missing provenance, and unapproved records, then creates a deterministic weighted mixture and a hash report. The output still must be placed into the signed manifest flow; a local report is not a signature or rights approval.

## QLoRA and distillation roadmap
The Foundry trainer now recognizes `architecture.adapter: qlora`, uses CUDA-only 4-bit NF4 loading with optional double quantization, and prepares the model through PEFT k-bit training utilities. `bitsandbytes` is included in the optional Foundry requirements. This is code-level support only: the exact GPU image, CUDA/bitsandbytes compatibility, memory behavior and a real checkpoint still need validation on DreamCo's provisioned worker.

The PR also adds reusable logit-KL and feature-matching losses, group-relative advantage normalization, and clipped GRPO policy loss. These are tested objective primitives, not a complete teacher/student generation loop or on-policy rollout optimizer. Do not label full logit/feature distillation, on-policy distillation, or GRPO training production-ready until those runners, signed rollout inputs, reward evaluators, GPU tests and benchmark evidence exist.

## Independent evaluation and artifact release
Every run should produce a checkpoint hash, exact source manifest/recipe/tokenizer/base-model revisions, training authorization reference, cost/runtime metrics, and a benchmark report. Benchmark prompts and private holdouts must be split and signed separately from training data. Compare the student and teacher on the same frozen examples and report accuracy/task success, safety, unsupported-claim rate, latency, throughput, and cost. Do not auto-promote on a single aggregate score; require no critical safety regression and owner review.

## Interactive course-to-model dashboard
Open `website/model-foundry.html` from the published Bootcamp site. It builds a downloadable course request JSON, copies the preflight command, polls a real GitHub Actions run ID for status, and displays imported teacher/student benchmark reports. GitHub Actions stores checkpoint/run evidence as downloadable workflow artifacts. The dashboard does not upload private datasets, create signatures, or start training itself.

## What is not yet completed
- Cloud account/worker creation and registration (requires DreamCo cloud account permissions and budget approval).
- Full advanced distillation/on-policy GRPO training loop and rollout evaluator.
- QLoRA GPU hardware compatibility validation on a provisioned worker.
- A live end-to-end training run and independent benchmark result.
- Buddy live-chat retrieval integration for the signed repository index; dashboard polls GitHub Actions and links to downloadable run artifacts.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_dreamco_model_foundry.py](tests/test_dreamco_model_foundry.py)
- [tests/test_dreamco_model_foundry_workflow.py](tests/test_dreamco_model_foundry_workflow.py)
- [tests/test_model_foundry.py](tests/test_model_foundry.py)
