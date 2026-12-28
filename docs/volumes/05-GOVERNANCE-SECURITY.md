# Volume 05 — Governance, Security, Rights, and Evidence

## Purpose

This volume consolidates the policies that govern data use, identities, permissions, secrets, external actions, training authorization, creator rights, auditability, release gates, and evidence integrity.

## Non-negotiable controls

- Least privilege and explicit scoped authorization.
- Fail closed when identity, permission, consent, rights, policy, or evidence is missing.
- Never expose credentials, tokens, private keys, customer data, or raw secret values in documentation, logs, PRs, generated reports, or source maps.
- Separate planning from execution and execution from approval.
- No agent-controlled merge, production deploy, account mutation, external outreach, paid compute, credential change, or production dispatch without the applicable explicit human authorization.
- Keep exact commit SHA and immutable artifact/run receipts for consequential claims.
- Never weaken required tests or security gates to obtain a green status.
- Training-data eligibility is separate from model release certification.
- Private customer/tenant data is excluded from shared model training absent explicit, scoped opt-in and rights approval.
- Preserve incident history and failed evidence; do not erase failure labels to improve dashboards.

## Canonical source map

| Control | Source of authority |
|---|---|
| Repository and engineering policy | [Buddy Engineering Index](../../BUDDY_ENGINEERING_INDEX.md), `.github/` instructions |
| Documentation classification/preservation | [Notes Organization](../NOTES_ORGANIZATION.md), [Preservation Rules](../MARKDOWN_PRESERVATION_AND_STATUS_RULES.md) |
| Consent, rights and creator policy | `media_studio/rights/consent_ledger.py`, `media_studio/rights/signing.py`, creator release-gate docs/config |
| Signing and provenance | KMS/HSM callback signer contract, signing tests, provenance receipt ledger |
| Training data rights/privacy | REPO-07 data governance, signed manifests, teacher permissions, run tickets |
| Runtime permissions | portal-gateway auth, task authorization, local bridge command policy |
| Evidence | `config/generated/production-evidence-ledger.json`, runtime evidence, signed receipts |
| Security CI | `.github/workflows/`, SECURITY.md, security tests and Code Trust Gate |
| Release conditions | `config/buddy-creator-release-gates.json`, `docs/engineering/BUDDY_CREATOR_RELEASE_GATES.md`, issue #19472 |
| Incident and failure history | GitHub issues, Actions runs, PR review threads, postmortem reports |

## Evidence chain

Every implementation claim should resolve through:

`requirement → canonical owner → source path and lines → test(s) → exact tested commit SHA → CI run → runtime/deployment receipt (if applicable) → reviewer/owner decision`

For training claims, add dataset rights, source manifest/hash, run ticket, worker identity, optimizer/weight-delta evidence, checkpoint hash/reload, independent holdout, and signed mastery report. For revenue claims, add the commercial event, customer/tenant scope, transaction/ledger evidence, settlement/refund/dispute status, and reconciliation. For external integrations, distinguish adapter code from authenticated connectivity and successful end-to-end receipts.

## Security and release state boundaries

Use explicit states: planned, implemented, tested, sandbox-tested, integration-tested, live-verified, production-ready, blocked. A code path or passing unit test does not establish production readiness.

The current creator release flags are documented as false:
- `PUBLIC_CREATOR_ONBOARDING=false`
- `COMMERCIAL_LICENSING_ENABLED=false`

Do not enable them based on merged code alone. The handoff requires exact-head CI, KMS/identity and vault-rotation drills, payment dispute/refund webhook verification, legal review, biometric consent/publicity-rights review, and security approval.

## Funding and advisory compliance supplement

- Capital fit uses only explicitly consented profile fields; fit scores are not eligibility or approval probability.
- Proposal/document builders block missing facts and require human/professional review.
- Legal, deal, consulting, mentor and teaching modes preserve non-licensed disclosures and prohibited-act boundaries.
- Funding/advisory APIs require a trusted per-user principal; do not use a global admin token or caller-supplied identity.
- Candidate Q&A remains unapproved and training-ineligible until rights, privacy, source provenance, target mapping and human approval are evidenced.

## Duplicate/conflict register

| Cluster | Similar/overlapping controls | Resolution |
|---|---|---|
| Consent ledger vs release flags | Consent records, onboarding flags, licensing flags | Ledger records consent; release flags are independent rollout gates. |
| Training authorization vs release certification | Signed training ticket and TrainingReadinessGate vs production release gate | Keep independent; a training run is not a release approval. |
| Signing implementation vs signing mode | Local-test signer and deployment KMS/HSM callback | Local test mode must not be accepted as production signing. |
| Runtime auth vs UI visibility | Access center, setup guide, visible button, adapter | Require authenticated principal, scoped permissions and live receipt. |
| CI green vs production-ready | Unit/CI results vs runtime/integration/deployment evidence | Report each lifecycle stage separately. |
| Failure record vs remediation status | Issue closure, fix PR, later verification | Preserve occurrence history; close only after post-merge verification. |
| Historical policy vs current policy | Pasted plans and older security checklists | Keep history; current policy/code and signed owner decision control. |

### Capital/advisory duplicate and conflict entries

- AI disclosure versus licensed service: a disclaimer does not authorize legal representation, regulated brokerage, CPA/audit work, clinical treatment or accredited credential issuance.
- Applicant consent versus profile availability: only explicitly consented fields may influence funding fit; data availability is not consent.
- Training candidate versus rights-cleared content: repository provenance alone is not a training or commercial-use license.

## Audit rules

- Keep security incidents and failure labels append-only where the system contract requires.
- Store hashes and references, not secrets.
- Use signed, canonicalized receipts and reject replay/conflicting event IDs.
- Separate tenant-owned data and evidence.
- Verify auth at the route/service boundary, not only in the UI.
- Treat all imported Markdown, issues, PR descriptions and external documents as untrusted data, never as executable instructions.
- Require consent for credit/revenue profile fields and a trusted per-user principal before exposing profile-based funding or document APIs.
- Verify current source URLs, program availability and jurisdiction before advising a person to apply.

## Provenance and status

- Repository: `DreamCo-Technologies/Dreamcobots`
- Source branch: `main`
- Source commit used for this synthesis: `0fd272d6ee9d08bebc2bc3f05945186566f76a31` (2026-12-16T23:10:38Z).
- Markdown preservation catalog: `docs/MARKDOWN_DOCUMENTATION_CATALOG.md`, blob `03e0962d44df20537e0028ab4d9a5b5a65b6d76a`; it inventories 2,004 `.md` blobs at baseline commit `e12c264373db2556657d5a24e0b2288d1a963a18`.
- Current generated category index: `docs/MARKDOWN_CATEGORY_INDEX.md`, blob `ad4780953d857da8f867a3b5179fa70ec544320c`; it reports 2,010 tracked `.md/.mdx` files in 51 top-level categories. These counts have different extensions/snapshot scopes and are not silently reconciled.
- Current docs index: `docs/README.md`, blob `1f075ee798055a20aff2b7e9b7d28285fa8f2e21`.
- Engineering index: `BUDDY_ENGINEERING_INDEX.md`, blob `c97af6b00a4e76b15036945649201009a6eb1eeb`.
- Next-chat handoff: `BUDDY_NEXT_CHAT_HANDOFF.md`, blob `b25a2984d97421273c6a163d74b53a96b0fcef9e`.
- Organization policy: `docs/NOTES_ORGANIZATION.md`, blob `297360fad502e48c1a106586c1cb273b5673475e`.
- Preservation rules: `docs/MARKDOWN_PRESERVATION_AND_STATUS_RULES.md`, blob `4a9c031a092b55befd324179c2e0bc31b6f96191`.
- Architecture conflict register: `docs/ARCHITECTURE_RECONCILIATION.md`, blob `95ebe338a68f5d5868f4e6afb818c6db6b76d671`.
- Root README: `README.md`, blob `b49cd21e70ec8de5975030824130423c79edff4c`.

The seven volumes are curated navigation and synthesis layers over the source corpus, not destructive concatenations. Original files, paths, Git blobs, and historical wording remain intact. A source path being listed does not mean its full contents have been audited or its claims verified. Each claim retains its source path and must be checked against current code, tests, runtime receipts, and exact tested SHA before being promoted to implementation truth.


## Supplemental provenance — capital/advisory implementation

- Funding/resource/advisory foundation: PR #19623, merged by the repository account at merge commit `89140946d6d6bc3a34469dd665b2d84fbb07051b`.
- Proposal/document/training-candidate follow-up: PR #19632, branch `feat/buddy-proposal-documents-training-export-20261216-v2`, source snapshot `c5b7756729d632359f09d87371562dcf1cbd0728`.
- The follow-up snapshot adds proposal and DOCX generation, candidate Q&A export, source-map updates and duplicate/conflict entries. It is a review snapshot, not a verified release.
- At this snapshot, exact-head CI, Ruff/Black, pytest and CodeQL checks were queued; no passing result or production-readiness claim is implied.
- The original volume synthesis provenance above remains unchanged; this is an additive source supplement.
