# Scan Coverage Matrix

Coverage is measured against the actual tracked repository tree and discovered runtime boundaries. Unknown coverage is `UNASSESSED`, never complete.

| Domain | Inventory required | Static checks | Tests | Integration/live proof | Current baseline |
|---|---|---|---|---|---|
| Backend/API | Routes, middleware, services, workers | Types, lint, security | Unit/contract | Authenticated endpoint probes | UNASSESSED |
| Frontend/UI | Pages, components, assets | Build, lint, accessibility | Component/E2E | Browser/device tests | UNASSESSED |
| Database | Schemas, migrations, queries, RLS | Migration/schema audit | Migration/RLS tests | Backup/restore + live health | UNASSESSED |
| Bots/agents | All identities, tools, prompts, policies | Contract/security | Capability tests | Permissioned end-to-end | UNASSESSED |
| Model fleet | 65 MasterBots + 55 domain models | Architecture/registry checks | Unit/benchmark | Training/checkpoint/eval receipts | UNASSESSED |
| Data/knowledge | Datasets, indexes, pipelines | Provenance/schema | Quality/retrieval | Refresh and permission tests | UNASSESSED |
| Integrations | Providers, adapters, OAuth, webhooks | Secret/config/contract | Mock + contract | Sandbox/live signed probes | UNASSESSED |
| Security/privacy | Auth, tenancy, consent, secrets | SAST/secrets/dependencies | Negative/abuse tests | Penetration and access review | UNASSESSED |
| CI/release | Every workflow and package path | Workflow lint | Full governed matrix | Artifact/deploy/rollback | PARTIAL BASELINE |
| Operations | Monitoring, queues, backups, alerts | Config audit | Failure injection | Restore/DR exercise | UNASSESSED |
| Documentation | Requirements, ADRs, runbooks | Links/schema checks | Traceability tests | Owner acceptance | UNASSESSED |
| Legal/licensing | Licenses, datasets, media rights | Policy scans | Rights checks | Counsel/owner acceptance | UNASSESSED |

## File-level coverage

The registry runner emits one record per path returned by `git ls-files`. It classifies each path by artifact type and subsystem, but it does not infer implementation completeness. Every file must be mapped to a requirement or explicitly marked as supporting/generated/vendor/fixture content with a reason. Directories and untracked local files are not part of the Git-tracked inventory; report them separately when requested.
