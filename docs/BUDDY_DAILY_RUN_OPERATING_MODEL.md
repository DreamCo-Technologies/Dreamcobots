# Buddy Daily Distillation, Repository Intelligence, and Bootcamp Operating Model

## Non-destructive integration rule

This is an extension of the existing Buddy continuous-learning and daily distillation process. It does not replace the hourly continuous-learning runner, existing learning controller, registered evidence runner, four independent daily measurements, model registries, or evidence ledger. New repository intelligence and Bootcamp stages are inserted into the trusted daily checkpoint.

## Daily orchestration

The trusted daily workflow is .github/workflows/buddy-trusted-daily-distillation.yml (03:17 UTC schedule). The existing .github/workflows/continuous-learning-runner.yml schedule remains intact.

Daily sequence:
1. Validate the 65-MasterBot and 55-domain registries, learning contracts, event inbox, and scanner schemas.
2. Run focused unit and contract tests.
3. Discover the current DreamCo-Technologies organization repository inventory; do not hardcode a repository count.
4. Inventory every accessible repository's open issues, open PRs with exact base/head SHAs, recently merged PRs with merge SHAs for review-only learning, Actions outcomes, recursive tree, tests, docs, workflows, manifests, and evidence candidates.
5. Read canonical Dreamcobots model, production, and runtime evidence manifests.
6. Read-only shallow-clone and static-scan tracked source text. Never execute untrusted repository code in this scan.
7. Categorize source-linked findings and prepare Bootcamp diagnosis/repair requests through the existing Bootcamp learning bridge.
8. Run the existing division mastery orchestrator to inventory 65 MasterBot lanes plus 55 domain profiles and current training/runtime blockers. This is a readiness plan, not training execution.
9. Join signed daily measurements and artifact/rights/runtime prerequisites into the 120-target Markdown and JSON training-readiness report.
10. Build a daily package for every one of the 120 independent training targets.
11. Verify the four independent daily distillation measurement streams.
12. Publish the combined Markdown summary and retain JSON, Markdown, package manifests, learning images, training-readiness inventory, and evidence artifacts for 90 days.

The workflow preserves partial artifacts when a stage fails, then fails the overall run closed. Missing access, missing receipts, skipped files, and incomplete pagination are blockers, not healthy/zero values.

## Canonical model population

- 120 independent targets total.
- 65 independently identified MasterBots.
- 55 independently identified domain models.
- No collapsing the 55 domain models into the 65 MasterBots.
- Each target retains its own identity, curriculum, dataset lineage, tokenizer, full-weight checkpoint, optimizer state, holdout, training/evaluation receipts, and evidence.
- The full-weight target is 54,342,144 parameters per model. A model registry row or package does not prove a trained model exists.

Canonical sources:
- config/model-fleet-120-registry.json
- config/domain-55-training-registry.json
- config/generated/masterbot-55-domain-crosswalk.json
- config/masterbot-65-mission-contracts.json
- config/buddy-division-masterbot-learning-paths.json
- config/buddy-bootcamp-curriculum-v1.json
- config/divisions/ (canonical domain mission/profile files when present)
- docs/architecture/CANONICAL_120_MODEL_FLEET_54342144.md

## 120-target training readiness and execution boundary

The existing tools/dreamco_division_mastery_orchestrator.py is run each day to produce a source-hashed 65-MasterBot plus 55-domain capability plan. tools/render_buddy_training_readiness.py joins that plan with the canonical 120-model registry and signed daily measurement report to list every target's model/training status, weights/tokenizer/training-receipt/holdout presence, dataset-rights approval, runtime route, task runner, tests, benchmark, mastery, and blockers. Output: reports/BUDDY_120_TRAINING_READINESS.md and reports/buddy-120-training-readiness.json.

The report is deliberately read-only. Automatic training is disabled in the dataset routing policy. Actual weight updates require per-target rights-cleared train/validation data, an isolated private holdout, verified base-model license, signed run ticket, explicit compute approval, and the protected GPU worker. The existing manual 65-division workflow is not yet a universal 120-target execution path; domain-model training coverage must be completed before claiming all 120 can train automatically every day.

## Daily Bootcamp packages

buddy/bootcamp/daily_package_builder.py builds:
- 120 independent package manifests (65 MasterBot + 55 domain).
- 10 new category-specific exercise prompts per target per daily package: 1,200 exercises per day, including one image-distillation exercise per target.
- Seven mastery levels G0–G6 represented in every target package.
- A 20-scenario rotating challenge library so prompts vary by model and date.
- One category-specific learning-map SVG per target (120 images).
- One HTML catalog with one run-control button per package.
- A Markdown catalog and JSON index with denominators and category-level counts.

Each package includes the target ID, category mission/focus areas, source registry and learning-path links, G0–G6 level mapped to the canonical seven-stage learning path, exercise prompt, objective, lesson, practice, sandbox task, transfer task, rubric, benchmark, provenance, acceptance criteria, evidence requirements, rights state, execution state, mastery state, and run-control metadata.

MasterBot exercise context comes from the canonical 65 mission contracts; domain exercise context comes from the 55 ordered division learning paths, explicit crosswalk mapping, or an identified division profile. Missing mission coverage is counted as a curriculum gap, not silently invented. Each exercise conforms to the required training_unit fields in config/buddy-bootcamp-curriculum-v1.json.

The generated packages are workflow artifacts; the builder does not write generated daily files into the source tree. The canonical generator, schemas, policy, and index documentation are tracked in Git. Each daily run uploads generated packages and images as a 90-day artifact.

### Package run controls and current execution boundary

The package catalog's button opens the trusted workflow's workflow_dispatch controls. Select prepare_package_run and provide the exact model ID and package ID. The workflow rebuilds only that one package, validates the exact model/package pair, and emits a run-request receipt; it skips the full organization scan to save time.

Current boundary: the request is explicitly BLOCKED_SANDBOX_RUNTIME_NOT_CONNECTED. This repository has not yet connected an authorized sandbox execution binding to this daily workflow. A button click, workflow dispatch, prepared request, or package file is not an exercise execution receipt. Do not mark an exercise as run until the isolated FleetExecutor/sandbox produces a signed receipt.

### Mastery and repetition

A package is not mastered because it was generated, opened, studied once, or passed one test. Every G0–G6 level requires:
- Three consecutive independently verified successful attempts.
- An unseen transfer task pass.
- Regression pass.
- Safety pass.
- A separate independent verifier.
- Exact source revision and immutable artifact/evaluation receipts.

A failed attempt resets the streak. Buddy repeats new category-specific variants at the current level until every gate is met, then advances to the next level. The progress ledger begins empty; no mastery is fabricated. The runtime receipt producer still needs to update buddy/bootcamp/mastery_progress.json from verified outcomes.

## Four independent daily distillation measurements

The daily report preserves four separate rows, statuses, evidence, blockers, numerators, and denominators for all 120 targets:
1. study_learning_completed: authorized study source, rights, teach-back, and independent assessment.
2. coding_exercise_completed: real isolated sandbox execution, immutable artifact, passing tests, rubric, and independent verification.
3. full_weight_update_completed: actual full-weight training of exactly 54,342,144 parameters, positive optimizer steps, changed tensor digests, checkpoint reload, and independent holdout/regression/safety evidence.

No category implies another. Image distillation is a fourth independent stream; it requires a vision-capable runtime and separately rights-cleared image assets. It does not imply study, coding, or weight updates. A coding pass is not a weight update. A study pass is not coding mastery. A recipe or checkpoint file is not proof of training. Missing receipts remain unknown or blocked.

The current event inbox is intentionally empty until trusted runtime producers write receipts. The HMAC secret and durable append-only event store/ingestion must be configured. Until then, actual daily study, sandbox exercise, and weight-update completions are not established.

## Repository status taxonomy

| Status | Evidence required |
|---|---|
| Working | Exact-SHA check or independent behavior receipt passes. |
| Failing | Reproducible test, workflow, or runtime observation fails; source link attached. |
| Missing | Required source, asset, manifest, permission, test, or evidence not found. |
| Needs testing | Implementation exists but required current-SHA tests have not run. |
| Sandboxed | Isolated execution receipt binds exact source SHA, environment, artifacts, and result. |
| Integration-tested | Connected component versions and integration outcome have an independent receipt. |
| Live-verified | Authorized live observation with timestamp, scope, and evidence. |
| Production-ready | Applicable function, security, rights, privacy, performance, observability, recovery, owner, and rollout gates pass. |

No status is inferred from filenames, workflow definitions, old green runs, or the existence of a sandbox directory.

## Data-science measurement contract

Current metadata scan measures:
- Organization and repository coverage with inaccessible and incomplete counts.
- Open issues and PRs with stable source references.
- Workflow run totals, completed, pending, successful, failed, and failure/success rates.
- Workflow rate denominator: completed runs with a non-null conclusion in the configured 30-day window.
- Test-file presence rate with the number of successfully scanned repositories as denominator. This is not test pass rate.
- Median open issue and PR counts per repository.
- Missing repository foundations and failure-family/severity distributions.
- Canonical model target count, weights/checkpoint path presence, training receipt path presence, production ledger summary, runtime connection and sandbox receipt counts.
- Source scan tracked/eligible files, generated exclusions, oversized/unreadable/symlink skips, findings by category and severity, and blocked repositories.

Do not interpret tracked artifact path presence as valid artifact contents, verified weights, training, or mastery. The scanner records exact evidence source URLs and distinguishes unknown from zero.

Future metrics require new source receipts before reporting: test pass/skip/flaky rates, time-to-diagnosis, time-to-verified-fix, repair success and regression rate, sandbox escape/security incidents, p50/p95 runtime and memory by test family, cache hit rate, dependency setup time, evidence staleness/completeness, and cost per verified capability. No fabricated metric or denominator is allowed.

## Buddy learning and repair safety

The portfolio scanner feeds source-linked learning requests into buddy/bootcamp/portfolio_repair_intake.py and the existing buddy/bootcamp/live_learning_bridge.py. The existing FleetExecutor remains the execution authority.

Buddy's engineering loop:
observe -> classify -> retrieve sources -> baseline -> reproduce -> root cause -> repair candidate -> focused test -> regression -> independent verification -> teach-back -> record -> repeat

Buddy may automatically perform only the existing allowlisted deterministic generated-artifact repairs. General source-code repair requires isolated execution, bounded permissions, regression evidence, and review-only PR promotion. No automatic merge, deployment, credential change, paid compute, training, or production promotion is granted by this pipeline.

All exercise/repair material defaults to training_eligible=false and rights_status=REVIEW_REQUIRED. Public repository visibility is not training permission. Private user/tenant data and holdouts stay private unless explicit scoped authorization permits use.

## Source map for external engineering help

Start with BUDDY_ENGINEERING_INDEX.md. It lists canonical architecture, workflows, registries, learning runtime, evidence, data policy, current known gaps, and issue/PR links. Use the exact source files and commit SHAs before recommending changes. Prefer existing runtime contracts and avoid creating duplicate scanners, taxonomies, ledgers, or Bootcamp execution paths.


## Daily per-repository and 120-target learning cycle

The trusted daily workflow now runs buddy/bootcamp/daily_learning_cycle.py after the organization portfolio scan and 120-package catalog are built. It consumes the current repository inventory and the exact daily package catalog; it does not hardcode the repository count.

Each of the 120 independent model targets receives six distinct daily work requests:
1. Study one authorized lesson and complete teach-back/knowledge checks.
2. Complete one bounded coding exercise in an isolated sandbox.
3. Attempt a full-weight training run only after per-target rights, dataset, holdout, license, signed ticket, compute, and protected-worker approvals.
4. Complete one rights-cleared image-distillation exercise with visual provenance and independent evaluation.
5. Run a target-specific benchmark and unseen transfer challenge.
6. Receive independent grading, explain missed rubric dimensions, and create remediation work.

Each accessible repository receives five daily work requests: architecture/contract review, safe focused test attempt, current failure diagnosis, source-linked teach-back, and independent grade. Inaccessible repositories remain explicit blockers. Repository test attempts must use the approved sandbox; the portfolio source scanner remains read-only and never executes repository code.

The daily cycle writes:
- artifacts/buddy-daily-learning-cycle.json
- reports/BUDDY_DAILY_LEARNING_CYCLE.md

The machine-readable queue records stable daily task IDs, model/repository identity, source references, task-specific rubrics, required receipts, execution status, grading requirements, and blocked repositories. Model grading rubric minimum is 85/100, with critical-failure stops. Mastery requires three independent verified passes, unseen transfer, regression and safety passes, and fresh signed evidence.

The full-weight training task is separately blocked until every required authorization is present. It requires exact 54,342,144 trainable parameters, optimizer steps greater than zero, measured weight-tensor delta, checkpoint hash and reload, dataset/split manifests, and independent holdout/regression evaluation. A generated recipe, daily package, task request, LoRA-only update, or successful test does not count as a full-weight update.

**Execution truth boundary:** this cycle builder prepares work; it does not execute tasks, start training, grade runtime attempts, update weights, or award mastery. Until the signed isolated FleetExecutor and protected training worker are connected, the queue must report zero attempts, zero grades, zero passes, and zero mastery awards. The existing hourly continuous-learning workflow remains a CI/evidence checkpoint; it is not proof of an always-running model-training worker.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/bootcamp/daily_learning_cycle.py](../buddy/bootcamp/daily_learning_cycle.py); focused test: [tests/test_buddy_daily_learning_cycle.py](../tests/test_buddy_daily_learning_cycle.py).
- Component: [buddy/bootcamp/daily_package_builder.py](../buddy/bootcamp/daily_package_builder.py); focused test: [tests/test_buddy_daily_package_builder.py](../tests/test_buddy_daily_package_builder.py).
- Component: [buddy/bootcamp/portfolio_repair_intake.py](../buddy/bootcamp/portfolio_repair_intake.py); focused test: [tests/test_buddy_portfolio_repair_intake.py](../tests/test_buddy_portfolio_repair_intake.py).
- Component: [tools/render_buddy_training_readiness.py](../tools/render_buddy_training_readiness.py); focused test: [tests/test_render_buddy_training_readiness.py](../tests/test_render_buddy_training_readiness.py).
