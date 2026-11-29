# DreamCo Foundry GPU, Data and Distillation Control Plane

## Implemented foundations

- Provider-neutral GPU offer selection using VRAM, throughput, hourly price, maximum runtime and explicit job budget.
- A plan-only scheduler. It never creates cloud resources or starts a worker.
- Synthetic-data acceptance filters for explicit training permission, teacher-output rights, privacy approval, quality, division mapping, secrets/PII, duplicates and contamination.
- Deterministic category-mixture construction.
- Reusable KL-logit, hidden-feature MSE, group-relative advantage and clipped GRPO policy objectives.
- An on-policy rollout collector that samples student responses, evaluates grouped rewards, computes teacher KL on student-generated sequences, and exposes an optimizer-step function gated on run-ticket and teacher-rights evidence references.

## GPU worker contract

The included scheduler selects an offer from a supplied inventory. It is not cloud provisioning. A production worker must be isolated and ephemeral, use encrypted scratch storage, expose no inbound public ports, use least-privilege artifact credentials, pin container and package versions, enforce wall-clock and spend limits, verify signed data and run authorization locally, and terminate/revoke credentials after the job. GitHub-hosted free runners are not GPU workers.

## Synthetic data

Generation is an upstream service and must record teacher/model revision, prompt-template hash, generation run ID and explicit teacher-output training permission. The filter does not grant rights; it only accepts rows already marked as approved by the authoritative signed-manifest workflow. Holdouts must remain in a separate signed manifest.

## Distillation methods

- Logit-level: temperature-scaled forward KL over aligned vocabulary logits.
- Feature-level: masked MSE over aligned hidden-state layers.
- On-policy: collect student-generated rollouts, score them with an approved evaluator, and compute teacher/student token-level KL on those rollouts.
- GRPO: normalize rewards within each prompt's sampled response group and apply a clipped policy objective.

The loss primitives are not a claim that an end-to-end on-policy or GRPO run has executed. A rollout collector, reward/evaluator policy, teacher-output rights, and authorized GPU run remain required.

## Actual execution gates

A real run requires an approved signed dataset and teacher-output rights; pinned model/tokenizer revisions; a GPU worker and storage; a signed run ticket; a strict USD cap; protected holdouts; and an independent evaluator. No run, checkpoint, or commercial release is successful until its artifacts and evaluation evidence are independently checked.
