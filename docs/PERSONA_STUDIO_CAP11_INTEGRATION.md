# Persona Studio: application integration and production gates

## Implemented application path

The customer-facing application uses the canonical Express application and its existing signed OAuth session:

- `GET /api/buddy/persona-studio` loads the signed-in owner's default profile.
- `PUT /api/buddy/persona-studio` validates and saves that profile using the existing PostgreSQL `command_center_records` table.
- Both routes derive ownership from `getAuthenticatedOAuthIdentity(req)`; clients cannot supply an owner ID.
- Writes require same-origin validation and are rate limited.
- Standard chat, streaming chat, and the existing audio chat route pass the owner's compiled preferences as a separate user-level context message; they are not elevated into the system prompt.
- Preferences are serialized as untrusted data in a separate user-level message, not elevated into system/developer authority; higher-priority policy, safety, privacy, and permissions remain authoritative.
- The Personal AI Builder mounts the Persona Studio controls and displays the actual account/save state.
- The profile includes a validated built-in audio voice preset (Alloy, Echo, Fable, Onyx, Nova, or Shimmer), applied by the existing audio chat route.

This app currently has an OAuth `ownerId`, not a verified multi-tenant membership model. The Express implementation therefore enforces per-owner isolation and does not invent tenant IDs.

## Python CAP-11 media registry

The Python registry in `buddy/persona/custom_persona_studio.py` remains the governed foundation for future media references. It supports:

- Bounded personality and communication preferences.
- `SYNTHETIC`, `USER_SELF`, `FAMILY_FRIEND_CONSENTED`, and `OPEN_SOURCE_LICENSED` asset source classes.
- Fail-closed CAP-11 authorization adapter contracts, including revalidation and license/provenance checks.
- Tenant/user-scoped SQLite records and integrity checks.

The Python FastAPI router factory in `buddy/server/persona_studio_api.py` is not mounted in the customer Express application. Do not expose it with placeholder authentication or treat its separate SQLite store as the customer's profile database. The customer profile flow described above uses the Express OAuth session and PostgreSQL.

## Existing Duplex capability and its limits

The repository contains `buddy_os/persona/duplex.py`, which produces conversational text, expression cues, and prosody directives, and `buddy_os/server/duplex_gateway.py`, which exposes a project-token-protected local WebSocket control protocol. The local Buddy OS app mounts that gateway.

The gateway explicitly reports `media_transport: NOT_IMPLEMENTED`. It is a control protocol, not an audio/video streaming service. It is not a multi-tenant public customer endpoint. The Express chat integration currently applies text preferences; it does not connect the customer profile to the local WebSocket gateway or bind custom voice/avatar media.

## ConsentVault encryption hardening

The media identity vault must encrypt embedding bytes before writing them to disk. The accompanying encrypted-vault change uses AES-256-GCM with a random 96-bit nonce, a domain-separated key derived from DREAMCO_VAULT_KEY, and associated data bound to the identity ID and modality. The ledger continues to use HMAC-SHA-256 for metadata integrity; the HMAC is not treated as encryption.

- New face/voice embedding files use the authenticated DCV1 envelope and restrictive file permissions.
- Decryption verifies the AEAD tag before torch.load(weights_only=True) is called.
- Plaintext legacy .pt files are blocked from normal loading. Operators must run the explicit migrate_legacy_plaintext_embeddings() maintenance operation and verify its legacy_plaintext_files_remaining result is zero before enabling the vault.
- The SQLite ledger and embedding directory require restrictive filesystem permissions. The key must come from deployment secret management and must not be committed or written to the database.
- Key rotation, encrypted backups, recovery testing, and secure deletion/retention remain separate operational requirements; AES-GCM at-rest encryption alone does not complete those controls.

## Asset and identity policy

- Family/friend assets require an active CAP-11 grant at save and every retrieval/resolve operation. Revocation and expiry must be rechecked through CAP-11.
- CAP-11 binding must match the exact consent ID, modality, tenant, authenticated requester, and identity owner returned by the consent record; a caller-supplied owner label is never accepted as proof.
- User-self assets must name the authenticated user as owner and carry an active CAP-11 self-enrollment grant.
- Synthetic assets require verified generation provenance.
- Open-source assets require verified provenance, an explicit approved SPDX license, commercial-use permission, and attribution where required. Unknown, copyleft, noncommercial, and unverified packs must be rejected.
- Raw voice/image data must not be stored in the preference record; governed media must use the encrypted media asset path.
- Customer-supplied cultural identity and notes are preferences only. Never infer identity or stereotype a group. They do not override system safety or privacy rules.

The current Express panel intentionally does not accept custom voice/avatar asset IDs. It exposes only the six built-in provider voice presets; these are not cloned or customer-owned voices. Those bindings remain unavailable until the customer authentication identity can be securely mapped to CAP-11's requester/tenant model and the actual encrypted media pipeline is integrated.

## Verification

Focused validation command:

```bash
npm run test:persona-studio
npm run check
```

The repository CI must pass on the exact PR head. Before production activation of custom voice/avatar and full media experiences, the integrating work must additionally demonstrate:

1. A documented owner-to-CAP-11 principal mapping and tenant-membership policy.
2. CAP-11 end-to-end tests for invite acceptance, self-enrollment, scope, expiry, revocation, tampering, and cross-owner separation.
3. A real customer-safe media asset upload/storage path with encryption, access controls, deletion, retention, and audit evidence.
4. A production multi-tenant Duplex transport with authenticated owner/project binding, limits, cancellation, and lifecycle cleanup; do not expose the current project-token gateway as a public customer API.
5. Actual speech synthesis, voice authorization, avatar rendering, and audio/video transport tests. Directive generation alone is not speech or video generation.
6. Frontend save/load/preview tests, accessibility checks, and failure-state coverage.
7. Production key management, encrypted backups, retention/deletion behavior, observability, and incident response.

The profile preference flow is implemented in the application code. The full custom media and production Duplex experience is not yet production-ready and must remain disabled until these gates are evidenced.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/persona/custom_persona_studio.py](../buddy/persona/custom_persona_studio.py); focused test: [tests/test_custom_persona_studio.py](../tests/test_custom_persona_studio.py).
- Component: [buddy_os/persona/duplex.py](../buddy_os/persona/duplex.py); focused test: [tests/test_buddy_duplex_persona.py](../tests/test_buddy_duplex_persona.py).
