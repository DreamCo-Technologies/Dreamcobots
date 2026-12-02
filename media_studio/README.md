# DreamCo Media Studio

Local-first PyTorch research foundation for DreamCo's Stage 1 voice/identity, Stage 2 visual/video, and Stage 3 music workflows. This package is intentionally separate from Buddy's runtime and remains an experimental capability until real-data training, evaluation, rights checks, and production inference are independently evidenced.

## Included

- Consent-vault foundation with project-scoped records, single-use invite tokens, revocation, HMAC integrity, and embedding-file integrity checks.
- Face and speaker encoder, acoustic model, image VAE/DiT, video network, lip-sync network, and mel/F0 music-composer architectures.
- Rights-aware local dataset preparation for voice, music, and video keyframes.
- Fail-closed Stage 1 and research-only Stage 2/3 training entry points.
- SHA-256-anchored checkpoint loading and runtime status/reload hooks.
- Native MP4 assembly using local PyAV/FFmpeg libraries with H.264/AAC read-back verification; no shell subprocess or hosted media API.
- Focused CPU contract tests and GitHub Actions workflow.
- One-command local bootstrap, test, and safe GitHub publication script.

## Honest capability status

These are model architectures and training workflows, **not pretrained production models**. Dataset preparation does not grant rights or consent. A source is training-eligible only when its sidecar records the required authorization and provenance. Training outputs must be evaluated and checkpoint hashes independently trusted before inference is enabled.

The Stage 2/3 trainer is research-only. It does not establish temporal lip-sync quality, production face generation, or finished music generation. The current work does not claim a production vocoder or production-ready movie pipeline.

## One-command setup and publish

From this directory (`media_studio/` inside the canonical Dreamcobots repository), run:

```bash
bash scripts/init_and_push.sh
```

The script creates missing package directories without overwriting existing files, creates/uses `.venv`, installs CPU-matched PyTorch packages and media/test dependencies, installs the package, runs `pytest tests -q`, and then publishes the standalone package to `DreamCo-Technologies/dreamco-media-studio`. It requires an authenticated GitHub CLI (`gh auth login`) with permission to create repositories in the DreamCo-Technologies organization.

**Safety defaults:** the remote repository is created private if it does not exist; use `--public` only if public release is intended. The script never force-pushes, refuses to replace an unrelated `origin`, and stops if an existing remote history cannot be fast-forwarded. Use `bash scripts/init_and_push.sh --skip-push` for local setup and tests only. Personal media, biometric vaults, datasets, checkpoints, secrets, and generated renders are excluded by `.gitignore`.

The canonical source of truth remains `DreamCo-Technologies/Dreamcobots`; this script creates a separate extractable repository only when explicitly run by an authenticated owner. It does not change the current GitHub repository or create the remote during PR review.

## Data preparation

Put locally held, authorized media under:

```text
raw_media/
  voice/<speaker>/*.{wav,flac,mp3}
  music/<genre>/*.{wav,flac,mp3}
  videos/*.{mp4,mov,mkv,avi}
```

Add the corresponding rights/consent metadata required by the dataset policy before preparing training samples. Then run from the repository root:

```bash
python -m media_studio.training.prepare_datasets --help
```

Preparation writes normalized 24 kHz audio, labeled music segments, video keyframes, and a provenance manifest. A prepared manifest is not a training approval or a training result.

## Training and checkpoints

Install the media extras and test dependencies in the repository's supported environment, then run the Stage 1 and Stage 2/3 commands documented in `docs/DATASETS_CHECKPOINTS_AND_EXPORT.md`. Checkpoints are loaded only when their SHA-256 matches a separately trusted digest and their keys, tensor shapes, and values pass validation. Do not place trust digests beside untrusted checkpoint files.

## Install and tests

```bash
python -m pip install -e '.[media]'
python -m pip install pytest
python -m pytest tests -q
```

MP4 export requires compatible local PyAV, H.264, and AAC codec support. If the encoders or read-back verification are unavailable, export fails rather than reporting a silent or partial file as a successful audiovisual render.

## Consent and security

- HMAC is integrity/authenticity protection, **not encryption at rest**.
- Protect the SQLite ledger, embedding files, keys, backups, and local device with OS-level access controls and encryption.
- A bearer invite token is not proof of a friend's legal identity; use an authenticated session and an explicit, informed consent action.
- Consent is revocable and project-scoped in this foundation. Do not infer consent from possession of media or from a requester-supplied flag.
- The unauthenticated webcam/microphone FastAPI server and public-network listener from the proposal are deliberately not included. They require authenticated accounts, CSRF/origin controls, private binding, upload limits, rate limits, and explicit consent UX before implementation.


## Authenticated CAP-11 API

The optional FastAPI service is currently a **consent-ledger API only**. It does
not expose biometric uploads/enrollment, neural inference, storyboard rendering,
commercial ownership certificates, or MP4 exports. The repository currently
contains research architectures, not production-validated generation models or
the complete project/rights service required to safely expose those operations.
Setting the API to `production` therefore fails startup; only `consent-only`
mode is supported.

Install from the repository root:

```bash
python -m pip install -e "./media_studio[server]"
export DREAMCO_MEDIA_STUDIO_MODE=consent-only
export DREAMCO_VAULT_KEY="$(cat /secure/path/media-studio-vault-key.txt)"
export DREAMCO_TOKEN_ISSUER="your-trusted-identity-issuer"
export DREAMCO_TOKEN_AUDIENCE="dreamco-media-studio"
export DREAMCO_AUTH_PUBLIC_KEY_PEM="$(cat /secure/path/identity-public.pem)"
export DREAMCO_ALLOWED_HOSTS="127.0.0.1,localhost"
export DREAMCO_CONSENT_DB="$PWD/data/consent_vault.db"
export DREAMCO_EMBEDDINGS_DIR="$PWD/data/embeddings"
uvicorn media_studio.server.app:app --host 127.0.0.1 --port 8000
```

Generate the vault key once, before first startup, and store it securely:

```bash
python -c 'import secrets; print(secrets.token_hex(32))' > /secure/path/media-studio-vault-key.txt
chmod 600 /secure/path/media-studio-vault-key.txt
```

Do not repeat this generation command on restarts; doing so would make existing vault records unverifiable.

Generate an RSA keypair in the trusted identity service, not on the API host:

```bash
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out identity-private.pem
openssl pkey -in identity-private.pem -pubout -out identity-public.pem
```

Keep the private key exclusively with the identity issuer. The Media Studio API
receives only the public key and verifies standard RS256 JWTs. Required claims
are `sub`, `tenant_id`, `projects`, `scopes`, `iss`, `aud`,
`iat`, and `exp`. Tokens must be issued by the configured issuer, target the
configured audience, and have a lifetime no longer than 12 hours. The issuer
must populate project grants and scopes from its own authorization database;
the API does not trust tenant or user IDs supplied in request headers.

The vault key must be generated once, stored in a secrets manager, backed up
securely, and kept stable across restarts. Rotating it requires a deliberate
migration of existing record and audit signatures. Never regenerate it on
startup or commit it to the repository. The SQLite database and embedding
directory are restricted to the service account; HMAC is integrity protection,
not encryption at rest.

The API enforces an explicit host allowlist and a 64 KiB request-body limit.
It binds to loopback in this example. Before any public deployment, add TLS,
a trusted proxy configuration, distributed rate limiting, token-redacting
request logs, backup/restore testing, key rotation procedures, and monitoring.
Do not expose the consent API directly to the public internet.

The vault maintains HMAC-authenticated identity records and an ordered,
HMAC-linked consent audit log. The chain detects event edits and reordering,
but a database administrator able to replace the entire database could truncate
the chain; production-grade truncation detection requires anchoring the latest
chain hash in an independent trusted store.

Pre-upgrade vaults containing identities or invites without matching audit
events, or identity signatures from the previous encoding, deliberately fail
readiness. The service does not silently bless legacy records. Preserve a
verified backup and key; legacy data needs an explicit owner-reviewed migration
or re-enrollment before this API can use that ledger. The nightly workflow attests its
evidence files using GitHub artifact attestations. A local SHA-256 manifest is
an integrity manifest, not a digital signature.

The only protected API operations currently available are project-scoped
invite issuance at `POST /v1/projects/invites` and owner/project-scoped consent
revocation at `POST /v1/consent/revoke`. A project invite is not a consent grant:
it does not authorize voice or likeness use. Invite tokens are returned once
with `Cache-Control: no-store`; delivery remains the caller's responsibility.
There is no public invite acceptance, purpose-scoped consent grant, or
biometric enrollment endpoint yet. Every readiness response reports
`production_ready: false` and `model_inference_enabled: false`.

Run the API and Media Studio contract tests with:

```bash
python -m pip install -e "./media_studio[media,server,test]"
python scripts/cap11_media_server_audit.py
```

## Model checkpoint lock verification

The repository includes a verification-only lockfile checker at
`scripts/fetch_and_verify_weights.py`. It does not download model files. A
lockfile must pin immutable repository commit revisions, list every required
file with its byte size and SHA-256 digest, include a signed license-review
record, and carry an Ed25519 signature. The verifier reads the
`DREAMCO_WEIGHTS_LOCK_PUBLIC_KEY_PEM` repository Actions variable and checks
files relative to the lockfile directory. The matching private signing key must
remain with the authorized owner; never store it in GitHub Actions or the repo.
The signature proves that the configured key signed the metadata, not that the
license assessment is legally correct. Review each upstream license separately.

Until a signed lockfile and its public-key variable exist, nightly evidence
reports model-weight verification as `NOT_EVALUATED`; it does not imply that
model checkpoints are installed, licensed, or production-ready. Downloading
weights remains disabled until the model registry and license approvals are
reviewed and signed.

## Browser consent console

The optional browser console is served from the same FastAPI origin at `/`. It
supports only the API operations that are currently implemented: checking
consent-ledger readiness, creating a single-use collaborator invite token, and
revoking an identity record. The bearer token is held in page memory only; it
is not written to local or session storage. The console does not create a
public invite-acceptance link and does not upload voice or face media.

The following remain deliberately unavailable: biometric enrollment,
collaborator invite redemption, music/video generation, storyboards, commercial
ownership certificates, and MP4 export. A 404 for those routes is an intentional
fail-closed boundary, not a missing UI feature.

## Consent-only Docker deployment

This image runs the authenticated consent API only. It uses CPU PyTorch for the
vault's tensor contract; it does not contain CUDA, FFmpeg, pretrained model
weights, or media-generation routes. It binds to loopback on the host and runs
as an unprivileged user with a read-only container filesystem, dropped Linux
capabilities, mounted secrets, and a persistent local data directory.

Create a stable vault-key file and a public key from the trusted identity
issuer. Keep the corresponding private signing key with the identity issuer;
never mount it into this service. The vault key must be backed up securely and
must not be regenerated on each launch.

Example from the repository root (replace the issuer and secret paths):

```bash
umask 077
mkdir -p media_studio/secrets media_studio/data
openssl rand -hex 32 > media_studio/secrets/vault-key
# Copy the identity issuer's PUBLIC key to this path; do not generate or copy
# the issuer's private signing key into the Media Studio host.
cp /secure/path/identity-public.pem media_studio/secrets/identity-public.pem
sudo chown 10001:10001 media_studio/secrets/vault-key media_studio/secrets/identity-public.pem
sudo chmod 400 media_studio/secrets/vault-key media_studio/secrets/identity-public.pem
sudo chown -R 10001:10001 media_studio/data
chmod 700 media_studio/data

export DREAMCO_VAULT_KEY_FILE_HOST="$PWD/media_studio/secrets/vault-key"
export DREAMCO_AUTH_PUBLIC_KEY_FILE_HOST="$PWD/media_studio/secrets/identity-public.pem"
export DREAMCO_TOKEN_ISSUER="https://your-trusted-identity-issuer"
export DREAMCO_TOKEN_AUDIENCE="dreamco-media-studio"
docker compose -f media_studio/docker-compose.yml up --build -d
```

Open `http://127.0.0.1:8000/`. The Compose file publishes no non-loopback
host interface. The secret files must be readable by container UID 10001, and
the data bind mount must remain writable by UID/GID 10001. On rootless Docker
or Docker Desktop, verify the host-to-container UID mapping and apply an
equivalent ACL or secret-mount mechanism before starting. The container health check uses `/readyz`, so an invalid
vault or audit chain leaves it unhealthy rather than reporting readiness.

The vault currently uses HMAC for record/audit integrity; HMAC is **not
encryption at rest**. Protect the host volume with encrypted storage and secure
backups. The browser console is not an identity provider: users must obtain
short-lived RS256 tokens from the configured issuer. Do not expose this
development Compose deployment directly to the public internet. Public
deployment still requires TLS, a trusted proxy, rate limiting, monitoring,
backup/restore validation, and a reviewed key-rotation procedure.
