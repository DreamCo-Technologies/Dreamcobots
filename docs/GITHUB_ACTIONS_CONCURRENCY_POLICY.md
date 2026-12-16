# GitHub Actions Concurrency Policy

## Validation runs are latest-head only

Read-only validation workflows should use a concurrency key derived from the pull request number or branch name, plus the event type. When a new commit arrives for the same PR/event, the older run is superseded and may be cancelled. This keeps the final check set focused on the exact current head rather than consuming runner capacity on obsolete commits.

The policy is:

```yaml
concurrency:
  group: workflow-name-${{ github.event.pull_request.number || github.ref_name }}-${{ github.event_name }}
  cancel-in-progress: true
```

The event suffix keeps a push, pull-request, scheduled, and manual run in distinct groups. A push run therefore cannot accidentally cancel a pull-request run that performs a broader base-to-head audit.

## Side-effecting workflows are different

Do not apply `cancel-in-progress: true` indiscriminately. Workflows that train models, publish artifacts, mutate external systems, create PRs/issues, retry failed Actions, or coordinate long-running jobs must retain operation-specific concurrency keys and cancellation behavior appropriate to their idempotency and recovery contracts.

Examples:
- Read-only lint, syntax, test, and preflight validation: latest-head cancellation is appropriate.
- Training, deployment, publishing, external API mutation, and bounded retry: preserve job identity and do not cancel an in-flight operation unless the operation is explicitly resumable/idempotent.
- Manual Run All: keep manual runs separate from automatic push/PR runs so an owner-requested full certification is not cancelled by routine repository activity.

## Current scope

This change applies latest-head cancellation to:
- Master Preflight and Root Cause Gate.
- Buddy Markdown Implementation Gap Audit.

The existing DreamCo Safe Formatter and PR Quality Gate already use PR-scoped cancellation. Other workflows should be migrated only after their side effects and idempotency have been reviewed; this policy is not authorization to bulk-edit all workflow concurrency settings.
