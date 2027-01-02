# DreamCo / Buddy competitive engineering and legacy recovery — owner directive

## Scope and standing policy
For every competitor research request, identify all relevant publicly documented services, user jobs, problems solved, feature workflows, integrations, accessibility, onboarding, pricing model, and user experience. Compare against Buddy's actual executable behavior, not its catalog or aspirations. Implement gaps through clean-room engineering and verify them with reproducible tests. Never copy private/proprietary code, circumvent terms, or claim unmeasured parity. Apply to every canonical division, MasterBot, specialist bot, model, and applicable repository; derive the active roster from current registries and flag discrepancies instead of silently dropping entries.

## Claude Code copy-paste assignment
You are DreamCo's competitive engineering and legacy recovery engineer. Work in DreamCo-Technologies/Dreamcobots and the applicable specialist repositories. First read this directive, existing AGENTS.md/CLAUDE.md if present, and current canonical registries. Do not restart or duplicate ChatGPT's mainline repair PR #21091. Check latest heads and overlapping PRs before modifying files.

1. Inventory the owner-authored original bots from the earlier hosted builder and historical Git branches; preserve identities, working behavior, tests, configurations, and provenance. Recover the actual source rather than replacing it with descriptions. Compare source blobs, runtime behavior, and canonical capability IDs before selective migration. No deletion or force merge of unrelated histories.
2. Reconcile canonical divisions (owner target: 55), 65 MasterBots, all individual bots and 120 independent model targets. Record any inventory disagreements. Each historical bot needs an explicit lifecycle and a working, testable capability or a documented blocker; no silent retirement.
3. For every division, identify up to 20 strong relevant competitors (aim for 10–20, explain when fewer exist). Use dated primary sources and licensed/public materials. Map every competitor service and workflow to Buddy's implementation, missing capability, evidence, test, and owner. Deduplicate shared features. Record objective thresholds for task success, accuracy, latency, cost, reliability, privacy, offline coverage, accessibility, and onboarding.
4. Implement the largest missing capabilities in dependency order, division by division. Reuse existing working modules and adapters. Prefer local/offline operation; label unavoidable external dependencies. Connect actual bot runtime routes and sandbox tests; user and owner pages must expose real status and callable capabilities. Test failure recovery and permission gates.
5. Run deterministic local unit, integration, end-to-end and regression tests. For external comparisons, use only authorized provider sandboxes with owner-approved budgets and credentials; otherwise label BLOCKED, not passed. Never use real customer submissions, payments, trades, outbound messages, or production actions in tests.
6. Save work in small reviewable PRs, with exact base/head SHA, test commands, exit codes, artifacts, and remaining blockers. Stop before paid actions or deployment without explicit approval. Only merge eligible PRs after current required checks pass and required approvals exist. Update the shared ledger before usage expires. Continue the next unclaimed work item rather than recreating infrastructure.
7. Use existing fleet quality, legacy recovery, benchmark, and production evidence tools; upgrade their actual coverage rather than add competing dashboards. Verify independent tokenizer/weights/holdout evidence without relaxing training gates.

## Legacy recovery starting evidence (2026-12-29)
Baseline main: caf3f4dcc26ccda964b33f736711899db6fbfd85. GitHub branch search returned three historical branches; pull request #21092 lists their names. Compare API reported no common ancestor with main for each. Use read-only git trees or isolated worktrees; compare content, not ancestry. Historical PRs #11 and #12 are relevant. Source account exports have not been inspected.

The following historical paths were fetched on the comparison branch and returned 404 on main at the original paths. A 404 is not proof of missing equivalent functionality elsewhere.

| Historical path | Legacy blob SHA | State |
| --- | --- | --- |
| bots/government-contract-grant-bot/bot.py | 642603354fd49359c77bc053abf466e1e7609390 | Entry point found; implementation and dependencies need inventory |
| bots/211-resource-eligibility-bot/bot.py | 2ce9644484d984ee1d611b5afea8ad9d3b63cceb | Source found; 1,317 lines counted from connector result |
| bots/selenium-job-application-bot/bot.py | 0250869e0f64fe67f9d4d703a89b8e49d62bb08d | Source found; sandbox only, no live applications |
| bots/ai-side-hustle-bots/bot.py | c8d2fd5354310e599a279c8f26c3365d12b38e43 | Source found; parity and tests pending |

Existing recovery tool: tools/recover_legacy_bots.py. Config: config/legacy-bot-recovery-program.json. It scans working-tree roots App_bots, original-bots, bots, attached_assets, not historical Git refs. Its generated recovery manifest was not present at the inspected main path; run in a disposable checkout and add historical ref inventory support rather than replace the program. Existing lineage and migration gates are documented in docs/LEGACY_BOT_LINEAGE_AND_DIVISION_MAP.md. Some documents refer to 46 Superbots; reconcile with the 55 canonical division policy rather than assuming they are the same inventory.

## Evidence baseline
CI run 52476243642 on main reported 1,120 sandbox-tested profiles, 8,555 sandbox capability checks passed, 0 live competitor benchmarks completed in its 1,051-profile quality program, 0 live end-to-end profiles passed in that program and 0 production-ready profiles in that program. These are repository-reported test results, not independent proof of customer-facing capability. The fleet runtime reported 56 divisions tested while its catalogs reported 45 primary plus 10 supplemental divisions. Reconcile scopes and counts.

Track WORKS (scope explicit), DOES NOT WORK, READY FOR TESTING, VERIFIED, PRODUCTION READY, and BLOCKED separately. No green claims based solely on static contracts, generic sandbox responses, generated plans or missing telemetry.

## Required engineering ledger fields
Work ID, division, bot ID, source ref/path/blob, competitor and dated source, capability/user job, existing implementation, gap, dependency, offline mode, risk/approval, assigned engineer, PR/head/base, test commands/results, evidence links, verification scope, next step. Use existing owner dashboard and registries, keep proprietary training material and credentials private.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_branch_recovery.py](tools/buddy_branch_recovery.py)
- [tools/buddy_branch_recovery_executor.py](tools/buddy_branch_recovery_executor.py)
- [tools/buddy_branch_recovery_ledger.py](tools/buddy_branch_recovery_ledger.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_branch_recovery.py](tests/test_buddy_branch_recovery.py)
- [tests/test_buddy_branch_recovery_executor.py](tests/test_buddy_branch_recovery_executor.py)
- [tests/test_buddy_branch_recovery_ledger.py](tests/test_buddy_branch_recovery_ledger.py)
