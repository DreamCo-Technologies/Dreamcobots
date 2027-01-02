# DreamCo Knowledge Volumes

**Seven-volume knowledge system for Buddy, Google, developers, reviewers, and future agents.**

These volumes consolidate navigation and subject-level synthesis without moving, deleting, overwriting, or flattening original records.

## Read order

1. [Architecture](01-ARCHITECTURE.md)
2. [Buddy and Runtime](02-BUDDY-RUNTIME.md)
3. [Training and Model Foundry](03-TRAINING-MODEL-FOUNDRY.md)
4. [Data Science](04-DATA-SCIENCE.md)
5. [Governance and Security](05-GOVERNANCE-SECURITY.md)
6. [Product and Revenue](06-PRODUCT-REVENUE.md)
7. [Historical Evidence](07-HISTORICAL-EVIDENCE.md)

## Machine and human discovery

- Repository-wide original-path index: [Markdown Category Index](../MARKDOWN_CATEGORY_INDEX.md).
- Preservation inventory with original blob SHAs: [Markdown Documentation Catalog](../MARKDOWN_DOCUMENTATION_CATALOG.md).
- Current documentation rules: [Documentation Index](../README.md), [Notes Organization](../NOTES_ORGANIZATION.md), [Preservation Rules](../MARKDOWN_PRESERVATION_AND_STATUS_RULES.md).
- Engineering-agent entry point: [Buddy Engineering Index](../../BUDDY_ENGINEERING_INDEX.md).
- Current continuation instructions: [Next Chat Handoff](../../BUDDY_NEXT_CHAT_HANDOFF.md).
- Code/requirement traceability: [Markdown-to-Code Traceability Inventory](../MARKDOWN_TO_CODE_TRACEABILITY_INVENTORY.md), [Markdown Requirements Audit](../MARKDOWN_REQUIREMENTS_AUDIT.md), [Markdown-to-Code Gap Audit](../../website/markdown-gap-audit.html).
- Public searchable repository UI: [Documentation Library](../../website/documentation-library.html).

## Capital, human-resource and advisory source map

- [Capital funding and human-resource engine](../finance/CAPITAL_FUNDING_AND_HUMAN_RESOURCE_ENGINE.md)
- [Funding proposal generator](../finance/FUNDING_PROPOSAL_GENERATOR.md)
- [Multi-domain advisory compliance engine](../advisory/MULTI_DOMAIN_ADVISORY_COMPLIANCE_ENGINE.md)
- [Advisory document builder](../advisory/ADVISORY_DOCUMENT_BUILDER.md)
- [Funding/advisory candidate dataset boundary](../training/FUNDING_ADVISORY_CANDIDATE_DATASET.md)
- [Integration architecture and evidence gaps](../architecture/BUDDY_CAPITAL_HUMAN_RESOURCE_ADVISORY_INTEGRATION.md)

These references are indexed in the architecture, Buddy/runtime, training, governance and product/revenue volumes. Funding taxonomy, live opportunity registry, 211 adapter metadata, proposal drafts, approved training datasets and model-training receipts remain distinct artifacts.

## Volume contract

Every volume includes:
- a source map with direct links to original canonical documents, registries, code owners, tests, and evidence systems;
- a duplicate/conflict register that records overlaps without deleting or silently resolving them;
- provenance identifying the source revision and the distinction between documented targets and verified implementation;
- an explicit list of unresolved evidence gaps.

## Status vocabulary

Use the repository's existing conservative statuses: `IMPLEMENTED_VERIFIED`, `PARTIALLY_IMPLEMENTED`, `SPECIFIED_NOT_IMPLEMENTED`, `PLANNED_NOT_STARTED`, `BLOCKED`, `UNVERIFIED`, and `HISTORICAL_REFERENCE`. A volume is not itself implementation evidence.

## Search guidance for Buddy and Google

1. Search this index and the category index first.
2. Search exact source paths and canonical registries before interpreting historical prose.
3. Prefer the named canonical owner in the relevant volume.
4. If sources disagree, open the conflict register and preserve both source references.
5. Verify code, tests, runtime evidence, and exact SHA before claiming completion.
6. Never treat generated indexes, bot profiles, plans, UI controls, or task queues as proof of training, runtime, production, or revenue.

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

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_markdown_gap_audit_workflow_safety.py](tests/test_markdown_gap_audit_workflow_safety.py)
