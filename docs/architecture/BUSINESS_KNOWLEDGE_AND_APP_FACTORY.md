# Business Knowledge & Task-to-App Factory

## Purpose
Build a company-specific operational model from owner-supplied evidence, map roles and tasks to the canonical O*NET task index, 65-MasterBot registry, and 55-domain crosswalk, and produce review-only app scaffolds for the local-first Vibe engine.

## Four layers
1. **Business knowledge graph** — workflow summary, departments, approved tools and data scopes, owner-validated SOPs, revenue bottlenecks with evidence, and explicit workflow edges.
2. **Role/task matrix** — role identifiers, optional O*NET SOC/task references, frequency, provenance, evidence state, and task-level inputs/outputs.
3. **Human/AI/robot allocation** — HUMAN_ONLY, HUMAN_AI_COPILOT, AI_AUTONOMOUS, or ROBOT_PHYSICAL. Unknown tasks default to supervised copilot. Physical work defaults to copilot until a robot capability, site safety case, and interlocks are verified.
4. **Role app scaffolds** — generated FastAPI projects expose health, task listing, and draft-preparation endpoints. They do not execute external writes or robot motion.

## Data and privacy
- Business IDs are random opaque identifiers; company names are not embedded in directory names.
- CSV inspection samples at most 25 rows and stores only inferred field names/types, never sample values. ZIP inspection stores only a bounded filename inventory; it rejects traversal paths, symlinks, duplicate entries, and oversized archives.
- Repository inspection inventories filenames only; it does not execute code or declare the source clean-room verified.
- Productivity gains remain null until measured against an agreed baseline and reviewed evidence.
- O*NET task IDs and division owners are optional evidence fields; no mapping is fabricated when source records are absent.

## CLI
Provide a JSON array with explicit roles and tasks:
```json
[
  {"role_id":"SERVICE_ADVISOR","role_title":"Service Advisor",
   "raw_tasks":[{"description":"Draft a repair estimate","frequency":"daily"}]}
]
```
Run:
```bash
python tools/dreamco_factory_cli.py --company "Example Auto" --industry Automotive \
  --roles-json ./roles.json --business-context-json ./business_context.json --drop ./repair_orders.csv
```

A bounded ZIP archive can also be inventoried without extraction:
```bash
python tools/dreamco_factory_cli.py --company "Example Auto" --industry Automotive \
  --roles-json ./roles.json --drop ./legacy_export.zip
```
The Vibe Studio API additionally creates one Vibe project per role and includes those files in the signed bundle. Generated output is a scaffold, not production software. Review dependencies, authentication, authorization, privacy, retention, threat model, and business rules before use.

## Vibe Studio and publishing
The API accepts bounded CSV/ZIP uploads, explicit role JSON, and an optional structured business graph JSON object. ZIPs are inventoried without extraction or execution. The Vibe Studio route compiles one local Vibe project per employee role and copies its scaffold/evidence into the signed business bundle. The publisher accepts only business ID + manifest hash, reads from a configured output root, verifies every file hash and the HMAC over the complete receipt, writes one Git tree/commit to a feature branch, and opens a PR. It never writes to main. Configure `DREAMCO_BUSINESS_FACTORY_TOKEN`, `DREAMCO_PUBLISH_APPROVAL_TOKEN`, `DREAMCO_BUILD_SIGNING_KEY`, `DREAMCO_GITHUB_TOKEN`, `DREAMCO_GITHUB_REPOSITORY`, `DREAMCO_GITHUB_BASE_BRANCH`, and `DREAMCO_GENERATED_BUSINESSES` in the server secret manager; never commit credentials. The CLI signs the manifest with the build key when configured; publishing refuses unsigned bundles. The factory and publisher endpoints require separate explicit approval headers and must be mounted only behind the authenticated local Vibe Studio. Business-specific files may only be published to a configured **private** GitHub repository; public targets are rejected to prevent leaking company workflows, employee roles, or internal schemas.

## YouTube rights gate
YouTube's trainability API exposes a `permitted` list. Buddy must confirm that DreamCo (or all companies) is permitted. Creative Commons metadata alone is not treated as sufficient proof for model training. No downloading, scraping, or automated transcript extraction is implemented. API data retention rules are data-type-specific; do not apply a simplistic blanket rule to all data. The gate fails closed when permission cannot be verified. Trainability API permission records carry a 30-day expiry marker; any persisted non-authorized YouTube API data must be refreshed or deleted within the applicable policy window, with revocation deletion handled sooner where required. This gate does not itself store transcripts or video content. Obtain legal review for license scope, attribution, derivative notes, and model-training use before enabling ingestion.
