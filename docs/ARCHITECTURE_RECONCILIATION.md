# Architecture Documentation Reconciliation Register

**Status:** `NEEDS_RECONCILIATION`  
**Purpose:** Preserve competing architecture descriptions while identifying what must be checked before one current architecture narrative is published.

This register does not delete or replace any architecture document. It separates approved targets, current high-level design, and historical claims that still need source/runtime evidence.

## Current document roles

| Document | Current handling | What it is safe to use for |
|---|---|---|
| [Root architecture](../ARCHITECTURE.md) | Current concise repository architecture overview | Shared layers, ownership boundaries, evidence-first engineering rules |
| [System architecture](../SYSTEM_ARCHITECTURE.md) | Preserved historical snapshot; warning added | Provenance and historical product direction only until claims are reconciled |
| [Canonical 120-model fleet](architecture/CANONICAL_120_MODEL_FLEET_45038208.md) | Owner-approved target contract; runtime migration required | Exact target population, independent model identity, parameter count and training/release gates |
| [Repository owner guide](REPOSITORY_OWNER_GUIDE.md) | Operational inventory and caveats | Existing repository boundaries and explicit unknowns |
| [Repository status/testing guide](REPOSITORY_STATUS_AND_TESTING_GUIDE.md) | Evidence lifecycle standard | Definitions for working, failing, needs work, test/sandbox/integration/live and production states |

## Conflicts and claims requiring evidence

| Subject | Historical statements needing reconciliation | Current safe treatment |
|---|---|---|
| Bot population | `SYSTEM_ARCHITECTURE.md` refers to 875+, 857, and 1,051+ bots in different sections. | Treat all these as historical counts. Use current generated registries for inventory, and never treat a profile count as a running-agent count. |
| Divisions | Historical document describes 45 divisions. | Reconcile against the current canonical division registry and generated crosswalk before publishing a current total. |
| Model fleet | Historical product architecture describes bot/provider catalogs and does not define the current 120 independent model target. | Use the 65 MasterBot + 55 separate domain-model contract. It is a target, not proof of trained weights. |
| Autonomy | Historical document describes Guided, Semi-Autonomous, and Full Autonomy. | Current governed behavior must be checked against permissions, approval gates, and actual side-effect boundaries. Do not claim unrestricted full autonomy. |
| Frontend/backend/database | Historical document states React/Vite, Express, Neon PostgreSQL, Drizzle, and 17 core tables. | Verify each claim against current package manifests, server entry points, schema/migrations, deployment configuration, and exact-head tests. |
| Providers and integrations | Historical document claims 200+ providers/APIs and names specific providers. | A registry, setup guide, signup link, or adapter class is not an authenticated working connection. Require provider-specific integration and live evidence. |
| Revenue/payment operation | Historical document describes subscription tiers, checkout, payments and revenue services. | Require current entitlement, checkout/webhook, ledger, reconciliation and sandbox/live receipts. Do not infer revenue from calculators or product plans. |
| Deployment | Root README contains historical Cloud Build, Cloud Run, App Engine and Firebase deployment statements. | Verify active workflow/configuration, target project, deployment run and live endpoint before treating any route as current. |
| Public/static versus backend behavior | Repository contains static website and backend/application source. | Keep static Pages capability separate from authenticated backend behavior and background execution. |

## Required reconciliation evidence

For each claim that will remain in the current architecture narrative, record:

1. Exact claim and source document heading.
2. Current owning source path(s), configuration, schema or registry.
3. Relevant tests and the exact command/workflow.
4. Successful Actions run URL and its exact head SHA.
5. Runtime/deployment/provider receipt when the claim concerns live behavior.
6. Known external setup, permissions, credentials, rights, budget or hardware blockers.
7. Owner decision where documents or implementation contracts conflict.
8. Replacement wording and links to the canonical source.

A source file existing is not enough to establish that a provider is connected, a model is trained, a service is deployed, or a revenue action completed.

## Resolution order

1. Confirm canonical registries and division/model identities.
2. Verify frontend, backend, database and deployment topology from current source.
3. Verify provider adapter status separately from authenticated connectivity.
4. Verify external side-effect approvals and autonomy mode boundaries.
5. Verify payment, revenue and operational claims from sandbox/live receipts.
6. Update the current architecture overview only after the evidence packet is complete.
7. Keep the historical document and this reconciliation register for provenance.

## Exit criteria

This register may be marked `RESOLVED` only when every retained current-state claim has source/test/evidence references and exact tested SHA, conflicting counts are reconciled, and owner review is recorded. Until then, the historical document remains discoverable and must not be used as an authoritative current-state specification.
