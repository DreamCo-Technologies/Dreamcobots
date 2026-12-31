# Authenticated CAP-11 API (consent-only)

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

For container or secret-manager deployments, use mounted secret files instead
of exporting secret contents into environment variables:

```bash
export DREAMCO_VAULT_KEY_FILE="/run/secrets/media-studio-vault-key"
export DREAMCO_AUTH_PUBLIC_KEY_FILE="/run/secrets/identity-public.pem"
unset DREAMCO_VAULT_KEY DREAMCO_AUTH_PUBLIC_KEY_PEM
```

Set only one form for each secret (environment value or file path). Secret
files are size-bounded and read at startup. The included browser consent
console is served from `/`; it uses only the project-invite and consent-revocation
routes documented below. It does not provide public invite redemption,
biometric uploads, media generation, or MP4 export.

Generate the vault key once, before first startup, and store it securely:

```bash
python -c 'import secrets; print(secrets.token_hex(32))' > /secure/path/media-studio-vault-key.txt
chmod 600 /secure/path/media-studio-vault-key.txt
```

Do not repeat this generation command on restarts; doing so would make existing vault records unverifiable.

Generate the RSA keypair in the trusted identity service, not on the API host:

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
directory are restricted to the service account. HMAC protects record integrity. Embedding files
are encrypted at rest with AES-256-GCM; the SQLite database itself is not.

The API enforces an explicit host allowlist and a 64 KiB request-body limit.
It binds to loopback in this example. Before any public deployment, add TLS,
a trusted proxy configuration, distributed rate limiting, token-redacting
request logs, backup/restore testing, key rotation procedures, and monitoring.
Do not expose the consent API directly to the public internet.

The vault maintains HMAC-authenticated identity records and an ordered,
HMAC-linked consent audit log. SQLite triggers reject ordinary update/delete
operations on audit events; HMAC verification detects event edits and
reordering if the triggers are bypassed. Existing identity/invite records must
have matching audit events and valid record signatures before readiness passes.
A database administrator able to replace the entire database could still
truncate the chain; detecting that requires anchoring the latest hash in an
independent trusted store.

Pre-upgrade vaults containing identities or invites without matching audit
events deliberately fail readiness. The service does not silently bless legacy records. Preserve a
verified backup and key; legacy data needs an explicit owner-reviewed migration
or re-enrollment before this API can use that ledger. The nightly workflow attests evidence files using
GitHub artifact attestations. A local SHA-256 manifest is not a digital
signature.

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
