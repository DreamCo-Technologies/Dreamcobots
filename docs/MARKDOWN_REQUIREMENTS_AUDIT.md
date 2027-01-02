# Markdown requirements audit

> **Inventory freshness notice (2026-12-16):** The 1,816-file count and source tree SHA below describe the historical 2026-11-28 baseline; they are not the current repository total. The later non-truncated tree inventory at `e12c264373db2556657d5a24e0b2288d1a963a18` contains 2,004 tracked `.md` files. See [the current path-level Markdown catalog](MARKDOWN_DOCUMENTATION_CATALOG.md) and [documentation index](README.md). Regenerate the existing per-file audit through its owning validator before treating its JSON counts as current. No historical checklist records are discarded by this notice.

This checklist inventory covers **1,816 tracked Markdown files** on `main` at source tree `9ca81cfa196098388ccf68d258ba7c0afd09cf30` (2026-11-28): 1,816 `.md` files and 0 `.mdx` files. The validator includes both extensions so future `.mdx` files are covered. This is a path inventory, not a claim that every file has been semantically reviewed.

## Per-file checklist

Every entry in [`config/markdown-requirements-audit.json`](../config/markdown-requirements-audit.json) has its own eight-point checklist. The GitHub Pages view is [Markdown Requirements Audit](https://dreamco-technologies.github.io/Dreamcobots/markdown-audit.html).

| Check | What must be proven |
| --- | --- |
| Read and studied | The complete file was read, including code blocks, tables, links, and appendices. |
| Requirements extracted | Purpose, intended behavior, constraints, and acceptance criteria are explicit. |
| Implementation traced | Each factual capability claim is mapped to the actual source/configuration. |
| Tests verified | Relevant test cases and actual GitHub Actions results are inspected. |
| Pages verified | Relevant data is visible on Pages and controls behave as claimed. |
| Links verified | Internal and external references resolve and remain relevant. |
| Conflicts resolved | Stale, duplicate, or contradictory claims are documented and reconciled. |
| Owner reviewed | Reviewer, date, evidence links, and remaining risks are recorded. |

## Current status

The initial inventory is complete, but the content review is intentionally **not started** for every file until it has actually been read and traced. A file being present, linked, or listed is not a completed review. Do not promote an item to completed without evidence.

## Editing and persistence

The Pages checklist supports filtering, local checkbox updates, notes, and exporting the updated JSON. Exported changes must be committed through GitHub (or an approved authenticated backend) to persist. No GitHub token is embedded in the static site.

## Audit rules

- Preserve historical Markdown and record conflicts instead of deleting inconvenient claims.
- Separate planned, catalogued, implemented, tested, deployed, and production-verified states.
- For code or feature claims, record exact source paths and relevant CI run links.
- Rebuild the inventory whenever Markdown files are added, renamed, or removed.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/refresh_markdown_requirements_audit.py](tools/refresh_markdown_requirements_audit.py)
- [tools/validate_markdown_requirements_audit.py](tools/validate_markdown_requirements_audit.py)
- [tools/audit_markdown_implementation_gaps.py](tools/audit_markdown_implementation_gaps.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
