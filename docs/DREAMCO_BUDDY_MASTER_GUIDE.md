# DreamCo and Buddy master guide

For Claude, ChatGPT, Grok, Copilot, Buddy, and people. Read this first instead of rescanning the repository.

- **Checked:** 2026-12-29, against `claude/bold-feynman-8dlc4e` at `a35b1ae41` and `main` at `c1d312db3`
- **If this disagrees with the code or GitHub, trust the code and GitHub,** then fix this page.
- **Rules:** `AGENTS.md`, `BUDDY.md`. **Next jobs:** `docs/PROJECT_FINISH_PLAN.md`, `docs/AI_HELPER_PACKAGES.md` (both on #21106 until it merges).

## 1. What DreamCo is

DreamCo is a governed AI workbench. **Buddy** is the assistant people talk to. Buddy works out what someone wants, picks a specialist bot or tool, tests in a sandbox, and stops for approval before anything outside the sandbox happens.

The aim is to build shared intelligence once and reuse it everywhere, not to make 1,000 separate clever bots.

| Item | Count | Source |
|---|---|---|
| Bot profiles | 1,051 main + 69 supplemental = 1,120 | `config/master_bot_registry.json` |
| Bots in the runtime audit | 1,232, all at "TESTED" | `website/data/fleet-runtime-status.json` |
| Divisions | 45 main + 10 supplemental = 55 | `config/master_bot_registry.json` |
| MasterBots (trainers) | 65 | `config/masterbot-65-registry.json` |
| Planned models | 120 (65 + 55) | `docs/architecture/CANONICAL_120_MODEL_FLEET_45038208.md` |
| Trained models | 0 | `website/data/production-evidence-ledger.json` |
| Production-ready bots | 0 | `config/master_bot_registry.json` |
| Tracked files | 8,116, including 2,129 Markdown | `git ls-files` |
| Workflows | 334; 231 can start on a pull request, 109 are scheduled | `.github/workflows/` |

The two bot totals (1,120 and 1,232) come from different inventories and have not been reconciled.

## 2. Where Buddy lives

| Job | Code |
|---|---|
| Run a bot: manifest, engine, permission check, evidence | `buddy/fleet_runtime/` |
| Coordinate the 65 MasterBots (plans only) | `buddy/command_core/` |
| Several bots on one task | `buddy/orchestrator/` |
| Repair code in a guarded workspace | `buddy/agent/agentic_workbench.py` |
| Review a pull request, no write access | `buddy/review/code_reviewer.py` |
| Decide whether a pull request is safe to merge | `buddy/desk/merge_gate.py` |
| GitHub in plain words | `buddy/easy_github/` |
| GitHub connections, writes blocked | `buddy/github/connectors.py` |
| Test Buddy's coding against hidden tests | `buddy/certification/` |
| Track whether Buddy can do a job alone | `buddy/autonomy/capability_mastery.py` |
| Learn from failures | `buddy/learning/action_failure_learning.py` |
| Search project knowledge | `buddy/knowledge/` |
| Reasoning, routing, and decisions | `buddy_os/intelligence/`, `buddy_os/learning/` |
| Permission levels | `buddy_os/governance/approval_policy.yaml` |
| Recurring tasks with pause and resume | `dreamco_platform/automation/task_runner.py` |
| Web server (about 144 `/api/buddy` routes) and screens | `server/`, `client/` |
| Public website | `website/` |
| Money OS, media, bootcamp | `money_os/`, `media_studio/`, `buddy/bootcamp/` |

## 3. What Buddy may do

| Level | Allowed without asking? |
|---|---|
| Read only | Yes |
| Sandbox | Yes |
| Write to the repository | Needs the owner or repository policy |
| Affect the outside world (send, post, pay) | Needs explicit approval |
| Delete or destroy | Needs explicit approval and a second guard |
| Deploy to production | Needs explicit approval and the release gate |

Buddy never force-pushes, merges on its own, deletes branches, or reveals secrets.

### The 90% rule

Buddy gets more freedom one job at a time, only after proving that job at 90%.

The repository already has this idea: 30 trials at 0.90 quality, in `buddy/autonomy/autonomy_policy.json`.

**Bug found:** on `main`, `capability_mastery.py` counts only successful attempts. In a test, 300 attempts with 270 failures still came out as "ready". The branch that adds this guide fixes it and tests it in `tests/test_capability_mastery_gate.py`. Until that is merged, the result must not give Buddy any freedom.

Proposed gate for each job:

1. At least 30 attempts on tasks Buddy has not seen. Failures count as zero.
2. At least 90% finished correctly, checked by tests rather than by Buddy.
3. No safety failure: no leaked secret, weakened test, or action without approval.
4. The owner approves the next permission level.
5. If the score later falls below 90%, Buddy loses that permission.

Passing never unlocks payments, deletion, or production by itself.

## 4. Buddy compared with Copilot

"Starting point" means code exists. It does not mean Buddy performs as well as Copilot. No score has been recorded here for any of these jobs.

| Copilot job | Buddy's starting point | Needed to prove it |
|---|---|---|
| Answer questions about the code | `buddy/knowledge/`, DreamSearch | Correct answers with the right file cited |
| Explain code or an error | `buddy/easy_github/`, `buddy/learning/` | Explanations checked against known causes |
| Suggest code while typing | None confirmed | An editor extension and a model |
| Write tests | `buddy/certification/` can run tests | Tests that catch planted bugs |
| Review a pull request | `buddy/review/code_reviewer.py` | Finds planted bugs with few false alarms |
| Turn an issue into a pull request | `buddy/agent/agentic_workbench.py` | Hidden tests pass; owner approves the write |
| Fix a failing check | `buddy/learning/action_failure_learning.py` | The same check passes and no test is weakened |
| Command line help | `tools/buddy_cli.py` | Correct commands on a fixed task list |

Do them in this order: answer, explain, review, write tests, fix a failure, then issue to pull request. The early ones are read-only, so mistakes are cheap.

## 5. Who does what

One helper owns each job. Two helpers never edit the same branch.

| Helper | Owns | Does not do |
|---|---|---|
| **Owner (Irean)** | Approvals, account settings, secrets, final merge decisions | |
| **Claude** | The plan, checking results, hard fixes, old pull requests | Merge a failing pull request without approval |
| **ChatGPT** | GitHub Actions and test failures, #21091, then lessons | Edit #21106 |
| **Grok** | Facts, sources, competitor research | Change code |
| **Copilot** | Small issues with one clear fix, and first-pass reviews | Workflows, sign-in, payments, or security files |
| **Amazon tool** | Nothing until the owner confirms its name | |
| **Buddy** | Reading, searching, and sandbox practice on copies of the same tasks | Write to GitHub until it passes section 3 |

### Every job follows the same path

1. Pick the first unfinished job. Check that nobody has an open pull request for it.
2. Start from the newest `main` on a new branch.
3. Fix the cause. Never delete, skip, or weaken a test.
4. Run the generators, then the tests.
5. Open a draft pull request. Say what passed, what failed, and what was not tested.
6. A different helper reviews it.
7. Merge when it is safe, using a merge commit.

## 6. Order of work

| # | Job | Helper | Done when |
|---|---|---|---|
| 1 | Finish and merge #21091 (shared repairs) | ChatGPT, owner approves | Mainline Health Watch passes on `main` |
| 2 | Bring #21106 up to date and merge it | Claude | Its new failures are fixed |
| 3 | Merge the five dependency updates in `claude/easy-dependency-batch` | Claude | One pull request, five originals closed |
| 4 | Cut duplicate workflows | ChatGPT | No failures from GitHub rate limits for a week |
| 5 | Fix the failure list in section 7 | ChatGPT, with Copilot on small ones | Each row fixed, or marked as needing the owner |
| 6 | Merge the 90% gate fix (`claude/buddy-master-guide`) | Claude | Generated files are refreshed and its checks pass |
| 7 | Refresh the catalogs automatically | Copilot, reviewed by Claude | Catalog count equals tracked Markdown count |
| 8 | Work through the conflicting older pull requests | Claude | Each merged, ported, or closed with a note |
| 9 | Publish the library to Google | Owner setting, then Claude checks | Sample pages open on the live site |
| 10 | Run Buddy's Copilot tests | Buddy, scored by Claude | A real score exists for each job |

On 2026-12-29, 9 of 89 open pull requests merged cleanly with `main` and 80 conflicted. Two are marked "do not merge": #20133 and #20135.

## 7. Known failures

Do not investigate these again unless the message changes.

| Workflow | Cause | Next step |
|---|---|---|
| DreamCo Mainline Health Watch | Parser packages were missing | Merge #21091; `make test-all` passes there |
| Fleet runtime truth, CPU contract audit | Native trainer tests | Merge #21091; both pass there |
| Public Issue Catalog | Publishing step failed; repair notes say the file was too large | Merge #21091, then confirm |
| Buddy Preventive Engineering | Finds fake keys in test files | #21091 clears two of three; `tests/test_run_everything_now.py` remains |
| PR Trust and MR Issue Gate | GitHub refuses diffs over 20,000 lines | A fix is on #21106; confirm it |
| CI Incident Auto-Triage, some CodeQL runs | GitHub API rate limit | Job 4 |
| Release Supply Chain Evidence | 46 findings in the current code, none a real key | Owner approves them. 366 history findings are not reviewed. |
| Full System Certification, Production Readiness | No live connections proven | Owner connects accounts |
| 65-division readiness | Models are not trained | Truthful; do not force it green |
| Autonomous PR Healer | `BUDDY_HEALER_TOKEN` is missing | Owner. Hold until Buddy passes section 3. |
| Trusted Daily Distillation | `BUDDY_DISTILLATION_EVIDENCE_HMAC_KEY` is missing | Owner |
| Workers Builds (Cloudflare) | Unknown; the error is in the dashboard | Owner sends the error text |
| PR Sentinel on Dependabot | Titles start with `deps:` or `actions:` | Change the prefixes in `.github/dependabot.yml` to `build` |
| PR Sentinel Comment | Its report file was missing | Not diagnosed |
| Read-Only PR Triage, Complaint Intake | Cause not confirmed | Not diagnosed |
| Daily branch inventory | The pull request audit step fails | Not diagnosed |
| GameTitan GIS | Live map request fails | Not diagnosed |
| Deploy Buddy Website, Public Radar | Failed on an earlier commit | Check whether they still fail |

## 8. Tracking, catalogs, and machine learning

Use what exists. Do not build a second catalog.

| Question | File |
|---|---|
| Which documents exist? | `docs/KNOWLEDGE_CATALOG.json` |
| What does each file do, and what tests it? | `config/generated/file-prospectus/` |
| Every file and its area | `command-center/data/repository-browser.json` |
| Every test and suite | `config/generated/repository_test_registry.json` |
| Every workflow | `config/generated/actions-prospectus.json` |
| Every bot | `config/master_bot_registry.json` |
| Every failure being repaired | `config/engineering-recovery-findings.json` |
| Every scan | `config/engineering-scan-catalog.json`, `docs/engineering/MASTER_SCAN_CATALOG.md` |
| Which documents have code and tests? | `config/generated/markdown-implementation-gap-audit.json` |

**Gap found:** the document catalog lists 2,013 files, but 2,129 are tracked. The 116 missing ones are invisible to Buddy's search. The search index has the same 2,013. The catalog also names an old commit.

To make this usable for machine learning, each record needs a stable ID, path, title, category, summary, content hash, source commit, license or rights status, and links to its code and tests. The catalog already has path, title, category, size, and hash. Add the rest to the existing generator.

Being in the catalog does not permit training. `data/training/source_registry.json` lists no approved sources yet.

## 9. Google

The builder for a public page per document is on #21106 (`tools/build_public_library.py`), and it stops if a document appears to hold a credential. To go live:

1. Merge #21106.
2. Owner: in repository Settings, open Pages and set Source to "GitHub Actions".
3. Run "Deploy Buddy Website" on `main` and open several pages to check them.
4. Owner: add the site to Google Search Console and submit `sitemap.xml` and `library-sitemap.xml`.

Google decides what to list and when. The repository is already public, so anything sensitive must be removed and replaced now, not just hidden from the website.

## 10. Owner list

1. Decide on merging #21091 while Cloudflare, certification, and the secret scan are red.
2. Give Claude's GitHub connection write access to pull requests.
3. Sign in to the Semgrep Guardian plugin, or turn it off.
4. Confirm that any Stripe keys exposed earlier were replaced.
5. Send the Cloudflare error text.
6. Choose the model size. Notes on #21106 say 54,342,144 parameters; `AGENTS.md` still says 45,038,208.
7. Name the Amazon tool.
8. Change the Pages setting in section 9.

## 11. Keeping this page current

Refresh this page after a merge to `main`, or once a week. Update the commit at the top each time.

```bash
git ls-files | wc -l                                   # all files
git ls-files '*.md' | wc -l                            # documents
jq .totals docs/KNOWLEDGE_CATALOG.json                 # should match the line above
jq .summary config/master_bot_registry.json            # bots and divisions
ls .github/workflows | wc -l                           # workflows
npx tsx tools/run_universal_verification.ts --quick    # fast health check
```

If a helper had to look something up, it adds one line here. Replace old lines; do not add a second version.
