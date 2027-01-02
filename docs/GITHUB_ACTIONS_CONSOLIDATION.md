# GitHub Actions consolidation

**Status:** inventory and evidence phase; no workflow has been disabled.

## Purpose

The repository contains a large workflow fleet. Before merging or removing workflows, DreamCo must identify their triggers, path scopes, job names, runner requirements, permissions, concurrency controls, timeouts and third-party action references. `tools/workflow_inventory.py` performs a read-only structural inventory and publishes artifacts/workflow-inventory.json (planned — not in the repository yet) from the existing implementation-quality workflow.

The report is not a redundancy detector and does not prove that a workflow is safe to disable. Required branch-protection checks, scheduled learning/training jobs, release workflows, security boundaries and automation side effects must be mapped before consolidation.

## Target required-check interface

The intended pull-request interface is three stable required checks:

1. **schema-and-lint** — canonical JSON Schema compilation, registry validation, static implementation-quality regression checks, syntax and lint.
2. **unit-and-sandbox-tests** — deterministic unit tests, isolated execution tests, governance/approval tests and security regressions.
3. **e2e-command-center** — live API contract, evidence freshness, frontend behavior and a real Command Center smoke test.

These are target check groups, not yet certified branch-protection settings. Do not remove an existing workflow or required status until its unique coverage is mapped into one of these groups or an explicitly retained scheduled/security workflow.

## Inventory fields

For each workflow the report records its path/name, trigger events, path filters, broad pull-request trigger status, job count/names, runner labels, permissions, concurrency controls, jobs without timeouts, and mutable action references. It also reports duplicate workflow names and aggregate counts.

## Initial path-scope reductions

This change also scopes three expensive pull-request workflows to their actual inputs:

- Dependency Review runs for supported dependency manifests, lockfiles and workflow action references.
- Repository Test Matrix runs for application, runtime, schema, test, configuration, script and workflow changes; documentation-only changes remain covered by the Markdown/documentation checks.
- Production Closure Audit runs for production code, configuration, schema, tests, docs and workflow changes, while remaining manually dispatchable.
- The three scoped workflows use immutable full-SHA references for their external GitHub Actions and cancel superseded dependency/closure runs.

These path filters do not disable the workflows or weaken their checks. The inventory report will make the resulting trigger scopes inspectable.

## Safe migration order

1. Generate and review the full inventory on the exact PR commit.
2. Map every active workflow to its purpose, unique tests, secrets, permissions, external side effects, schedule and required status.
3. Move duplicate PR validation into the three stable check groups while preserving security/release boundaries.
4. Add path filters and concurrency controls only after verifying each workflow's required inputs.
5. Update branch protection only after the new checks are green on exact current-main commits.
6. Disable or archive a workflow only after its coverage is demonstrably replaced.

No automatic workflow disabling, branch-protection mutation or deployment is performed by the inventory tool.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_workflow_inventory.py](tests/test_workflow_inventory.py)
