# Contributing to DreamCo

DreamCo should be easy to improve without knowing the whole repository.

## Before you code

Read `AGENTS.md` and `docs/PRODUCTION_READY_DEFINITION_AND_CONTRIBUTOR_CONTRACT.md` first. The contract is mandatory for human contributors and coding assistants. It defines the scope-specific meaning of production readiness, the HQ UI and Bootcamp documentation/curriculum milestone, the 65-division/four-bot target, G0–G6 ladder, CI requirements, and what must not be claimed without evidence.

## The simple path

1. Describe the change in plain language.
2. Find the canonical registry, owner, schema, generator and existing tests before adding a new implementation.
3. Use **Easy Updater** or make the smallest focused change yourself.
4. Reuse the canonical shared owner instead of duplicating systems.
5. Run the focused test.
6. Run `npm run easy:check` for normal changes, `npm run easy:fleet` for bot/division changes, or `npm run easy:resources` for resource/scout changes.
7. Open a pull request when review is appropriate.
8. Do not merge while required checks are red, skipped, cancelled or pending.

## Rules

- Do not weaken or delete meaningful tests to make CI green.
- Do not call a configuration or catalog entry a working runtime capability without executable evidence.
- Do not call curriculum documentation readiness proof of real datasets, trained model weights, continuous training, model mastery, live integrations or deployment.
- For curriculum work, preserve the canonical 55-domain-route/65-MasterBot-lane distinction until the registry owner approves a reconciled taxonomy; never invent or duplicate IDs.
- Map existing goals to the shared G0–G6 ladder without losing division-specific learning outcomes.
- Model-foundry changes must implement APR-020: 120 independent, fully trainable models (65 MasterBots plus 55 domain profiles), each with exactly 45,038,208 measured parameters. Shared infrastructure is allowed; shared trainable weights, optimizer state, checkpoints, or adapter-only substitutes are not. See `docs/architecture/CANONICAL_120_MODEL_FLEET_45038208.md`.
- Keep consequential external actions behind approval gates.
- Prefer shared infrastructure improvements over copying the same fix into many bots.
- Add regression coverage when fixing a real bug.
- Keep generated files generated; fix their canonical source or generator.
- Report exact commit SHA, tests, CI evidence, skipped checks and remaining blockers in every PR.

## If Actions fails

Open the failed run, inspect its logs/artifacts, then use **Agents → Buddy Debugger**. Give it the run URL and ask it to fix the first root cause and rerun the affected suite.

- Model-foundry changes must implement 120 independent, fully trainable models: 65 MasterBots plus 55 domain profiles, each with exactly 45,038,208 measured parameters. Shared training infrastructure is allowed; shared trainable weights and adapter-only substitutes are not.
