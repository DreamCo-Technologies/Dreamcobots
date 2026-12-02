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
export DREAMCO_VAULT_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export DREAMCO_TOKEN_ISSUER="your-trusted-identity-issuer"
export DREAMCO_TOKEN_AUDIENCE="dreamco-media-studio"
export DREAMCO_AUTH_PUBLIC_KEY_PEM="$(cat /secure/path/identity-public.pem)"
export DREAMCO_ALLOWED_HOSTS="127.0.0.1,localhost"
export DREAMCO_CONSENT_DB="$PWD/data/consent_vault.db"
export DREAMCO_EMBEDDINGS_DIR="$PWD/data/embeddings"
uvicorn media_studio.server.app:app --host 127.0.0.1 --port 8000
```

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
directory are restricted to the service account; HMAC is integrity protection,
not encryption at rest.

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
events, or identity signatures from the previous encoding, deliberately fail
readiness. The service does not silently bless legacy records. Preserve a
verified backup and key; legacy data needs an explicit owner-reviewed migration
or re-enrollment before this API can use that ledger. The nightly workflow attests evidence files using
GitHub artifact attestations. A local SHA-256 manifest is not a digital
signature.

The only protected API operations currently available are project-scoped,
single-use collaborator invite creation and owner/project-scoped consent
revocation. Invite tokens are returned once with `Cache-Control: no-store`;
delivery remains the caller's responsibility. There is no public invite
redemption or biometric enrollment endpoint. Every readiness response reports
`production_ready: false` and `model_inference_enabled: false`.

Run the API and Media Studio contract tests with:

```bash
python -m pip install -e "./media_studio[media,server,test]"
python scripts/cap11_media_server_audit.py
```
