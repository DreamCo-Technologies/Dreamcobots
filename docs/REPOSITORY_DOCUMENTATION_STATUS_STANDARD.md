# Repository documentation status standard

Every tracked Markdown file appears in the Command Center documentation catalog. The complete file browser remains the canonical path inventory; this status catalog is an additive triage view and never moves or deletes files.

## Four statuses

- **plan** — a proposal, roadmap, design, strategy or future-state document that is not evidence of implementation.
- **needs_work** — a draft, TODO, backlog, WIP, incomplete or explicitly unverified document.
- **tested** — only when config/documentation-status-overrides.json records a verified Git commit, a completed successful GitHub Actions run whose head SHA matches that commit, and existing tracked tests/ paths that have not changed since verification. Stale evidence automatically fails the catalog.
- **needs_testing** — the conservative default when no current verification record exists.

Path-based rules are triage hints, not authoritative content judgments. Owner-reviewed overrides can correct a path-based classification. Do not claim a document is tested merely because it mentions tests, contains a checklist, or links to code.

## Repository catalog and compute efficiency

The existing repository-browser.json covers every tracked path. The documentation catalog adds counts and percentages for all Markdown files, while keeping content private. Use the catalog to locate the canonical owner and tests before opening or changing a file. Prefer the narrowest related test suite first, then expand to integration and repository-wide suites when dependencies or contracts cross boundaries.

Generated status percentages are computed from integer counts divided by the complete tracked Markdown denominator. A missing denominator is reported as unavailable, never as 0% or 100%. Documentation readiness is not product readiness, and neither implies live deployment.
