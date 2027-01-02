# DreamCo Knowledge Library

A single starting point for repository documentation, direct source links and consolidated reading copies.

## Browse
- [Complete category index — every tracked Markdown file](../MARKDOWN_CATEGORY_INDEX.md)
- [Machine-readable catalog — paths, titles, categories, blob SHAs and links](../KNOWLEDGE_CATALOG.json)
- [Core Operating Handbook — consolidated owner, engineering, agent, Buddy and security instructions](CORE_OPERATING_HANDBOOK.md)
- [Knowledge Discovery Standard — Google, Buddy and retrieval rules](../KNOWLEDGE_DISCOVERY_STANDARD.md)
- [Documentation preservation and status rules](../MARKDOWN_PRESERVATION_AND_STATUS_RULES.md)
- [Searchable documentation library](../../website/documentation-library.html)
- [DreamSearch — search all Markdown documentation inside Buddy](../../website/search.html)
- [Generated Buddy documentation search index](../../config/generated/markdown_documentation_search.json)
- [Buddy Engineering Index](../../BUDDY_ENGINEERING_INDEX.md)
- [DreamCo search index generator](../../tools/generate_dreamco_search_index.ts)

## Subject map
| Subject | Start here |
|---|---|
| Repository orientation | [START_HERE](../../START_HERE.md) · [README](../../README.md) |
| Engineering and agent rules | [Core Operating Handbook](CORE_OPERATING_HANDBOOK.md) · [AGENTS.md](../../AGENTS.md) · [BUDDY.md](../../BUDDY.md) |
| Architecture | [Architecture overview](../../ARCHITECTURE.md) · [System architecture snapshot](../../SYSTEM_ARCHITECTURE.md) |
| Buddy and 120-model training | [Buddy Engineering Index](../../BUDDY_ENGINEERING_INDEX.md) · [Canonical 120-model contract](../architecture/CANONICAL_120_MODEL_FLEET_54342144.md) |
| Specialist bots | [Bot profiles](../../bots/) · [Bot category](../MARKDOWN_CATEGORY_INDEX.md#cat-bots) |
| Training and curriculum | [Study packs](../../study_packs/) · [Bootcamp docs](../bootcamp/) |
| Data and knowledge | [Data documentation](../../data/) · [Knowledge packages](../../data/dreamco_knowledge/) |
| Reports and evidence | [Reports](../../reports/) · [Evidence](../../evidence/) |
| Security and governance | [Security](../../SECURITY.md) · [Preservation rules](../MARKDOWN_PRESERVATION_AND_STATUS_RULES.md) |
| Product and revenue | [Money OS](../../money_os/) · [Media Studio](../../media_studio/) |

## How to use
- People: start with the subject map, then follow category links to exact sources.
- Google: crawl the linked Markdown and descriptive headings; use the JSON catalog for path/category metadata.
- Buddy: use DreamSearch's Documentation filter for path/title/category discovery, or retrieve the JSON catalog and generated search index directly. Open the original source, follow canonical links, and cite source path/revision.
- Developers: update source owners, regenerate catalogs and bundles, and run documentation checks.

## Preservation and truth
Original Markdown files remain unchanged by this consolidation. Bundles are convenience copies with source paths and blob SHAs. Source code, configuration, tests, runtime receipts and exact commit evidence remain authoritative.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/dream-search-page.test.mjs](tests/dream-search-page.test.mjs)
- [tests/dreamco-search-nav-service-worker-maker.test.mjs](tests/dreamco-search-nav-service-worker-maker.test.mjs)
- [tests/dreamco-search.test.ts](tests/dreamco-search.test.ts)
