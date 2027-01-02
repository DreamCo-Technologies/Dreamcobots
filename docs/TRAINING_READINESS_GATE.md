# Buddy five-prerequisite Training Readiness Gate

The gate is an authorization verifier, not an artifact generator. It never creates a training ticket, compute lease, worker attestation, dataset approval, or training run. It never fabricates a worker identity or treats a successful preflight as proof that weights changed.

## Required checks

1. **Authorized dataset:** a signed `dreamco.training_authorized_datasets.v1` manifest must identify the target, an approved permissive/commercial license, `training_allowed: true`, `commercial_use: true`, `rights_status: VERIFIED`, the exact relative dataset path, and its SHA-256.
2. **Private holdout:** a separate, non-empty JSONL file is hashed and checked against the training JSONL using normalized 13-gram overlap. Any overlap, malformed JSONL, missing data, or insufficient holdout text blocks training. Holdout content is never passed to the optimizer by this gate.
3. **Signed ticket:** a signed `dreamco.training_ticket.v1` binds target ID, dataset hash, holdout hash, exact source commit, issue/expiry times, maximum compute budget, maximum GPU-hours, and the compute approval ID that the signed lease must match. Ticket lifetime is capped at 24 hours.
4. **Compute authorization:** a signed `dreamco.compute_lease.v1` must be active, authorize the target, and cover both the estimated USD cost and GPU-hours.
5. **Verified worker:** signed worker attestation and signed worker policy must prove sandbox isolation, outbound egress `DENY`, a fresh attestation, worker identity, and exact runtime SHA-256 matches against the approved policy.

All signed JSON uses Ed25519 over canonical UTF-8 JSON (sorted keys and compact separators). Public-key fingerprints are separately pinned in protected runtime environment variables. Public keys stored in the workspace are not trust anchors by themselves.

## Protected environment trust anchors

Set these fingerprints through the protected local secret store or CI environment; never place private signing keys or fingerprints in a user-controlled dataset. The active worker environment must also set `BUDDY_TRAINING_WORKER_ID`, `BUDDY_TRAINING_ATTESTATION_ID`, and `BUDDY_TRAINING_RUNTIME_SHA256` (JSON mapping) to values supplied by the trusted worker attestor. The gate compares these live values to the signed attestation so a valid attestation cannot be replayed on a different worker or runtime:

- `BUDDY_TRAINING_DATASET_PUBLIC_KEY_SHA256`
- `BUDDY_TRAINING_TICKET_PUBLIC_KEY_SHA256`
- `BUDDY_TRAINING_COMPUTE_PUBLIC_KEY_SHA256`
- `BUDDY_TRAINING_WORKER_PUBLIC_KEY_SHA256`
- `BUDDY_TRAINING_WORKER_POLICY_PUBLIC_KEY_SHA256`

The readiness config is JSON with a `paths` object containing these relative paths: `dataset_manifest`, `dataset_signature`, `dataset_public_key`, `training_data`, `private_holdout`, `ticket`, `ticket_signature`, `ticket_public_key`, `compute_lease`, `compute_signature`, `compute_public_key`, `worker_attestation`, `worker_signature`, `worker_public_key`, `worker_policy`, `worker_policy_signature`, and `worker_policy_public_key`.

The public-key files may be checked into a protected, reviewed trust directory, but their SHA-256 fingerprints must be supplied independently through the protected environment above. Artifact paths reject absolute paths, traversal, symlinks, and paths outside the workspace.

## Pre-flight

```bash
python scripts/check_training_readiness.py \
  --target-id <canonical-target-id> \
  --config <relative-readiness-config.json> \
  --source-commit-sha <40-character-commit-sha> \
  --estimated-cost-usd 0.00 \
  --estimated-gpu-hours 0.01
```

Exit code `0` means all five checks passed for the supplied target, source commit, and estimated resource request. Exit code `1` means blocked. It does not start training.

## Trainer enforcement

`stages/05_model_foundry/train_weights.py` now requires `--readiness-config`, positive `--estimated-cost-usd`, and positive `--estimated-gpu-hours` whenever `--execute` is supplied. It evaluates the five checks before any optimizer steps. Existing Foundry Ed25519 dataset-manifest and run-ticket checks remain in place; this gate adds target-specific private-holdout, compute-lease, and worker-attestation enforcement rather than replacing those controls.

Example guarded execution (after all artifacts and trust anchors are provisioned):

```bash
python stages/05_model_foundry/train_weights.py \
  --stage pretrain \
  --manifest <signed-dataset-manifest.json> \
  --signature <dataset-manifest.sig> \
  --public-key <dataset-public-key.pem> \
  --recipe <target-recipe.json> \
  --tokenizer <verified-tokenizer-dir> \
  --run-ticket <foundry-run-ticket.json> \
  --run-ticket-signature <foundry-run-ticket.sig> \
  --run-ticket-public-key <foundry-ticket-public-key.pem> \
  --expected-commit-sha <40-character-commit-sha> \
  --model-id <canonical-target-id> \
  --division-id <canonical-division-id> \
  --backbone-id <backbone-id> \
  --backbone-revision <40-character-backbone-revision> \
  --max-token-budget <approved-token-budget> \
  --readiness-config <relative-readiness-config.json> \
  --estimated-cost-usd <approved-cost-estimate> \
  --estimated-gpu-hours <approved-gpu-hour-estimate> \
  --execute --authorize-weight-updates \
  --authorization-reference <independent-owner-approval-reference>
```

The five-gate ticket and the existing Foundry run ticket are distinct controls. No bootstrap script is provided that self-approves a dataset, mints a ticket, claims a free compute lease, or self-attests an isolated worker. Those artifacts must be issued by the appropriate trusted authority. A missing authority, signature, quota, holdout, runtime hash, or approval keeps the job blocked.

## Target fleet

Use the canonical target ID from the 120-target registry: 65 independent 54,342,144-parameter MasterBot models plus 55 separate domain models. Each target must have its own dataset authorization, private holdout, ticket, compute lease, and training evidence. A green contract test does not mean any target has been trained or has a checkpoint.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/render_buddy_training_readiness.py](tools/render_buddy_training_readiness.py)
- [server/buddy-model-route-gate.ts](server/buddy-model-route-gate.ts)
- [shared/personal-buddy-training-contract.ts](shared/personal-buddy-training-contract.ts)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-model-route-gate.test.ts](tests/buddy-model-route-gate.test.ts)
- [tests/test_render_buddy_training_readiness.py](tests/test_render_buddy_training_readiness.py)
