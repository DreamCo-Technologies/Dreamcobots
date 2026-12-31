# GitHub Actions Consolidation Plan

## Objective

Reduce duplicated workflow maintenance while preserving every unique capability, required status check, schedule, security control, deployment boundary, and recovery path.

## Canonical operating systems

1. **Pull request CI:** formatting, lint, type checks, unit tests, build, contract checks, and required status reporting.
2. **Repository verification / Run Everything Now:** deep repository inventory, workflow inventory, full multi-language test matrix, integration tests, benchmark suites, model-fleet evidence checks, dual-teacher governance checks, sandbox receipts, and final readiness reports.
3. **Security and supply chain:** secret scanning, dependency review, static analysis, license/provenance checks, SBOM and artifact attestations.
4. **Buddy learning and model evaluation:** curriculum validation, per-target evaluation, train/validation/holdout integrity, checkpoint verification, regression and retention scoring.
5. **Sandbox and integration:** isolated execution, API contracts, service integration, resource limits, and test receipts.
6. **Release and deployment:** protected environments, immutable artifact promotion, explicit approvals, smoke checks, and rollback verification.
7. **Observability and recovery:** failure monitoring, workflow health, incident evidence, backups, restore tests, and stale-run recovery.
8. **Data and curriculum refresh:** approved source ingestion, dataset rights, curriculum generation, and freshness checks.

## Safe consolidation procedure

- Generate an inventory on the exact default-branch commit.
- Group by purpose, triggers, permissions, schedules, required branch-protection checks, artifacts, secrets, concurrency, and job ownership.
- Mark duplicate candidates; do not infer duplication from similar names alone.
- Identify each workflow's unique jobs and consumers.
- Move shared jobs into reusable workflows or composite actions with explicit inputs and least privilege.
- Keep a compatibility wrapper until all callers and required-check names have migrated.
- Compare old and new workflows on the same commit and verify equivalent outputs.
- Update branch protection only after the new required check is green and explicitly approved.
- Disable an old workflow only after its unique responsibilities, schedules, permissions, secrets, artifacts, and downstream consumers are proven covered.
- Retain a rollback commit and migration record.

## Run All evidence contract

Every run records repository, exact commit SHA, run URL, mode, each step's command, start/end timestamps, duration, exit status, timeout state, bounded output tails, and generated report paths. Upload reports even when a later step fails.

The control-plane inventory groups workflows for review but does not automatically disable or rewrite them. Static inventory is not proof of runtime health.

## Prohibited shortcuts

- Do not delete workflows just to lower the count.
- Do not rename required checks without branch-protection migration.
- Do not combine security or deployment jobs into broad write-permission tokens.
- Do not let diagnostics deploy production, modify secrets, or perform destructive database changes.
- Do not report an unexecuted test, unavailable sandbox, missing model artifact, or unconfigured provider as PASS.
