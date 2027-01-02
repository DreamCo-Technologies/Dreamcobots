# Buddy daily distillation measurement runbook

## Purpose

The daily report measures four independent accomplishments for the canonical fleet: study completion, sandbox coding-exercise completion, actual full-weight model updates, and rights-cleared image distillation. The report is an evidence consumer, not a training scheduler or a mastery/promotion authority.

## Canonical population

The consumer reads `config/model-fleet-120-registry.json` and follows its `domain_registry` reference to `config/domain-55-training-registry.json`. It requires 65 MasterBot model IDs plus 55 domain model IDs, all unique. Each model receives its own row and each of the four measurements receives its own status.

## Runtime event envelope

The trusted event pipeline must materialize event objects into the daily verifier input using schema `dreamco.buddy.daily_distillation_events.v1`. The checked-in `buddy/learning/daily_distillation_events.json` is an empty CI fixture, not a production event store. Production must retrieve signed events and evidence from durable protected storage before running the verifier. The trusted runtime must sign the complete event object, excluding only `attestation_hmac_sha256`, with HMAC-SHA256 using the secret `BUDDY_DISTILLATION_EVIDENCE_HMAC_KEY`. Serialize the unsigned event as UTF-8 JSON with sorted keys and compact separators before signing. Do not put the secret in the repository, event payload, logs, or artifacts.

Required envelope fields:
- `event_id`: globally unique, non-empty identifier.
- `event_date`: UTC date in `YYYY-MM-DD` format.
- `model_id`: exact ID from the canonical fleet registry.
- `category`: one of the four category IDs below.
- `evidence_path` and `evidence_sha256`: path relative to the evidence root and SHA-256 of the receipt bytes.
- `attestation_hmac_sha256`: trusted-runtime signature.

The evidence root is `artifacts/daily-distillation-evidence/`. Evidence files and any referenced exercise/checkpoint files must be regular files contained inside that root. Symlinks and path traversal are rejected.

## Category receipt requirements

### `study_learning_completed`

The receipt must contain the exact `model_id`, `lesson_id`, `source_provenance`, `rights_approval_ref`, `rights_status` (`APPROVED_FOR_STUDY` or `VERIFIED`), `teach_back`, and an `assessment` object with `evaluator_id` and `passed: true`. Merely opening a lesson, generating a study plan, or recording a lesson as assigned is not completion.

### `coding_exercise_completed`

The receipt must contain `task_id`, a 40-character source commit SHA, `rights_approval_ref`, an isolated sandbox attestation ID, test exit code 0 and a positive test count, independent verification status `passed`, a reviewable artifact path and matching SHA-256, and a rubric score at or above its declared minimum. A task packet or generated code without sandbox execution and tests is not completion.

### `image_distillation_completed`

The receipt must bind a separately rights-cleared image asset to its source URL, license, image SHA-256, rights approval, task ID, visual-output file and SHA-256, a vision-capable runtime ID, and an independent assessment with evaluator ID and passed status. The visual holdout must be independent and must never be used for training. The SVG learning-map images generated for packages are teaching aids, not training receipts or proof of vision capability.

### `full_weight_update_completed`

The receipt must bind the canonical model class and ID to exactly 54,342,144 instantiated and trainable parameters, all-model-parameter training scope, positive optimizer steps, different before/after weight digests, a checkpoint file with matching SHA-256, verified checkpoint reload, independent holdout pass with its own holdout hash, evaluator identity, and evaluation-receipt hash, regression and safety passes, rights approval, dataset manifest and train/validation split hashes, tested code revision, dependency lock hash, seed, hardware, compute budget, optimizer configuration, and measured metrics. Adapter-only runs, plans, recipes, training claims, or a checkpoint reference without reload and independent evaluation are not accepted.

## Daily report

Run the trusted scheduled workflow `.github/workflows/buddy-trusted-daily-distillation.yml` from `main` after provisioning the protected secret and connecting the durable evidence source. For local fixture validation, run:

`python buddy/learning/daily_distillation_measurements.py --registry config/model-fleet-120-registry.json --events buddy/learning/daily_distillation_events.json --evidence-root artifacts/daily-distillation-evidence --out artifacts/daily-distillation-report.json`

No events means `unknown` for that model/category. Invalid signatures or incomplete receipts are blocked or failed, never passed. A pass in one category never increments any other category. The report always records 120 targets and a denominator of 120 for each of the four categories.

## Deployment and security prerequisites

- Configure `BUDDY_DISTILLATION_EVIDENCE_HMAC_KEY` as a protected secret in the trusted runtime and the verifier workflow. Do not expose it to untrusted pull-request code or forks.
- Connect the study worker, sandbox executor, independent training/evaluation service, and vision-capable image distillation service to emit signed envelopes and immutable receipt files after their own verification gates.
- Persist and rotate the daily event inbox and evidence artifacts in access-controlled, durable storage with retention and backup/restore checks. The checked-in empty inbox is only a CI fixture, not a production event store.
- The full-weight training worker must remain approval-gated. The daily measurement job must never launch training, authorize spend, read private holdouts, or promote checkpoints.

## Current implementation boundary

The consumer, contract, CI invocation, and focused tests are implemented in this change. Runtime producer integration, protected-secret provisioning, durable production evidence storage, and independent 120-model training/evaluation remain separate deployment gates. Until those are verified with real receipts, the report must not be represented as proof of live study, coding, image distillation, or model-weight training.

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
