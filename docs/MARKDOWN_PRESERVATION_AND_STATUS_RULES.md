# Markdown Preservation, Organization, and Implementation-Status Rules

## Purpose

Keep every DreamCo/Buddy Markdown requirement discoverable while separating documentation organization from claims about software delivery.

## Non-destructive organization

1. Do not delete, rename, move, overwrite, or merge existing Markdown files as part of an initial organization pass.
2. Use the existing repository folders as first-pass categories; they already contain distinct collections such as `bots/`, `docs/`, `study_packs/`, `reports/`, `buddy/`, `masterbots/`, and other subsystem folders.
3. Add navigation indexes and inventories before considering any physical relocation.
4. Before a later move, verify all inbound Markdown links, code references, workflow references, generated manifests, and external links; preserve the old path with a compatibility redirect or retained copy where needed.
5. Preserve conflicting and historical documents. Mark conflicts for reconciliation rather than choosing one silently.

## Implementation truth

A Markdown file is a requirement or evidence source, not implementation evidence by itself. Each actionable requirement must eventually map through:

`document → requirement → capability/component → source files → tests → runtime/evidence → exact commit SHA`

A status may be set to `IMPLEMENTED_VERIFIED` only when the current source code exists, relevant tests pass, and evidence identifies the exact commit tested. Profiles, catalogs, mock responses, UI controls, workflow definitions, plans, generated checklists, and passing static checks alone do not establish production readiness.

Use these statuses consistently:

- `IMPLEMENTED_VERIFIED`
- `PARTIALLY_IMPLEMENTED`
- `SPECIFIED_NOT_IMPLEMENTED`
- `PLANNED_NOT_STARTED`
- `BLOCKED`
- `UNVERIFIED`
- `HISTORICAL_REFERENCE`

Do not infer a status from a filename, folder, heading, checkbox, or optimistic wording. Keep evidence links and exact tested SHAs with each status assertion.

## Duplicate and conflict handling

- Do not discard duplicate-looking documents until their unique requirements and history have been compared.
- When two documents disagree, record both paths, the conflicting statements, the authoritative code/config evidence, and the owner decision required.
- The root `ARCHITECTURE.md` and `SYSTEM_ARCHITECTURE.md` are both retained. They require a content-level reconciliation review; neither is silently designated as a replacement by this catalog.
- Keep stale or superseded documents discoverable and label them as historical only after their successor and migration rationale are verified.

## Coverage and reconciliation

The Markdown catalog records path, blob SHA, byte size, and a conservative initial status for every Markdown blob in its source tree. Re-run the inventory against the target branch before and after future organization work. Reconcile counts and path+SHA pairs; every removed path must have an explicitly approved disposition, and every changed blob must be explainable by a reviewed edit.

## Out of scope for this pass

This catalog does not claim that all 2,004 documents have been read, that every requirement has been mapped to code, or that all runtime integrations are ready. It creates a complete path-level inventory at the recorded commit and a safe basis for the subsequent content/evidence audit.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/audit_markdown_implementation_gaps.py](tools/audit_markdown_implementation_gaps.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
