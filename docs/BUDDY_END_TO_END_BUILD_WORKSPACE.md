# Buddy end-to-end build workspace

## Product requirement

Buddy should deliver an end-to-end build experience that feels simpler than a traditional developer environment. The user describes an outcome in plain language. Buddy should do the planning, project setup, code changes, dependency work, tests, debugging, documentation and deployment preparation itself wherever it has authorized tools. The user should not have to translate every step into developer instructions.

## Canonical lifecycle

1. **Describe** — capture the user's outcome, audience, constraints, budget and success criteria.
2. **Plan** — Buddy produces an implementation plan, architecture, acceptance criteria and risk list.
3. **Scaffold** — create the project, files, dependencies, environment template and first runnable slice.
4. **Build** — edit files, resolve dependencies, preserve project history and show changed files.
5. **Run safely** — execute only in an isolated, resource-limited sandbox with network disabled by default.
6. **Test** — run targeted tests, integration tests, security checks and build checks; attach exact commit and logs.
7. **Preview** — provide a working preview with environment and data boundaries clearly shown.
8. **Deploy** — stage deployment and request approval for the exact artifact, target, domain and cost.
9. **Monitor** — observe health, errors, latency, spend and user-visible behavior.
10. **Repair** — diagnose regressions, prepare a minimal fix, rerun affected tests and offer rollback.

Every stage has an explicit state, percentage, timestamp, evidence reference and blocker. A generated scaffold is not a passing test; a passing test is not a live preview; a deployment plan is not a deployment.

## Existing implementation reused

- The local Vibe engine is `buddy_os/builders/vibe_engine.py`.
- `POST /api/vibe/build` creates a confined starter project and returns a ZIP download route.
- The API explicitly does not execute generated code or certify a deployment.
- The business factory and GitHub branch publisher are existing, separate workflows with their own authorization and approval requirements.
- The Command Center Vibe form must send the actual API contract: `project_name`, `domain`, `vibe_prompt` and `constraints`.

## Production gaps that must remain visible

The current Vibe API is a starter-scaffold-and-export service, not full hosted build workspace parity. A production release still needs an authenticated project workspace, durable project history, safe file editing, an isolated runner, test orchestration, preview hosting, deployment adapters, logs, monitoring, rollback and owner-scoped secrets. These are not to be marked complete merely because the scaffold ZIP works.

## User experience rules

- One natural-language brief should be enough to start; Buddy asks only for missing details that block safe progress.
- Show a live checklist and percentages for planning, building, tests, preview, deployment and monitoring.
- Explain blockers in plain language and tell the user exactly what Buddy can do versus what requires their approval.
- Keep API keys out of prompts, source files, generated bundles, browser storage and logs. Projects receive secret references, never secret values.
- Use the least expensive suitable model and tools by default; explain when a paid model or deployment cost needs approval.
- Preserve a rollback point before risky edits or deployments.
- Never claim a preview, test, deploy or repair succeeded without its corresponding receipt.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy_os/builders/vibe_engine.py](../buddy_os/builders/vibe_engine.py); focused test: [tests/test_vibe_engine.py](../tests/test_vibe_engine.py).
