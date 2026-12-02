## Authenticated CAP-11 API (consent-only)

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
