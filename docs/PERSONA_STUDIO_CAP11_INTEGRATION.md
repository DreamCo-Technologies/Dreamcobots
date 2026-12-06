# Persona Studio integration and production gates

## What this change provides

- A tenant- and user-scoped SQLite registry for seven bounded personality traits, language/dialect, region, customer-directed cultural presentation, communication preferences, catchphrases, and boundaries.
- Four asset source types: synthetic, authenticated user's own asset, family/friend with active CAP-11 grant, and commercially licensed open-source asset.
- An adapter for the existing `media_studio.core.consent_policy.ConsentPolicyStore`.
- An authenticated FastAPI router factory. It deliberately does not trust `X-Tenant-ID` or `X-User-ID` headers and has no permissive default authentication dependency.
- A fail-closed Duplex resolution endpoint that returns HTTP 503 until the host supplies a real Duplex engine factory.

## CAP-11 setup

The existing CAP-11 store now recognizes the explicit `persona` purpose. Initialize the existing `ConsentPolicyStore` with the production key and trusted consent/liveness verifiers already required by that store. Do not use browser booleans, self-attested callback stubs, development keys, or an unverified identity service.

Build the registry with the adapter:

```python
from buddy.persona.custom_persona_studio import CustomPersonaStudio
from buddy.server.persona_studio_api import consent_policy_authorizer

studio = CustomPersonaStudio(
    db_path=persona_database_path,
    consent_authorizer=consent_policy_authorizer(cap11_store),
)
```

The adapter checks the active authorization record returned by CAP-11 and pins both consent ID and modality. CAP-11's authenticated requester, tenant, asset, purpose, operation, expiry, revocation, and integrity checks remain authoritative.

## FastAPI mounting requirement

The host must supply an authentication dependency that returns `AuthenticatedPrincipal` from a verified session/JWT or equivalent trusted server-side identity. The host must also supply a studio dependency and a Duplex engine factory that uses the repository's actual runtime interfaces.

```python
from buddy.server.persona_studio_api import create_persona_studio_router

app.include_router(create_persona_studio_router(
    principal_dependency=verified_principal_dependency,
    studio_dependency=persona_studio_dependency,
    duplex_engine_factory=verified_duplex_engine_factory,
))
```

Do not implement these dependencies by reading tenant/user IDs from request headers or request JSON. Do not mount the router with placeholder dependencies. If authentication, CAP-11, or the Duplex runtime is unavailable, keep the feature unavailable rather than weakening the gate.

## API

- `POST /api/buddy/persona/profiles` — create/update a profile for the authenticated owner.
- `GET /api/buddy/persona/profiles` — list only the authenticated owner's profiles.
- `GET /api/buddy/persona/profiles/{persona_id}` — retrieve only the authenticated owner's profile.
- `POST /api/buddy/persona/resolve-duplex` — revalidate current asset governance and resolve through the injected runtime. Returns 503 when the engine factory is not configured.

## Asset policy

- Family/friend assets require an active CAP-11 grant at save and every retrieval/resolve operation. Revocation and expiry are rechecked through CAP-11.
- User-self assets must name the authenticated user as owner and carry an active CAP-11 self-enrollment grant.
- Synthetic assets require verified generation provenance.
- Open-source assets require verified provenance, an explicit approved SPDX license, commercial-use permission, and attribution where required. Unknown, copyleft, noncommercial, and unverified packs are rejected.
- Raw voice/image data is not stored in this preference registry; store governed media through the existing encrypted media asset path.
- Customer-supplied cultural identity and notes are preferences only. Never infer identity or stereotype a group. They do not override system safety or privacy rules.

## Verification

Run in the repository's supported Python environment:

```bash
pytest -q --disable-socket tests/test_custom_persona_studio.py
pytest -q --disable-socket media_studio/tests/test_consent_policy.py
```

Before production enablement, the integrating PR must additionally demonstrate:
1. Real authenticated principal dependency and negative tests for forged tenant/user headers.
2. CAP-11 end-to-end tests for invite acceptance, consent scope, expiry, revocation, tampering, and tenant separation.
3. Actual Duplex engine construction and voice/avatar binding tests against the repository's implementation.
4. Frontend save/load/preview tests and accessibility checks.
5. Production key management, encrypted database/storage backups, retention/deletion behavior, and operational audit monitoring.

This change is a registry/API foundation, not a production activation attestation. Do not label Persona Studio production-ready until all integration gates above pass.
