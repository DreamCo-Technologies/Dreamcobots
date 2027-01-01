# Contributing to DreamCo

Welcome! You can help even if this is your first pull request ever. You don't need to know the
whole repository, and you don't need to install anything.

## Your first pull request in 4 steps

1. **Pick a task.** Easiest: add something that teaches Buddy. See
   [Help train Buddy](contributions/README.md). Or pick an issue labelled
   [`good first issue`](https://github.com/DreamCo-Technologies/Dreamcobots/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22).
   Comment "I'd like to work on this" so nobody else starts the same thing.
2. **Make the change.** Either:
   - **In your browser:** open the file on GitHub, press the pencil, edit, and press
     **Commit changes**. GitHub makes your own copy (a fork) for you.
   - **In Codespaces:** press **Code > Codespaces > Create codespace**. A full editor opens
     with everything installed.
3. **Open the pull request.** GitHub shows a **Compare & pull request** button. Fill in the
   short form at the top. The longer checklist below it is only for big changes.
4. **Wait for the checks.** The one that matters for beginners is **Beginner PR check**. It
   finishes in a few minutes.

## What the checks mean

- **Green tick:** that check passed.
- **Red cross:** something needs fixing. Press **Details**. The Beginner PR check lists each
  problem with a fix in plain words.
- **Yellow dot:** still running. Give it a few minutes.
- **"Waiting for approval":** GitHub asks a maintainer to approve checks for first-time
  contributors. That's normal; you don't need to do anything.

Some big checks only matter for changes to Buddy's engine or deployments. If one of those is red
on a pull request that only adds a lesson or fixes a typo, a maintainer will tell you whether to
worry. You never need to fix a check you didn't break.

## Check your work before you push (optional)

```bash
python3 tools/check_contributions.py        # contributions
python3 -m unittest tests.test_check_contributions
```

## Getting help

- Comment on your pull request. Someone will answer.
- Open an issue with one of the forms: bug, idea, or **Help train Buddy**.
- Please follow the [code of conduct](CODE_OF_CONDUCT.md). Be kind; everyone started somewhere.
- Found a security problem? Don't open an issue: see [SECURITY.md](SECURITY.md).

---

# For bigger changes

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
- Model-foundry changes must implement APR-020: 120 independent, fully trainable models (65 MasterBots plus 55 domain profiles), each with exactly 54,342,144 measured parameters. Shared infrastructure is allowed; shared trainable weights, optimizer state, checkpoints, or adapter-only substitutes are not. See `docs/architecture/CANONICAL_120_MODEL_FLEET_54342144.md`.
- Keep consequential external actions behind approval gates.
- Prefer shared infrastructure improvements over copying the same fix into many bots.
- Add regression coverage when fixing a real bug.
- Keep generated files generated; fix their canonical source or generator.
- Report exact commit SHA, tests, CI evidence, skipped checks and remaining blockers in every PR.

## If Actions fails

Open the failed run, inspect its logs/artifacts, then use **Agents → Buddy Debugger**. Give it the run URL and ask it to fix the first root cause and rerun the affected suite.

