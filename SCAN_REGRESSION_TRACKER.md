# Scan Regression Tracker

Every finding must retain history. Never erase a fixed finding; close it with evidence and retain its original ID.

## Lifecycle

- NEW: first observed on this scan.
- RECURRING: still present from a prior scan.
- FIXED: no longer reproduced and verified by a passing exact-SHA check.
- REGRESSED: previously fixed, now reproduced again.
- DISPUTED: evidence conflicts; human review required.
- NOT_REPRODUCED: initial report could not be reproduced; keep history.

## Required finding fields

`finding_id`, `fingerprint`, `first_seen_at`, `last_seen_at`, `status`, `severity`, `subsystem`, `source_sha`, `source_ref`, `file_path`, `line_range`, `root_cause`, `related_issue`, `related_pr`, `fix_commit_sha`, `verification_run_id`, `verification_evidence`, `reviewer`.

## Rules

- Fingerprints must be deterministic and must not contain secret values.
- A changed file or new SHA requires fresh verification.
- A PR being merged does not itself mark findings fixed.
- A test passing on a different SHA does not close a finding.
- A finding can be fixed in one scope and remain open in another; represent scope explicitly.
- Preserve original severity and history when severity is reclassified; record who changed it and why.
- Regression reports must distinguish code regressions, flaky tests, environment drift, stale evidence, and scanner defects.
