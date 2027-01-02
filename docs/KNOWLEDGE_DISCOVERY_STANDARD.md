# DreamCo Knowledge Discovery Standard

## Purpose
Make repository Markdown discoverable by people, Google-indexed pages, ChatGPT, Buddy, coding agents and retrieval pipelines without changing source meaning or status.

## Entry points
- Human start: [Knowledge Library](knowledge/README.md)
- Category and direct source links: [Markdown Category Index](MARKDOWN_CATEGORY_INDEX.md)
- Machine retrieval: [Knowledge Catalog JSON](KNOWLEDGE_CATALOG.json)
- Combined core instructions: [Core Operating Handbook](knowledge/CORE_OPERATING_HANDBOOK.md)
- Existing search engine: [DreamCo search index generator](../tools/generate_dreamco_search_index.ts)
- Existing implementation traceability: [Markdown requirements audit](MARKDOWN_REQUIREMENTS_AUDIT.md)

## Recommended metadata for new or materially revised documents
```yaml
---
title: "Clear human-readable title"
document_id: "stable-kebab-case-id"
document_type: canonical | active_plan | implementation_guide | generated_report | historical_note
domain: engineering | architecture | buddy | training | data | security | product | revenue | governance
status: planned | needs_work | needs_testing | tested
owner: "team or subsystem"
last_reviewed: "YYYY-MM-DD"
source_of_truth: "path/to/canonical-owner"
related:
  - "path/to/related-document.md"
tags:
  - "searchable-term"
---
```
Metadata is descriptive, not evidence. A tested status is permitted only when the existing evidence verifier accepts the exact commit, successful workflow run and unchanged test paths.

## Retrieval rules for Buddy and agents

DreamSearch now has a separate generated documentation index at `config/generated/markdown_documentation_search.json`, loaded by `website/search.html`. It indexes the complete tracked Markdown inventory by path, filename-derived title, and category. It does not claim full-text semantic indexing of every document; open the original source for complete content. Each result is labeled `repository_documentation` and `documentation_source_not_implementation_evidence`.
1. Search the catalog by exact path, title terms, category, domain and synonyms.
2. Read the canonical owner first, then linked implementation guides, plans, tests and evidence.
3. Prefer current source code, configuration, schemas, tests and exact-head CI evidence over prose claims.
4. Keep canonical, plan, guide, generated report and historical note classes separate.
5. Preserve conflicting claims and cite both source paths; do not silently choose one.
6. Cite each finding with repository-relative path, line/heading when available, blob SHA or commit SHA, and a real GitHub URL.
7. Never infer implementation or production readiness from a bot profile, curriculum, model catalog, workflow or checklist.
8. Do not train on secrets, private customer data, holdouts or unapproved source material.

## Machine-readable source requirement sidecars

The owning Markdown audit remains `config/markdown-requirements-audit.json`. Its deterministic per-source projection is built from the exact committed Git tree and canonical audit checklist:

```bash
python3 tools/build_markdown_requirement_sidecars.py --write
python3 tools/build_markdown_requirement_sidecars.py --check
python3 -m buddy.knowledge.markdown_requirements search "MARKDOWN_REQUIREMENTS_AUDIT"
python3 -m buddy.knowledge.markdown_requirements document <document-id>
python3 -m buddy.knowledge.markdown_requirements requirement <document-id> <requirement-id> --include-source-data
```

Each tracked Markdown/MDX file has one local JSON sidecar under `build/markdown-requirement-sidecars/documents/` plus a hash-bound index. The source Git blob, raw SHA-256, review checklist and evidence count are bound to the exact source revision. Candidate requirement IDs stay stable when unrelated lines move; candidate extraction is heuristic, not owner approval or semantic completion. Stale/missing canonical audit records are explicitly labeled and cannot verify a new source. Nonregular/non-UTF-8 sources still have blocked sidecars rather than being silently skipped.

The local Buddy retrieval returns metadata by default. Explicit source-data lookup verifies the exact commit, Git blob, whole-source digest, requirement ID and exact line digest before returning an eligible source line as **untrusted repository data**. It is not a runnable instruction and grants no execution or training permission. Sensitive sources are withheld for local owner review; do not embed source lines automatically into executable agent context.

The Pages build generates a separate public-safe metadata-only projection at `website/data/markdown-requirement-sidecars/` before validating and packaging the site. The existing [Markdown audit page](https://dreamco-technologies.github.io/Dreamcobots/markdown-audit.html) connects to the aggregate index and individual eligible JSON sidecars. Raw prose, review notes, operator identities, arbitrary evidence text, and secret/private-chat candidates are not copied. Withheld documents retain their own local sidecars; the public projection displays the count rather than inventing coverage. Generated sidecars are build products, not thousands of redundant tracked files, and their content is checked without claiming production deployment or test execution.

## Google and external search discoverability
- Keep descriptive titles and stable headings; use one primary topic per canonical document.
- Link category hubs to original source paths with ordinary Markdown links.
- Keep README.md, START_HERE.md, docs/README.md and BUDDY_ENGINEERING_INDEX.md as crawlable entry points.
- Use descriptive anchor text.
- Keep the JSON catalog directly readable and include canonical GitHub URLs.
- Do not rely on JavaScript-only navigation as the sole discovery path.
- Generate inventories from the Git-tracked tree, never stale counts or hand-maintained lists.

## Consolidation policy
- Bundles are additional reading views and must include the original path and blob SHA for every source section.
- Never delete, rename or move a source document as part of bundling.
- Exclude generated evidence dumps, huge audits, secrets and raw datasets from broad bundles unless a focused owner-reviewed bundle is justified.
- Keep known-conflicting architecture documents separate until claim-level reconciliation is complete.
- Regenerate bundles and catalogs when a source changes; do not hand-edit generated outputs.

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
