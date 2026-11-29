# Customer Model Tenant Security Boundary

## Why this exists

DreamCo Model Studio is intended to give each person or business its own private Buddy/model workspace. Customer model projects, training data, adapters, checkpoints, evaluations, endpoints, and logs must be scoped to an authenticated tenant. A browser-supplied tenant ID is never authority.

## Added contract and policy

- `shared/customer-model-tenant-contract.ts` defines strict membership, project-create, and project-record schemas.
- `server/customer-model-tenant-policy.ts` authorizes operations using a server-verified membership context and the resource tenant ID.
- `tests/customer-model-tenant-policy.test.ts` covers cross-tenant denial, inactive membership, role separation, client identity injection, private defaults, and training budget boundaries.
- New projects default to private visibility and local compute.
- Customer data is not eligible for shared-model improvement or external teacher use by default.
- Creating a project is not training, deployment, or a model-weight change.

## Required integration before production

This PR establishes a pure policy boundary; it does not yet implement a tenant database, membership lookup, authenticated model routes, storage isolation, worker isolation, or endpoint isolation. Those are required before a customer project can be persisted or executed.

The existing OAuth session resolver provides an owner identity, but a verified organization-membership store and server-side tenant context resolver must be implemented before routes call this policy. Do not accept tenant membership or role values directly from request JSON.

Before release, integrate with:
1. Authenticated OAuth identity and session middleware.
2. Persistent tenant and membership tables with unique constraints and audited invitations.
3. Tenant-scoped project, dataset, model-release, job, artifact, endpoint, and billing records.
4. Database-level isolation (prefer row-level security or equivalent enforced repository access patterns).
5. Per-tenant object-storage prefixes and worker/job credentials.
6. Tenant-bound logs, metrics, rate limits, quotas, and deletion/export.
7. Cross-tenant negative integration tests against real database and storage adapters.

## Truth boundary

This policy is not a production multi-tenant service. It is a testable fail-closed contract for the next implementation stage. Do not advertise private business model hosting or customer-specific training as live until the integration checklist above passes.
