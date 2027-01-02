# Buddy Daily Capability Audit

The scheduled workflow targets **02:00 America/Chicago** every day. GitHub Actions
schedules use UTC, so the workflow has both the 07:00 UTC and 08:00 UTC schedule
entries and a timezone gate; only the entry that corresponds to local 02:xx runs
the audit. A manual `workflow_dispatch` run bypasses the time gate.

## Current enforced scope

- AST scan of production Python under `media_studio/` for empty function bodies,
  explicit `NotImplementedError`, and invalid/unreadable Python sources.
- The existing Media Studio pytest contract suite, with JUnit XML output.
- A non-gating inventory of FFmpeg, ffprobe, Ruff, mypy, pip-audit, and Gitleaks
  availability.
- Timestamped JSON summary, logs, SHA-256 evidence manifest, uploaded artifact, and
  GitHub build-provenance attestation.

A successful run means only that the checks listed as required in that run passed.
It does not mean all 100 proposed checks are implemented, that model weights loaded,
that a GPU inference path works, or that any capability is production-ready.

## Promotion and self-healing policy

The workflow is read-only with respect to repository contents. It does not push fixes,
open pull requests, rotate keys, delete customer data, change consent, or deploy.
Failures block this audit job and preserve evidence. Buddy may later prepare a scoped
repair branch/PR, but repairs must pass independent tests and require explicit owner
approval before production promotion.

## Local execution

From the repository root:

```bash
python scripts/buddy_daily_audit.py
```

The script writes evidence under `evidence/daily/<UTC timestamp>/`.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_connector_capability_audit.py](tools/buddy_connector_capability_audit.py)
- [tools/audit_buddy_bootcamp_coverage.py](tools/audit_buddy_bootcamp_coverage.py)
- [tools/audit_buddy_independence.py](tools/audit_buddy_independence.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_connector_capability_audit.py](tests/test_buddy_connector_capability_audit.py)
