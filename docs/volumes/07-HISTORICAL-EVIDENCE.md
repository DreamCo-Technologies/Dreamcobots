# Volume 07 — Historical Records, Decisions, and Evidence

## Purpose

Preserve the history of DreamCo's evolution while making it searchable and preventing stale claims from being mistaken for current system truth.

## Historical record types

- Prior ChatGPT conversations and user decisions.
- Pasted Markdown, exported notes, and Google-generated plans.
- Original bot definitions and legacy repositories.
- Closed/open issues, PR descriptions, reviews, commits, branches and tags.
- CI failures, annotations, workflow runs and postmortems.
- Test, benchmark, training, checkpoint and runtime receipts.
- Generated inventories, snapshots and dashboards.
- Superseded architecture statements and conflicting product counts.

## Source map

| Record type | Canonical evidence location |
|---|---|
| Original Markdown paths and blob hashes | [Markdown Documentation Catalog](../MARKDOWN_DOCUMENTATION_CATALOG.md) |
| All current tracked Markdown/MDX navigation | [Markdown Category Index](../MARKDOWN_CATEGORY_INDEX.md) |
| Chat/engineering continuation | [Next Chat Handoff](../../BUDDY_NEXT_CHAT_HANDOFF.md), [Engineering Index](../../BUDDY_ENGINEERING_INDEX.md) |
| Historical bot definitions | `original-bots/`, `bots/`, `masterbots/` |
| Historical plans and pasted updates | `docs/`, `plans/`, `attached_assets/`, `reports/` |
| GitHub issue/PR history | GitHub issues, PRs, reviews, comments, commit history |
| CI failures and repairs | GitHub Actions run IDs, root-cause issues, exact commit SHAs |
| Training and benchmark history | `reports/`, `benchmarks/`, `eval/`, `evals/`, signed receipts |
| Production/runtime evidence | `evidence/`, `config/generated/`, deployment/run receipts |
| Architecture disputes | [Architecture Reconciliation](../ARCHITECTURE_RECONCILIATION.md) |

## Provenance record schema

Each historical item should carry, where available:

- stable record ID;
- record type and title;
- original source system;
- original path, URL, issue/PR/run ID or conversation date;
- source repository and branch;
- exact source commit SHA;
- Git blob SHA or content hash;
- created/updated/retrieved timestamps and timezone;
- author/actor (when exposed by source);
- extraction method and tool/version;
- content/license/privacy classification;
- canonical subject and aliases;
- related requirements, capabilities, tests and evidence;
- disposition: current, superseded, historical, duplicate-candidate, conflict, inaccessible, incomplete;
- reviewer/decision and decision timestamp.

Missing provenance fields must remain null/unknown; never infer or fabricate them.

## Historical-to-current reconciliation

For each recovered requirement:

1. Preserve the original record and exact source reference.
2. Extract one atomic requirement with source heading/line when available.
3. Assign a canonical subject and owner.
4. Search current code, config, tests, workflows and issues.
5. Classify as verified, partial, specified-not-implemented, planned, blocked, obsolete, conflict or unknown.
6. Link the exact implementation/test/runtime evidence or record the missing evidence.
7. Preserve contradictory statements and record the authority decision required.
8. Only after review, mark a historical source as superseded; never erase its source record.

## Known high-value historical conflicts

| Topic | Historical evidence | Current treatment |
|---|---|---|
| Architecture counts and autonomy | `SYSTEM_ARCHITECTURE.md` and older product plans | Historical until reconciled against current registries and runtime. |
| Bot populations vs model targets | Older 800+/1,000+ bot claims; canonical 65+55 training fleet | Different concepts; do not use profile count as model count. |
| Training completion | Old training plans and generated package totals | No training claim without actual update, checkpoint reload and independent holdout receipt. |
| Revenue claims | Product plans, trading strategies, pricing calculators | Estimates and backtests are not realized revenue. |
| Provider connectivity | Integration catalogs and adapter plans | Require authenticated provider-specific end-to-end evidence. |
| Production readiness | Green unit tests, UI, deploy config, health endpoint | Require exact-head CI plus runtime, integration and production gates. |
| Historical repository identities | Personal/reference repositories and original-bots | Preserve outside canonical count until delta extraction and review. |

## Duplicate/conflict register

The initial register is intentionally conservative. Similar titles and repeated bot profiles are candidates, not confirmed duplicates.

| Cluster | Known evidence | Action |
|---|---|---|
| Repeated source copies | Pasted markdown exports and repeated Library uploads | Compare exact content hashes and source dates; preserve each distinct provenance record. |
| Duplicate bot profiles | `bots/`, `original-bots/`, historical repos | Compare unique capabilities, IDs, permissions and history before consolidation. |
| Repeated generated catalogs | Historical 1,816, 2,004 and current 2,010 Markdown/MDX snapshots | Keep dated snapshots; regenerate from the current tree and reconcile extension/scope differences. |
| Repeated archive/disposition logic | REPO-16–19 historical migration proposals | One canonical disposition schema/ledger; per-source records retained. |
| Duplicate evidence/status systems | Multiple dashboards, generated reports and ledgers | Use the canonical evidence contract; dashboards are views, not independent truth. |
| Repeated roadmaps | Multiple pasted plans and chat handoffs | Extract requirements into canonical owners and keep original plans as history. |
| Conflicting claims | Different counts, feature states, owners and readiness descriptions | Record both claims, exact sources, code/test evidence and unresolved owner decision. |

## Evidence and access limits

- A GitHub issue search is not a complete export of every historical comment or review thread.
- A conversation summary is not a verbatim conversation transcript.
- A catalog path and blob SHA prove the source object identity at the recorded revision, not that its content has been fully reviewed.
- Missing private-repository access, deleted upstream content, inaccessible run logs or unavailable attachments must be recorded as gaps.
- Preserve failure occurrences and original status; append remediation and verification rather than rewriting history.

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
