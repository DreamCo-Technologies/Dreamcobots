# Full System Certification and holdout validation

## What Full System Certification proves

The `.github/workflows/full-system-certification.yml` workflow is a commit-scoped CI acceptance run. It performs a clean dependency install, refreshes generated contracts, runs policy tests, reconstructs and audits the bot fleet, checks declared runtime connections, creates sandbox plans, runs fleet end-to-end checks, measures speed and deterministic accuracy, audits trusted code and dependencies, bootstraps an ephemeral CI database, smoke-tests the built runtime, runs production verification, and uploads a certification receipt plus logs.

A green workflow means those steps completed successfully for the exact workflow commit and its CI environment. A fully certified receipt additionally requires an HTTP 200 readiness probe with `application_ready=true` (a healthy liveness endpoint alone is insufficient), zero release blockers, and valid hash-pinned probe receipts for every declared runtime connection. The PR gate rejects `core_certified_external_connection_gaps` even when all repository-controlled tests pass. It does not, by itself, prove that every external provider is connected in production, that every service is deployed, that every model has been trained, or that every division has passed a real private holdout evaluation. The receipt's status, release blockers, runtime-connection evidence and environment-specific truth boundary remain authoritative.


## Runtime connection evidence collection

Run this repository-owned, dependency-free **sandbox** probe from a clean committed checkout:

```sh
python3 tools/audit_runtime_connections.py --probe-local-sandbox
```

It opens a fresh ephemeral loopback-only HTTP server, invokes the genuine local bridge health handler, requires HTTP 401 without or with a wrong session and HTTP 200 for the newly generated in-memory session, checks the health schema, empty audit and denial of non-health GET/HEAD/POST routes, then shuts the bridge down. No app launch, device handoff, credential storage, or external request is involved. The returned candidate points to an actual SHA-256-bound `sandbox` JSON receipt under `artifacts/telemetry/runtime-probes/`. Review and admit the candidate separately; the command never writes `config/runtime-connection-evidence.json`, never emits a production receipt, and cannot clear the production connection gate. A nonzero exit means evidence was not admitted. Do not treat a successful sandbox probe as proof of a user-owned device connection.

The three declared production connections need distinct authorized live evidence:

- **GitHub:** the repository owner's selected-repository GitHub App installation/session and a read-only authenticated production probe. The public fallback in `GET /api/github/status` is not proof of an authenticated installation.
- **Local device:** an owner-authorized bridge on the actual target computer, with a live ephemeral session and authenticated read-only health probe. The isolated sandbox probe above is not this authorization.
- **Custom app/API:** the owner must select a real documented endpoint and restricted service identity/vault reference. The catalog's `example.com` URL is only a placeholder; a plan or generic HTTP response does not establish a connected app.

Missing prerequisites remain blocked; no token, session secret, private response body, or invented connection evidence belongs in any committed receipt. Existing Full System Certification gates remain unchanged.

## Holdout validation layers

DreamCo has separate, deliberately isolated validation layers:

1. **Deterministic partitioning.** `stages/05_model_foundry/guardrails.py` assigns records by SHA-256 task ID bucket: 00–89 train, 90–94 validation, 95–99 holdout. Holdout reads must be requested alone; training shard manifests explicitly exclude both test and holdout.
2. **Signed data authorization.** Foundry reads require an Ed25519-signed manifest, trusted public key, rights/approval metadata, content hashes, and division-scoped records. Holdout data cannot be mixed into train or validation reads.
3. **Actual model evaluation.** `stages/05_model_foundry/run_holdout_eval.py` performs local-only inference using the selected division's tokenizer and checkpoint. It requires network namespace isolation, a matching checkpoint division ID, the signed holdout manifest and exact holdout rows. Its report binds the checkpoint, tokenizer, manifest, benchmark suite and evaluation configuration by SHA-256.
4. **Independent report validation.** `stages/05_model_foundry/eval_holdout.py` checks baseline and candidate reports against the exact signed holdout task IDs, manifest and benchmark-suite hashes. It requires matching evaluation configuration and tokenizer, complete task coverage, valid checkpoint hashes, and no metric regressions. It validates evidence; it does not itself run inference or certify legal rights. The validator also rejects reports unless they explicitly attest that network access was denied, the isolated network namespace was verified, and the private holdout was never used for training.
5. **Private DatasetHub benchmark jobs.** `buddy/datasets/private_holdout_jobs.py` and `private_holdout_runner.py` require a separately registered evaluation-only dataset, verified rights/privacy status, training exclusion, correct MasterBot ownership, explicit compute approval, immutable candidate revisions and license evidence. The result explicitly reports that safety evaluation was not run and that production promotion is false.

## What the certification workflow tests

The Full System Certification workflow runs the offline contract tests for Foundry split isolation and private DatasetHub holdout jobs. These tests verify authorization, isolation, tamper detection, complete task coverage and report contracts without requiring private evaluation data or downloading model weights.

These are **contract tests**, not a real training or model-inference run. A successful unit test cannot be presented as a trained checkpoint or a passed holdout benchmark. A real holdout receipt requires the signed dataset, approved compute, immutable checkpoint and tokenizer artifacts, baseline and candidate inference reports, and independent report validation.

## Model status and promotion rules

Keep `SPECIFIED_NOT_TRAINED` for models that have only an approved architecture, registry record, curriculum or training recipe. Keep `PLANNED_PATHS_NOT_CREATED` for planned artifact locations that do not yet contain verified artifacts. Do not promote either state because a recipe, path, fixture, CI workflow or unit test exists.

A model may advance only with real evidence: a rights-cleared signed dataset manifest; an authorized training run; an immutable checkpoint and tokenizer with verified hashes and exact parameter count; baseline and candidate validation; a complete independent holdout report; safety/privacy and capability evaluation; independent review; and explicit production approval. Training and holdout evaluation remain separate, and passing one domain holdout does not establish broad capability or production readiness.

## Fail-closed interpretation

- Missing, unsigned, stale, incomplete or mismatched evidence is a blocker, not a pass.
- A CI certification receipt is tied to its exact commit and environment.
- Holdout prompts, references and generated answers must not be copied into public CI artifacts or aggregate reports.
- Holdout evaluation does not start training and does not automatically promote or deploy a model.
- Production certification still requires the separate deployment, live observability, backup/restore, rollback, security, cost and owner-approval evidence required by the production gate.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_full_system_certification.py](tools/build_full_system_certification.py)
- [tools/certify_full_system.py](tools/certify_full_system.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
