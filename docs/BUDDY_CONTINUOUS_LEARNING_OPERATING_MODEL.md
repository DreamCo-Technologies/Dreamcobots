# Buddy Always-On, All-Division Learning

## Fleet scope

The canonical source of truth is `config/masterbot-65-registry.json`. The workflow validates exactly 65 unique division records before scheduling any lane. Each division has isolated run state and evidence, while sharing approved lesson metadata, benchmark learnings and reusable fixes.

## Cadence and fair-share rotation

The existing `.github/workflows/buddy-continuous-learning-planner.yml` schedules one division every five minutes and runs a full 65-division sweep on its six-hour schedule. The five-minute cadence selects one lane per run; the full sweep uses a matrix with at most five concurrent lane jobs. Manual dispatch runs the full matrix. Pull requests validate one deterministic sample lane.

The rotating lane index is currently derived from the workflow run number. Because GitHub increments that number for non-scheduled invocations too, this is a best-effort rotation hint, not a durable cursor or a guarantee that every 65 scheduled ticks cover each lane exactly once. A production-grade persistent cursor must be stored in a durable, concurrency-safe queue and advanced only after that lane's required verification gates pass.

GitHub Actions schedules are best-effort and may be delayed, disabled, or skipped. The five-minute schedule is an intended cadence, not a guaranteed real-time SLA. For stronger always-on execution, deploy and monitor a persistent queue/worker with approved compute and budget.

## Batch-to-loop integration decision

Do not add a second `buddy_checkpoint_trainer.yml` or a parallel scripts/run_65_division_learning_batch.py (planned — not in the repository yet) scheduler on top of the existing planner and division-mastery workflows. The proposed helper paths scripts/select_division_batch.py (planned — not in the repository yet), scripts/continuous_learning_loop.py (planned — not in the repository yet), and contracts/training_queue_65.json (planned — not in the repository yet) are not present in the inspected repository snapshot; the canonical owners are the existing 65-division registry, `tools/dreamco_division_mastery_orchestrator.py`, `tools/buddy_masterbot_training_lane.py`, and the existing scheduled workflows.

The proposed bridge's JSON-written-as-`.safetensors` checkpoint, sample-count-derived pass rate, and digest-length-derived retention score are not valid training or evaluation evidence and must never be introduced. The current lane builder deliberately emits `PLAN_ONLY_NOT_EXECUTED` evidence. Keep it that way until an authorized real trainer, independent benchmark adapter, sealed holdout, retention/regression evaluator, and checkpoint verifier are connected. A batch can prepare work and record blockers; it cannot advance mastery or the production rotation cursor on a plan-only result.

## Each division's learning loop

1. Load its gap queue, last checkpoint and benchmark profile.
2. Read eligible shared lessons and reusable verified fixes from other DreamCo runs.
3. Select a prioritized gap and approved learning sources.
4. Study, practice and run isolated sandbox tasks.
5. Run targeted, held-out, safety and regression checks.
6. Store evidence, source lineage, config and artifact hashes.
7. Publish only reusable, verified lesson metadata and benchmark learnings to the shared cross-run bus.
8. Requeue unresolved work for a future rotation.

## Mixing learning across runs

All divisions participate in a shared learning bus. Approved lesson metadata, capability-gap patterns, benchmark deltas, reusable test fixtures and verified fixes can be shared across divisions and other DreamCo runs. Every item retains source run, division, version and evidence references.

This is not blind pooling. Raw datasets, credentials, private mail, customer records and model weights are not copied between lanes by default. Each consumer lane rechecks provenance, license, consent, data isolation and compatibility. Weight sharing or production updates require separate explicit approval and evaluation gates.

## What the current workflow actually executes

The existing `tools/buddy_masterbot_training_lane.py` creates a sandbox-first plan and next-action record for each MasterBot. The fleet workflow runs that coordinator and, on full-fleet sweeps, aggregates the division run records into a cross-division learning queue. This is orchestration and evidence generation; it is not yet a model-training engine, optimizer loop, persistent worker, or proof that model weights changed.

To claim actual continuous model training, each lane still needs a connected training executor, approved datasets and compute, durable checkpoint storage, benchmark adapters, monitoring, and tested promotion/rollback. Until those are deployed, status remains `POLICY_DEFINED_NOT_DEPLOYED`.

## Safety and quality gates

- Unknown data rights or missing provenance block use.
- Private mail, customer data, credentials and production secrets are denied by default.
- Proprietary GPT-5 weights are not assumed available or permitted.
- Paid compute and production weight updates require separate explicit approval.
- A benchmark regression prevents promotion; preserve the last known-good checkpoint.
- Resource, security or provider-health alerts pause affected work and require a health check before resuming.

## Evidence

Each lane records its MasterBot ID, run ID/attempt, timestamp, lifecycle, source references, next actions and non-mastery status. Full-fleet aggregation records which divisions reported and which were missing. Do not call a division trained, mastered or healthy merely because its scheduled job produced a plan or checkpoint-like artifact.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_masterbot_training_lane.py](tests/test_buddy_masterbot_training_lane.py)
- [tests/test_dreamco_division_mastery_orchestrator.py](tests/test_dreamco_division_mastery_orchestrator.py)
