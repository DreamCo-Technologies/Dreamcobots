# DreamCo Foundry GPU, Data and Distillation Control Plane

## Implemented foundations

- Provider-neutral GPU offer selection and priority-ordered queue scheduling using finite worker slots, VRAM, throughput, hourly price, deadlines, maximum runtime and explicit per-job budget.
- A plan-only scheduler. It never creates cloud resources or starts a worker.
- A synthetic candidate generator that verifies a signed teacher-output-rights attestation and signed source-data manifest, generates from pinned teacher revisions, and leaves privacy review pending for a human reviewer.
- Synthetic-data acceptance filters for explicit training permission, teacher-output rights, privacy approval, quality, division mapping, secrets/PII, duplicates and contamination; an optional contamination hash index can be supplied.
- Deterministic category-mixture construction.
- Reusable KL-logit, hidden-feature MSE, group-relative advantage and clipped GRPO policy objectives.
- An on-policy rollout collector that samples student responses, evaluates grouped rewards, computes teacher KL on student-generated sequences, and exposes an optimizer-step function gated on run-ticket and teacher-rights evidence references.

## GPU worker contract

The included scheduler selects an offer from a supplied inventory. It is not cloud provisioning. A production worker must be isolated and ephemeral, use encrypted scratch storage, expose no inbound public ports, use least-privilege artifact credentials, pin container and package versions, enforce wall-clock and spend limits, verify signed data and run authorization locally, and terminate/revoke credentials after the job. GitHub-hosted free runners are not GPU workers.

## Synthetic data

The generator records teacher/model revision, prompt-template hash, generation run ID and explicit teacher-output training permission, and enforces a maximum generated-record count to bound compute use. It requires a signed source-data manifest plus a separate Ed25519 teacher-output-rights attestation pinned to a 40-character model revision. Generated records are candidates, not approved training rows: automated secret/PII scanning is recorded, but human privacy review remains pending. The filter does not grant rights; it only accepts rows already approved by the authoritative signed-manifest workflow. Holdouts must remain in a separate signed manifest.

## Distillation methods

- Logit-level: temperature-scaled forward KL over aligned vocabulary logits.
- Feature-level: masked MSE over aligned hidden-state layers.
- On-policy: collect student-generated rollouts, score them with an approved evaluator, and compute teacher/student token-level KL on those rollouts.
- GRPO: normalize rewards within each prompt's sampled response group and apply a clipped policy objective.

The on-policy module implements rollout collection and an optimizer step, but it has not been run against a real teacher/student pair. A policy-approved reward/evaluator, verified teacher-output rights, an authorized GPU worker, and independent evaluation remain required.

## Actual execution gates

A real run requires an approved signed dataset and teacher-output rights; pinned model/tokenizer revisions; a GPU worker and storage; a signed run ticket; a strict USD cap; protected holdouts; and an independent evaluator. No run, checkpoint, or commercial release is successful until its artifacts and evaluation evidence are independently checked.

## Optional QLoRA dependencies

The standard Foundry requirements intentionally do not force-install bitsandbytes on CPU-only development machines. The manual Foundry GPU workflow installs stages/05_model_foundry/requirements-qlora.txt only for the open_weight_qlora_sft recipe. See stages/05_model_foundry/recipes/open_weight_qlora_sft.yaml and examples/qlora-runtime-config.example.json for the runtime configuration.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/audit_dreamco_control_plane.py](tools/audit_dreamco_control_plane.py)
- [framework/dynamic_fleet/action_control_plane.py](framework/dynamic_fleet/action_control_plane.py)
- [tools/buddy_control_plane.py](tools/buddy_control_plane.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_control_plane.py](tests/test_buddy_control_plane.py)
- [tests/test_dynamic_fleet_action_control_plane.py](tests/test_dynamic_fleet_action_control_plane.py)
