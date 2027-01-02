# Buddy's Eight-Stage Platform — Beginner Guide

This guide describes the one supported lifecycle. It does not claim that a stage,
model, training run, or provider is ready until signed evidence exists.

## Start here

1. Run `python scripts/install_buddy_platform.py --dry-run` to preview the isolated install.
2. Run `python scripts/install_buddy_platform.py` to create `.venv-buddy`, install the declared API dependencies, run `pip check`, and save a package-fingerprint receipt.
3. For offline installation, prepare a trusted wheelhouse and run
   `python scripts/install_buddy_platform.py --offline --wheelhouse wheelhouse`.
4. Set `BUDDY_PLATFORM_HMAC_KEY` to a protected secret of at least 32 bytes.
5. Set `BUDDY_PLATFORM_ADMIN_TOKEN` to a separate protected token of at least 32 bytes.
6. Configure `BUDDY_PLATFORM_APPROVAL_KEYS_JSON` with externally pinned Ed25519 public-key paths and SHA-256 fingerprints.
7. Run from a real Git checkout so the ledger can pin evidence to the exact commit.
8. Start the Buddy API using the repository's existing application command.
9. Open `GET /api/v1/buddy/health`, then `GET /api/v1/buddy/status` with the platform admin token.

Never put signing keys in source files, .env files committed to Git, model artifacts,
logs, screenshots, or public issue comments. Rotate a key through the organization's
secret-management process; changing the key intentionally invalidates verification
of old receipts.

## The eight stages

| Stage | What it does | What blocks it |
|---|---|---|
| 1. Dataset ingestion | Checks allowlisted rights, confined files, hashes, and train/holdout overlap | Missing files, unknown license, leakage |
| 2. Curriculum compiler | Checks 120 unique targets and waves 1–8 | Missing, duplicate, or unassigned targets |
| 3. Repository quality and installer | Verifies the install receipt and dependency health, then parses source and detects unfinished implementation markers | Missing/stale install receipt, dependency check failure, syntax errors, or AST-detected stubs |
| 4. Model registration | Registers an evaluated artifact against its digest | Missing upstream receipts, digest, or minimum evaluation |
| 5. Provider runtime | Resolves only certified models through an approved provider | No signed approval, unsupported backend, or failed probe |
| 6. Security and Code Trust | Scans code before it can be used | Detected credentials or untrusted code |
| 7. Repository test matrix | Runs the required tests for the exact source revision | Any required test failure |
| 8. Full system certification | Verifies all seven upstream stages and all 120 registered targets | Missing, expired, unsigned, or mismatched evidence |

The ledger is append-only: retries create new receipts. A failed attempt cannot erase
a prior failure. The latest valid receipt is used for status; certification verifies
receipt signatures, commit identity, and freshness.

## Five training prerequisites

This platform spine does not replace the existing five-prerequisite gate in
`buddy/training/training_gate.py`. Each model must independently prove authorized
datasets, private holdouts, a signed training ticket, compute authorization, and a
verified worker. No endpoint in this API starts training.

## Beginner-friendly status

- `GET /api/v1/buddy/health`: checks whether the ledger has a real commit identity
  and signing key.
- `GET /api/v1/buddy/status`: returns all eight stage states and recent receipts.
- A blocked API response uses HTTP 423 and explains the missing prerequisite.
- Invalid input uses HTTP 422. Do not bypass a block by editing the SQLite database.

## Production boundary

This first connected control-plane slice supplies the append-only ledger, signed
receipts, core dataset/curriculum/repository/model registration checks, and status
routes. Actual provider inference, private/public object-store policies, signed
download issuance, installer rollback execution, offline package verification,
and the complete publication Golden Suite require their dedicated adapters and
end-to-end environment tests. They must remain NOT READY until those tests pass.


## Connected API routes

All state-changing routes require the `X-Buddy-Platform-Token` header. The status
route also requires it; health is intentionally safe to read without authentication.

- `POST /api/v1/buddy/datasets/ingest`
- `POST /api/v1/buddy/curriculum/compile`
- `POST /api/v1/buddy/repo/inspect`
- `POST /api/v1/buddy/security/scan`
- `POST /api/v1/buddy/training/readiness`
- `POST /api/v1/buddy/models/register`
- `POST /api/v1/buddy/runtime/infer`
- `POST /api/v1/buddy/tests/run`
- `POST /api/v1/buddy/certify`

Local inference requires a one-use Ed25519 approval record bound to the principal,
model, prompt hash, exact Git commit, capability `buddy.model.inference`, and scope
`model_inference`. Approval nonces are consumed in the canonical Buddy evidence DB.
The only runtime used by this route is local Ollama; remote fallback is disabled.

The model hub's separate authenticated WSGI API provides the catalog, tenant-scoped
private artifacts, explicitly approved public publication, signed short-lived
downloads, and OpenAI-compatible local inference. Its `ModelHubWSGI` factory requires
the host to inject real authentication, manifest-signature, rights, and publication
verifiers. Do not wire permissive callbacks or placeholder identities to make it start.


## Local model hub: setup and routes

The model hub is mounted by Buddy OS at /model-hub. It stays live for diagnostics
but reports 503 not_ready until all signing, rights, and local runtime inputs are
configured. This is intentional: missing keys never create a permissive development
mode.

Provision these values through the operating system or secret manager, not Git:

- DREAMCO_MODEL_DOWNLOAD_SIGNING_KEY: at least 32 bytes; signs short-lived download grants.
- DREAMCO_MODEL_HUB_AUTH_KEY: at least 32 bytes; verifies identity bearer tokens.
- DREAMCO_MODEL_HUB_TRUSTED_KEYS_JSON: JSON keyring mapping key IDs to
  public_key_base64, sha256, and roles (model_signing, model_publication).
- DREAMCO_MODEL_HUB_RIGHTS_REGISTRY: path to the reviewed model-rights registry.
- DREAMCO_MODEL_HUB_RIGHTS_REGISTRY_SHA256: exact SHA-256 of that registry.
- DREAMCO_MODEL_HUB_STAGING_ROOT: private local staging folder containing only
  approved artifact files. Registration accepts relative paths inside it.
- Optional: DREAMCO_MODEL_HUB_DATABASE and DREAMCO_MODEL_HUB_STORAGE_ROOT.
- OLLAMA_HOST: loopback URL only; default http://127.0.0.1:11434.

The hash-pinned rights registry uses schema dreamco.model_hub_rights_registry.v1.
Each report must bind a unique report_id, model ID, license, exact artifact SHA-256
list, status APPROVED, and the output of the existing clean-room rights review.
This is an adapter around the existing rights controls, not a replacement for them.
A model is not publishable merely because its source is public or a license string exists.

The model-hub identity bearer token is formed from base64url(JSON claims) and a
base64url(HMAC-SHA256 of the encoded claims), separated by a period. Claims require
audience dreamco-model-hub, subject, future integer expiry, and a roles array.
Organization is optional. Only a token with model_registry_admin may register a model.
The external identity issuer must sign this token using the configured auth key.

Routes:

- GET /model-hub/health/live — process liveness.
- GET /model-hub/health/ready — catalog, storage, local runtime, and Ollama probe.
- POST /model-hub/v1/models/register — signed manifest, rights report, and staged artifacts.
- GET /model-hub/v1/models — models visible to the authenticated subject.
- GET /model-hub/v1/models/{model_id}/revisions/{revision} — immutable manifest details.
- POST /model-hub/v1/models/{model_id}/revisions/{revision}/artifacts/{sha256}/download-grant — short-lived signed grant.
- GET /model-hub/v1/artifacts/{sha256}?token=... — verified artifact bytes.
- POST /model-hub/v1/chat/completions — OpenAI-compatible local inference; no remote fallback.

Private artifacts are stored under subject- or organization-scoped paths. Public artifacts
are visible only after a signed publication approval whose key has the model_publication
role and whose model ID, revision, and manifest digest match. Revisions are immutable.
The API rejects unsafe pickle formats, remote code, path traversal, hash mismatches,
missing rights reports, and unapproved publication.

## Installation, offline mode, and preflight

- Preview setup: python scripts/install_buddy_platform.py --dry-run
- Install in an isolated environment: python scripts/install_buddy_platform.py
- Offline install: python scripts/install_buddy_platform.py --offline --wheelhouse wheelhouse
- Audit without changes: python scripts/master_preflight_repair.py --check
- Repair deterministic catalogs and unique, unambiguous Markdown links:
  python scripts/master_preflight_repair.py --fix

The preflight never resets retry counters, invents Command Center telemetry, marks
models trained, or starts training. Ambiguous Markdown targets are reported for a
human instead of being guessed. Set BUDDY_PREFLIGHT_HMAC_KEY to a protected secret
of at least 32 bytes if the diagnostic receipt must include an HMAC signature;
without it, the receipt explicitly reports SHA-256 integrity only.

A successful preflight is not a production certificate. Full production certification
still requires exact-head CI, all five model-specific training prerequisites, real
training/evaluation evidence, and live environment tests for install, inference,
upgrade, rollback, offline use, and publication.


### Per-target gate behavior

Dataset ingestion writes one signed receipt for each canonical division ID. The curriculum
compiler refuses to run until all 120 exact IDs have their own current PASSED dataset
receipts; a global receipt cannot stand in for a model-specific dataset. Model registration
and provider runtime use the same exact-target rule. The status endpoint reports completed
and expected target counts, so one successful model cannot make the whole fleet appear green.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_training_gate.py](tests/test_buddy_training_gate.py)
