# DreamCo approved division training execution

This document describes the legacy v1 Transformers/PEFT division-training compatibility workflow. It is **not** the canonical execution path for the 65 independent native 45M models. The native v2 path is described below.

## Legacy v1 compatibility path

The workflow `DreamCo Division Training Execution` is manual-dispatch only and requires a self-hosted runner labelled:

`self-hosted, linux, x64, gpu, dreamco-training`

Configure the GitHub environment `dreamco-training` with required reviewers and the following secrets:
- `DREAMCO_ALLOW_TRAINING_EXECUTION=1` — explicit execution enable.
- `DREAMCO_ALLOW_MODEL_DOWNLOAD=1` — only when model downloads are separately approved; leave unset/false for cached local weights.

Dispatch requires:
- A job manifest under `artifacts/buddy-training-jobs/*.json`.
- A compute approval reference that exactly matches the manifest.
- A runner with the approved local DatasetHub path and the pinned base model cached, unless model download is separately enabled.
- PyTorch, Transformers, and PEFT installed on the runner.

The runner also needs the immutable tested source commit in `GITHUB_SHA` or the manifest. Base-model and tokenizer revisions must be pinned to 40-character commit SHAs.

## Evidence produced

The execution worker:
1. Re-validates compute approval, dataset card, rights status, dataset SHA-256, split hashes, MasterBot ownership, model license, tokenizer revision, base revision, and tested commit.
2. Executes the bounded SFT/LoRA job using the existing Transformers runner.
3. Hashes the division's trained weights, training checkpoints, and tokenizer files.
4. Copies those artifacts into a run-specific evidence directory and verifies copied hashes.
5. Writes `training-result.json` and `training-evidence-fragment.json`.

The training result contains the fields needed by the release gate: `execution_status=COMPLETED`, `weights_trained=true`, `production_promoted=false`, MasterBot/model identity, dataset ID/version/hash/split manifest, base-model revision, tokenizer revision, tested commit SHA, compute approval reference, checkpoint file manifest, and checkpoint digest.

The result is only `TRAINED_PENDING_BENCHMARK_AND_REVIEW`. It is not a production release. This legacy path does not satisfy the canonical independent 45M v2 recipe contract and must not be used to certify any of the 65 MasterBot models.

## Canonical native 65-model execution path

For the 65 independent 45M models, use this protected workflow pair:

1. `.github/workflows/foundry-ticketed-preparation.yml` generates the canonical v2 recipes, validates the selected lane identity, verifies the signed source manifest, issues tokenizer/packing tickets, and runs local-byte tokenization and packing inside `unshare --net`.
2. `.github/workflows/foundry-ticketed-weight-training.yml` checks out the exact main-branch commit, validates the regenerated recipe and preparation artifact hashes, uses the native local PyTorch backend, verifies the CUDA worker and network namespace, trains under a short-lived signed weight ticket, and evaluates the private holdout inside an isolated namespace.

The preparation runner must be labelled `self-hosted, linux, x64, dreamco-rootless-sandbox`. The weight runner must be labelled `self-hosted, linux, x64, dreamco-gpu-worker` and must already contain a compatible CUDA-enabled PyTorch build. Both workflows require the protected `foundry-training-approval` environment with required reviewers.

These workflows are manual only. They do not run training during CI, do not provision compute, and do not assume that the runners, signing keys, authorized data, or environment reviewers are configured. Each runner must have the signed Foundry manifest and its division-scoped data under `$HOME/DreamCo-private-data`, or under the root configured by the `DREAMCO_AUTHORIZED_DATA_ROOT` repository variable. The checked-in authorized-training dataset catalog currently has zero records, so no lane is presently authorized to train. The current Apple M5 laptop is not supported by the Linux-only network-isolation guard.

## Current infrastructure boundary

No self-hosted runner, signing keys, per-division rights-cleared dataset manifest, compute budget, or real training run is assumed to exist. The object-storage upload adapter and per-division PostgreSQL catalog remain separate components. Even after a training run, a model remains blocked pending independent holdout/benchmark evidence, checkpoint verification, runtime health, owner release approval, and rollback/retention evidence.
