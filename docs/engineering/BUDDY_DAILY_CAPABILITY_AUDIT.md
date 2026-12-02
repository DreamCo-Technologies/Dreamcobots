# Buddy Daily Capability Audit

The scheduled workflow runs at 08:00 UTC (02:00 Central Standard Time) and can also
be started manually. GitHub schedules use UTC and do not follow daylight-saving time;
the run therefore occurs at 03:00 Central Daylight Time during daylight-saving months.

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
