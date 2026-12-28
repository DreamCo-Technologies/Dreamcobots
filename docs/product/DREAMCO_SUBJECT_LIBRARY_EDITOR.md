# DreamCo Subject Library Editor

## Purpose

Give the curriculum owner a readable place to browse the existing category catalogs and create original DreamCo subjects, explanations, subcategories, and human/AI/robot collaboration notes.

## Implementation in this change

- `website/my-subjects.html` is the owner-facing editor.
- `website/my-subjects.js` loads the existing category-system, additional-taxonomy, and task-taxonomy public JSON catalogs.
- Custom subjects are validated and saved in browser-local storage under `dreamco.my-subjects.v1`.
- The owner can edit or delete custom subjects, import a versioned JSON export, and export a portable JSON backup.
- `website/category-systems.html` links to the editor.
- `tests/my-subjects-page.test.mjs` validates the schema, normalization, duplicate IDs, limits, and export contract.
- `.github/workflows/dreamco-subject-library.yml` runs the focused syntax and unit tests.

## Important persistence boundary

This first release is intentionally local-first. Custom edits are saved only in the browser that made them. They are not uploaded, shared with other users, or written into canonical repository registries. Export the JSON file to preserve changes and submit a reviewed repository PR when a custom subject should become part of the shared DreamCo curriculum.

A shared multi-user editor requires authenticated owner/organization identity, tenant-scoped persistence, authorization, audit history, conflict handling, backup/restore, and end-to-end isolation tests. Do not represent browser-local drafts as shared or server-persisted content.

## Rights and ownership

The editor creates original DreamCo-authored category descriptions and teaching notes. Existing catalog entries remain read-only references. Imported source content does not become DreamCo-owned merely because it is added to a custom subject. Keep source provenance and license permissions separate from original explanations.

## Verification

Run:

```bash
node --check website/my-subjects.js
node --test tests/my-subjects-page.test.mjs
```

GitHub Actions runs the same focused checks for changes to this feature. This verifies the editor's validation contract; it does not certify the whole repository or the shared, authenticated Model Studio.
