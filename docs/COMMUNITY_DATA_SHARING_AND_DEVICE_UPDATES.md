# Buddy community sharing and dependable updates

## Product contract

Buddy has three independent planes:

1. **Personal Buddy:** user-owned profile, data, memory, tools, workflows, and custom agents. Tenant-isolated and private by default.
2. **Personal extensions:** user-specific capabilities built from that user's authorized data and resources. They remain private unless the owner explicitly contributes them.
3. **Shared Buddy:** reviewed, versioned, reusable capabilities and community knowledge. A user's participation is optional and never required to receive product or security updates.

Receiving updates must never depend on granting data-sharing, analytics, or model-training consent.

## Community contribution consent

Community contribution is a separate, purpose-specific choice. The user must be able to choose individual sources and contribution packages, preview the exact content, select a license, and confirm public release. Controls for personal memory, product analytics, cross-user sharing, foundation-model training, and open-source publication are distinct.

The contribution path is:

1. Select a source and specific content.
2. Verify ownership, license, provenance, and third-party permissions.
3. Classify sensitivity and remove direct identifiers.
4. Reject credentials, raw conversations/transcripts, child data, sensitive personal data, and third-party personal data.
5. Run privacy scanning and human review.
6. Show the exact package, license, destination, and irreversible-publication warning.
7. Obtain a separate final publication confirmation.
8. Publish only the approved package and record a commit/release receipt.
9. Support future revocation, stop future distribution, and issue takedown requests where possible.

The local CommunityContributionLedger stores only owner-scoped metadata, hashes, and a fingerprint of an encrypted-vault reference in SQLite; selected payload content stays in the user's encrypted vault and is supplied transiently for preview/export with a matching SHA-256 check. It enforces explicit opt-ins, independent review, exact-preview confirmation, owner-scoped export, and revocation. It does not upload or publish. An authorized publisher, destination allowlist, UI, authentication, review queue, and end-to-end publication tests remain required for a production community workflow.

### Public release limitations

Public repositories, forks, caches, mirrors, and downloaded archives may persist after revocation. Revocation stops future distribution and initiates takedown workflows; it cannot guarantee deletion of copies already obtained by others. Never promise retroactive removal or model unlearning.

### Community license selection

Require an explicit license for every package. Supported initial identifiers are CC0-1.0, CC-BY-4.0, CC-BY-SA-4.0, MIT, Apache-2.0, and ODbL-1.0. The chosen license must match the asset type and rights. Do not infer that a user owns third-party material merely because they uploaded it.

## Dependable updates across environments

Users receive updates independently of community participation. The update service must support stable, security, and beta channels; a signed manifest; pinned Ed25519 trust roots; package SHA-256 verification; staged installation; compatibility checks; atomic activation; health checks; rollback; and offline signed-bundle import.

- Check for updates at startup when online and at a bounded background interval.
- Respect metered connections, user pause settings, and selected release channel.
- Notify users when new versions are available; major migrations require explicit approval.
- Automatic security installation is a separate opt-in. Users can always receive security notices without enabling automatic installation.
- Keep application packages separate from personal data. Never transmit user content as update telemetry.
- Preserve the last known-good release and recover automatically if a post-update health check fails.
- Offline devices continue using their installed version. They can receive signed bundles through removable media or a local network mirror and verify them without contacting a remote service. A device cannot receive a new remote release while it has no communication path; queue the check until reconnection or allow verified offline import.

The machine-readable policy is config/buddy-update-policy.v1.json; the signed manifest contract is schemas/buddy-update-manifest.schema.json.

## Production acceptance gates

Do not label this complete until all applicable gates have exact-commit evidence:

- Per-user data isolation and cross-tenant denial tests.
- Consent creation, scope changes, expiry, revocation, and audit receipt tests.
- Preview-to-published package equality and content-hash verification.
- PII/secret/sensitive-data red-team tests, including false-negative review.
- Rights and license validation with human reviewer identity.
- Publication destination allowlisting and authentication.
- Takedown queue, status, retries, and evidence.
- Update signature, trust-root rotation, expiry, downgrade, and tamper rejection tests.
- Package hash/size/platform/channel compatibility tests.
- Staged install, interrupted install, rollback, and data-migration recovery tests.
- Offline import and local mirror tests with network disabled.
- Desktop, mobile, workstation, and server integration tests.
- Release notes, SBOM, provenance, signed attestation, and exact-commit CI.

## Current implementation truth

The repository already contains the personal data wallet, conversation-learning governance, local runtime, and release/update documentation. This change adds a local contribution staging ledger and a signed-update manifest/policy contract. It does not claim that a production UI, public publisher, device updater, signing infrastructure, or end-to-end update service has shipped. Those remain explicit integration work.
