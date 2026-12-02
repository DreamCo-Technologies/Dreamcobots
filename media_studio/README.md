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

The optional FastAPI service is intentionally limited to the consent ledger. It
does **not** expose biometric uploads/enrollment, neural inference, storyboard
rendering, commercial ownership certificates, or MP4 exports: the current
repository has research architectures and no production-validated model or
project/rights service. Readiness reports this limitation explicitly.

Install and run from the repository root:

```bash
python -m pip install -e "./media_studio[server]"
export DREAMCO_MEDIA_STUDIO_MODE=consent-only
export DREAMCO_VAULT_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export DREAMCO_API_TOKEN_HMAC_HEX="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export DREAMCO_CONSENT_DB="$PWD/data/consent_vault.db"
export DREAMCO_EMBEDDINGS_DIR="$PWD/data/embeddings"
uvicorn media_studio.server.app:app --host 127.0.0.1 --port 8000
```

**Important:** generate each secret once, store it in a secrets manager, back it
up securely, and do not regenerate it on every restart. The vault key must remain
stable or existing HMAC records will no longer verify. The API token key must
match the trusted identity issuer. Never commit either secret. The example above
is for first-time local setup only.

Protected routes require a signed HMAC bearer token issued by the trusted
identity service. Its JSON claims must include `sub`, `tenant_id`, `projects`,
`scopes`, `iss`, `aud` (`dreamco-media-studio`), `iat`, and `exp`.
Tokens are limited to 12 hours; project IDs are namespaced by authenticated
tenant before entering the current project-scoped SQLite ledger. Required scopes
are `consent:invite` and `consent:revoke`. The API never accepts identity or
tenant ownership from custom request headers.

The invite endpoint returns the bearer invite token once with no-store headers;
delivery is caller-managed. There is no public invite redemption or biometric
enrollment endpoint until authenticated collaborator UX and trained, evaluated
extractors are integrated. Bind to loopback by default. A public deployment
additionally requires TLS, trusted-proxy configuration, rate limiting, request
logging that redacts tokens, backup/restore testing, and an external identity
issuer. The current vault uses HMAC for integrity, not encryption at rest.

Run the API contract tests with:

```bash
python -m pip install -e "./media_studio[server,test]"
python -m pytest media_studio/tests -q
```
