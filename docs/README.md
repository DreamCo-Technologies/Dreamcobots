# DreamCo / Buddy Documentation Index

This is the human entry point for the repository's Markdown documentation. It complements the full path inventory, existing status catalogs, Markdown requirements audit, and implementation-gap tooling. It does not replace any of them.

## Seven-volume knowledge volumes

The [seven-volume knowledge hub](volumes/README.md) provides subject-level synthesis and source maps for architecture, Buddy/runtime, training, data science, governance, product/revenue, and historical evidence. Every volume carries a duplicate/conflict register and provenance. These volumes supplement—not replace—the original path catalog, requirements audit, traceability inventory, and source files.

## Start here

- [Unified Knowledge Library](knowledge/README.md) — category navigation, machine-readable catalog, and consolidated core handbook.
- [Knowledge Discovery Standard](KNOWLEDGE_DISCOVERY_STANDARD.md) — retrieval rules for Google, Buddy, and coding agents.
- [Machine-readable Markdown Catalog](KNOWLEDGE_CATALOG.json) — structured path, title, category, SHA, and real-link metadata.

1. [Buddy Engineering Index](../BUDDY_ENGINEERING_INDEX.md) — current engineering source map and continuation rules.
2. [Repository Owner Guide](REPOSITORY_OWNER_GUIDE.md) — what exists, where it lives, and what is not yet established.
3. [Documentation organization policy](NOTES_ORGANIZATION.md) — canonical documents, plans, implementation guides, generated reports, historical notes, and archive-candidate rules.
4. [Repository documentation status standard](REPOSITORY_DOCUMENTATION_STATUS_STANDARD.md) — conservative document status definitions.
5. [Complete Markdown path catalog](MARKDOWN_DOCUMENTATION_CATALOG.md) — path, original blob SHA, size, and baseline status for every Markdown file at its recorded source tree.
6. [Markdown preservation and status rules](MARKDOWN_PRESERVATION_AND_STATUS_RULES.md) — non-destructive change and evidence rules.

## Capital, human resources and multi-domain advisory

- [Capital funding and human-resource engine](finance/CAPITAL_FUNDING_AND_HUMAN_RESOURCE_ENGINE.md) — 45 funding mechanisms, eligibility-fit boundaries, cost calculators, human-resource discovery and US-first coverage limits.
- [Funding proposal generator](finance/FUNDING_PROPOSAL_GENERATOR.md) — evidence-bound grant, business-loan and B2B/GovCon SOW drafting.
- [Multi-domain advisory and compliance engine](advisory/MULTI_DOMAIN_ADVISORY_COMPLIANCE_ENGINE.md) — legal research, consulting, deal research/handoff, mentorship and teaching boundaries.
- [Advisory document builder](advisory/ADVISORY_DOCUMENT_BUILDER.md) — NDA/MSA/SOW/SOP/deal teaser/lesson-plan Markdown and DOCX drafts.
- [Funding and advisory candidate dataset](training/FUNDING_ADVISORY_CANDIDATE_DATASET.md) — deterministic Q&A export with explicit pending rights/privacy/review and not-trained status.
- [Capital, human-resource and advisory integration map](architecture/BUDDY_CAPITAL_HUMAN_RESOURCE_ADVISORY_INTEGRATION.md) — code owners, routes, source registry reuse and remaining host-auth integration boundary.

These are additive references. The generated Markdown catalog and volume source maps must be rebuilt by their existing tools; do not hand-edit generated catalog outputs.

## Existing documentation quality and traceability system

These are existing repository systems. Extend them instead of creating parallel registries.

| Need | Canonical owner | Purpose |
|---|---|---|
| Full tracked-file inventory | Repository browser / generated repository map | All tracked paths, not just Markdown |
| Per-document review checklist | [Markdown requirements audit](MARKDOWN_REQUIREMENTS_AUDIT.md) and `config/markdown-requirements-audit.json` | Read, extract requirements, trace implementation, verify tests/pages/links/conflicts, owner review |
| Current status catalog | `tools/build_documentation_catalog.py` | Four conservative states: `plan`, `needs_work`, `tested`, `needs_testing` |
| Status evidence verification | `tools/verify_documentation_evidence.py` and `config/documentation-status-overrides.json` | Exact commit, successful Actions run, and unchanged tracked test paths required for `tested` |
| Markdown-to-code gap audit | `tools/audit_markdown_implementation_gaps.py` | Identify references and implementation gaps; generated outputs are not hand-edited |
| Structured capability compiler | [Markdown-to-Capability Compiler](MARKDOWN_TO_CAPABILITY_COMPILER.md) | Compile only explicit structured capability blocks into reviewable candidate bundles |
| Requirement-to-code map | [Markdown-to-code traceability inventory](MARKDOWN_TO_CODE_TRACEABILITY_INVENTORY.md) | Link requirement sources, code owners, tests, workflows, and known gaps |
| Organization and consolidation policy | [Notes organization](NOTES_ORGANIZATION.md) | Prevent competing sources of truth and preserve provenance |

## Run the existing checks

Run from the repository root with Python 3.13 where the workflow specifies it:

```bash
# Rebuild both generated documentation status snapshots.
python3 tools/build_documentation_catalog.py

# Confirm the committed snapshots match the current tracked tree.
python3 tools/build_documentation_catalog.py --check

# Run the focused documentation catalog and evidence tests.
python3 -m unittest tests.test_documentation_catalog tests.test_documentation_evidence

# Verify the registered successful GitHub Actions evidence.
python3 tools/verify_documentation_evidence.py

# Rebuild/check the Markdown-to-code implementation-gap outputs.
python3 tools/audit_markdown_implementation_gaps.py --write
python3 tools/audit_markdown_implementation_gaps.py --check
```

The existing `.github/workflows/documentation-catalog.yml` and `.github/workflows/buddy-markdown-gap-audit.yml` run related checks in CI. Inspect the exact workflow run and head SHA before reporting a pass. A local command being available or a workflow file existing is not a passing run.

## Repository Markdown inventory

The current main tree inspected for this refresh contains **2,014 tracked Markdown files**. The refreshed [category index](MARKDOWN_CATEGORY_INDEX.md) and [machine-readable catalog](KNOWLEDGE_CATALOG.json) were built from the exact recursive Git tree at `0fd272d6ee9d08bebc2bc3f05945186566f76a31`. The older [path catalog](MARKDOWN_DOCUMENTATION_CATALOG.md) remains a historical baseline and is not a current count. The inventory is grouped by these existing top-level locations:

| Existing location | Files | Main role |
|---|---:|---|
| `bots/` | 1,120 | Specialist bot profiles and role descriptions |
| `docs/` | 545 | Architecture, engineering, operations, governance, product and learning documentation |
| `study_packs/` | 78 | Structured curricula, lessons, drills and evaluation material |
| `reports/` | 70 | Audits, status snapshots, evidence and generated reports |
| `buddy/` | 39 | Buddy runtime, bootcamp, learning, autonomy and specialist subsystems |
| `original-bots/` | 21 | Original/legacy bot definitions and system material |
| `.github/` | 21 | Agent instructions, issue/PR templates and workflow-adjacent guidance |
| `data/` | 18 | Knowledge, training and dataset documentation |
| `masterbots/` | 16 | MasterBot division documentation |
| `.agents/` | 11 | Agent memory/context notes |
| `media_studio/` | 8 | Media Studio and creator workflows |
| `stages/` | 6 | Stage-oriented system documentation |
| `money_os/` | 6 | Money OS documentation |
| `benchmarks/` | 6 | Benchmark descriptions and evaluation material |
| Other existing locations | 49 | Root guides, policies, evidence, integrations, schemas and smaller subsystems |

The category table is a snapshot, not a permanent count. The refreshed category index and JSON catalog are the current path-level reference for the inspected source commit. The consolidated core handbook is an additional verbatim compilation of ten owner/engineering source documents; the originals remain unchanged.

## Existing subcategories inside `docs/`

The repository already has meaningful subject folders. Keep documents in their existing source locations unless a reviewed migration proves that moving them is safe.

- `docs/architecture/` — system and runtime architecture
- `docs/engineering/` — engineering execution, repair, CI and operating standards
- `docs/bootcamp/`, `docs/training-methodology/`, `docs/training/`, `docs/learning/` — curriculum, training and mastery
- `docs/benchmarks/`, `docs/capabilities/` — evaluation and capability definitions
- `docs/governance/`, `docs/security/`, `docs/adr/` — policy, safety, security and architecture decisions
- `docs/audits/`, `docs/production/` — audits and production-readiness evidence
- `docs/product/`, `docs/real_estate/`, `docs/dreamco-lite/` — product and domain documentation
- `docs/books/`, `docs/institute/`, `docs/k12/`, `docs/hf/` — learning resources and institute material
- `docs/system/`, `docs/public_development/` — platform and public-development documentation

## Document classes

Use the classification rules in [NOTES_ORGANIZATION.md](NOTES_ORGANIZATION.md):

- **Canonical** — current approved source of truth for a subject.
- **Active plan** — approved future work, not proof of delivery.
- **Implementation guide** — instructions tied to a canonical system.
- **Generated report** — machine-produced evidence with a generation date and source revision.
- **Historical note** — retained context or a prior snapshot; not current guidance by default.
- **Archive candidate** — considered for archival only after requirements, links, provenance and owner review.

The automated status catalog's `plan`, `needs_work`, `tested`, and `needs_testing` values are a separate triage axis. A document class is not an implementation status.

## Non-negotiable truth and preservation rules

- Do not delete, rename, move, or merge original Markdown files during inventory and first-pass organization.
- Never remove a unique requirement because another document looks similar.
- Keep conflicting and historical statements discoverable; reconcile them with evidence and owner decisions.
- Do not label a feature implemented because a plan, bot profile, UI control, workflow, mock, checklist, or generated artifact exists.
- A verified implementation claim must link the requirement to current source, relevant passing tests, runtime evidence where applicable, and the exact tested commit SHA.
- Generated reports must be regenerated through their owning tools, not hand-edited.
- Update inventories and run link checks after any approved rename or move.
- Preserve exact training and model fleet boundaries, including separate model identities and separate evidence streams; documentation cleanup must not rewrite system contracts.

## Known reconciliation work

- [`ARCHITECTURE.md`](../ARCHITECTURE.md) is the current concise repository architecture overview and links to the [canonical 120-model fleet contract](architecture/CANONICAL_120_MODEL_FLEET_45038208.md). [`SYSTEM_ARCHITECTURE.md`](../SYSTEM_ARCHITECTURE.md) is retained with an explicit historical-snapshot warning because its bot totals, autonomy wording, integrations and stack claims need source-backed reconciliation. Neither document is deleted or silently substituted for the other. See the [architecture reconciliation register](ARCHITECTURE_RECONCILIATION.md) for the claim-by-claim evidence needed before publishing a unified current-state architecture.
- The Markdown requirements audit and older JSON snapshot contain an earlier 1,816-file baseline. Treat that number as historical until the owning validator regenerates its outputs against the current tree.
- The December 6 multi-repository traceability inventory is a dated snapshot. Refresh its counts before using it as a current repository inventory.
- The 2,004-entry catalog is a path-level snapshot. It does not mean all files have been read, all requirements extracted, all links checked, or all implementation claims verified.

## Completion definition

Documentation organization is ready for owner review when the inventory reconciles to the target branch; all original paths and unique requirements are preserved; navigation resolves; duplicate/conflict decisions are recorded; generated catalogs pass their owning validators; and each implementation assertion has source/test/evidence provenance. Until then, report the remaining audit scope rather than a blanket “documentation complete” claim.
