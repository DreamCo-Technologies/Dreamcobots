# CAP-11 Phase 1 — Consent policy and encrypted identity vault

This change introduces a security primitive for the DreamCo Media Studio. It is deliberately not a media-generation claim.

## What this phase implements

- Tenant-scoped SQLite consent records bound to a specific asset, modality, owner, purpose, operation, expiry, and commercial permission.
- Single-use, expiring HMAC-signed collaborator invite tokens. The database stores a nonce digest rather than the bearer token.
- Invite acceptance bound to an authenticated subject ID supplied by the server-side authentication layer.
- Mandatory injected consent and liveness attestation verifiers. Missing verifiers fail closed; a browser-supplied checkbox or boolean is not accepted as proof.
- Scope-reduction only: a collaborator cannot approve purposes, operations, or commercial rights beyond what the inviter requested.
- AES-256-GCM encryption for stored identity blobs, with tenant/asset/name authenticated as associated data.
- Owner-only revocation and deletion, tenant isolation, and a hash-chained HMAC audit ledger.
- Tests for invite replay, scope escalation, verifier absence, authorization, expiry, revocation, tenant isolation, ciphertext, deletion, and audit tampering.

## Integration contract

The authenticated API layer must derive `authenticated_subject_id` from a verified session or identity provider. Never accept a user ID from request JSON as the principal.

The API layer must inject real verifiers for identity-bound consent and liveness. The callbacks must validate signed attestations from trusted enrollment/authentication components. Do not implement them as `lambda *_: True`, trust a client-side checkbox, or treat possession of an invite link as identity proof.

Every operation must call `authorize` before loading model weights or decrypting identity material. Use exact operation names: `enroll`, `generate`, `train`, `share`, `export`. Use the exact project purpose: `movies`, `commercials`, `music`, or `social`.

## Security limitations and follow-up work

- The master key must be provisioned and rotated by a secret manager or OS keychain. This module refuses missing/weak keys but does not itself manage key rotation.
- SQLite WAL files, backups, filesystem snapshots, and database copies require OS-level encryption and retention controls. Deleting a row is not a guarantee of physical media sanitization.
- Consent/liveness verification is an integration boundary, not a built-in identity provider. Production enrollment remains disabled until trusted verifiers and authenticated API wiring are installed and tested.
- This module does not generate embeddings, clone voices, generate faces, create music, render video, or certify commercial ownership.
- Commercial licensing remains a separate model-, checkpoint-, dataset-, dependency-, and output-level rights review.

## Acceptance status

Phase 1 implementation is proposed for review. Repository CI must execute its tests before this phase can be marked repository-tested. Sandbox, integration, live, and production approval remain pending.
