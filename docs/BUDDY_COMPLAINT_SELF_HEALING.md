# Buddy Complaint-to-Repair Operations

## Purpose

Every open GitHub issue in Dreamcobots is inventoried as a possible complaint or defect report. Intake runs when an issue is opened, edited, reopened or labeled, every four hours, and on manual dispatch. It emits a privacy-minimized, deduplicated case register as a 90-day Actions artifact. For an `issue_comment` event, the triggering comment is also considered for classification and fingerprinting; comment text is never persisted in the artifact.

## Lifecycle

1. **Detected** — an open issue is inventoried and assigned a stable fingerprint.
2. **Triaged** — failure family and severity are provisional classifications from redacted issue text.
3. **Reproducing** — an isolated diagnostic or regression must reproduce the reported behavior; issue text is never executed.
4. **Root cause found** — evidence identifies a concrete source and causal mechanism.
5. **Fix in progress** — use the existing governed repair path. The deterministic safe-repair allowlist remains the only unattended source mutation authority.
6. **Fixed** — a repair PR exists; this is not yet a verified resolution.
7. **Verified** — the targeted reproduction/regression and dependent checks pass on the exact PR head.
8. **Live verified / monitored** — where a runtime exists, a fresh signed receipt tied to the deployed commit demonstrates the user-facing behavior is corrected.
9. **Closed** — only after merge and replacement evidence demonstrate resolution. Intake never closes issues.

## Safety and authority boundaries

- The intake job has contents-read and issues-read permissions only. It cannot push commits, create PRs, or close issues.
- Complaint bodies are untrusted. The workflow never runs, imports, evaluates, or passes issue content to an LLM.
- The case register redacts common credentials, email addresses, phone numbers, and US SSN-shaped values before persisting issue titles or metadata. Each case is routed to the existing MasterBot failure-learning router and exported as a rights-gated Bootcamp learning request; training remains disabled.
- Similar reports are grouped by a stable content fingerprint while every source issue URL remains attached.
- Training eligibility remains false. Human review, privacy review, rights/provenance review, holdout protection, and explicit dataset approval are required before any learning export. Bootcamp packets are planning requests only.
- Security, permissions, secrets, data integrity, billing, and production incidents remain behind existing human approval gates.
- Existing tools/buddy_safe_repair.py is preserved. It only permits its declared generated-artifact allowlist; this feature does not widen that allowlist or enable arbitrary source-code rewrites.
- A generated report, unrelated green workflow, opened PR, or non-reproducing test is not proof of resolution.

## Current integration boundary

This implementation has two separate intake paths: (1) the authenticated Buddy application API at POST/GET /api/buddy/complaints, which stores privacy-minimized complaints in the existing owner-scoped PostgreSQL Command Center record table; and (2) the GitHub issue workflow, which inventories repository issues into a 90-day Actions artifact. User-account complaints are isolated by verified OAuth owner ID and are never published into the public GitHub artifact. The static GitHub Pages Command Center cannot call the private API unless served from the authenticated application backend origin. External support inboxes and other customer-app deployments still require separately authorized adapters.

## Authenticated Buddy application API

- POST /api/buddy/complaints requires a verified OAuth session and same-origin request, validates bounded fields, redacts common credentials/contact identifiers, and stores the case in owner-scoped PostgreSQL.
- GET /api/buddy/complaints returns only the signed-in owner's latest 100 complaint records.
- Repeated matching reports from the same owner are deduplicated by a stable fingerprint; different owners receive different keys.
- The optional diagnostics consent flag authorizes follow-up diagnostic questions only; it does not authorize device access, file access, or background telemetry.
- The API does not automatically read conversations, messages, device data, or uploaded files.

## Local verification

Run:

    python -m tools.buddy_complaint_intake --input open-issues.json --repository DreamCo-Technologies/Dreamcobots --out reports/buddy-complaint-operations.json --bootcamp-out reports/buddy-complaint-learning-queue.json
    python -m unittest tests.test_buddy_complaint_intake
