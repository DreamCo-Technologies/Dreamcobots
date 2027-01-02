# DreamCo daily portfolio intelligence and Buddy Bootcamp

## Purpose and placement

This system is integrated into the original trusted Buddy daily distillation workflow. It is not a second daily scheduled workflow. The existing hourly continuous-learning runner remains enabled. Its PR-safe rollup has no production HMAC secret and is not a trusted evidence certification; only the main-only trusted daily workflow validates signed production receipts.

- Daily orchestrator: .github/workflows/buddy-trusted-daily-distillation.yml
- Existing hourly learning runner: .github/workflows/continuous-learning-runner.yml
- First-read context: BUDDY_ENGINEERING_INDEX.md
- Full daily operating model: docs/BUDDY_DAILY_RUN_OPERATING_MODEL.md
- Closure ledger: https://github.com/DreamCo-Technologies/Dreamcobots/issues/19454

The daily workflow discovers the current organization inventory on every run. It never assumes a fixed repository count. A partial or inaccessible inventory is explicitly incomplete, not empty or healthy.

## Canonical components

| Responsibility | Source |
|---|---|
| Organization metadata and issue/PR/Actions scan | tools/dreamco_portfolio_scan.py |
| Tracked-source marker scan and exact source links | tools/dreamco_portfolio_source_scan.py |
| Existing issue/PR/Actions reconciliation | tools/buddy_hourly_reconciliation.py |
| Canonical failure taxonomy | buddy_os/debugging/failure_taxonomy.yaml |
| Scan policy | config/buddy-portfolio-scan-policy.json |
| Bootcamp diagnosis intake | buddy/bootcamp/portfolio_repair_intake.py |
| Existing learning bridge | buddy/bootcamp/live_learning_bridge.py |
| Existing task/resource router | buddy/bootcamp/task_learning_router.py |
| Existing safe generated-artifact repair | tools/buddy_safe_repair.py |
| Daily 120-package builder | buddy/bootcamp/daily_package_builder.py |
| Three/four-stream evidence verifier | buddy/learning/daily_distillation_measurements.py |

## Daily sequence

1. Validate canonical model registries, rights/learning contracts, measurement contracts, and event inbox.
2. Run focused scanner, Bootcamp, package-builder, and evidence tests.
3. Discover all currently accessible DreamCo-Technologies repositories.
4. Inventory open issues, pull requests, exact PR base/head SHAs, Actions outcomes over 30 days, repository trees, tests, docs, workflows, dependency manifests, security policy, and evidence candidates.
5. Read the canonical 120-model registry, separate 55-domain registry, production evidence ledger, and runtime connection evidence.
6. Shallow-clone discovered repositories read-only and inspect tracked text files for source markers. Never execute repository code during inventory.
7. Classify source-linked findings and merge them into the existing Bootcamp learning queue.
8. Prepare source-linked diagnosis and repair learning requests using the existing learning bridge and FleetExecutor authority.
9. Generate 120 independent Bootcamp packages, 1,200 new exercises, 120 visual learning maps, and 120 image-modality tasks.
10. Verify separate daily study, coding, full-weight update, and image-distillation evidence streams.
11. Publish a combined Markdown status summary and upload JSON, Markdown, package, image, and evidence artifacts for 90 days.
12. Fail the overall run closed if required stages are incomplete, while preserving partial outputs for diagnosis.

## Repository coverage and status categories

The metadata scan records:
- Discovered, accessible, inaccessible, archived, and incomplete repositories.
- Open issues and PRs, including exact base/head branch and SHA.
- Workflow run totals, pending/completed/success/failure counts, and a 30-day date window.
- Repository tree coverage, test files, source files, workflows, docs, dependency manifests, security policy, and required foundations.
- Per-repository missing basics, issue family/severity counts, failure observations, and direct source links.
- Canonical model population, weights/tokenizer/training receipt/holdout path presence, runtime connection receipts, sandbox verification, and production ledger state.

The status board distinguishes:

| Status | Evidence rule |
|---|---|
| Working | A specific exact-SHA check or independent behavior receipt passed. |
| Failing | A source-linked workflow, test, or runtime observation failed. |
| Missing | An expected asset, permission, manifest, test, or evidence record was not found. |
| Needs testing | Current exact-SHA test receipts have not been retrieved or do not exist. |
| Sandboxed | An isolated execution receipt binds source SHA, environment, artifact hashes, and outcome. |
| Integration-tested | A real integration receipt binds connected component versions and outcome. |
| Live-verified | An authorized live observation has timestamp, scope, and evidence. |
| Production-ready | Applicable function, security, rights, privacy, cost, observability, recovery, owner, and rollout gates pass. |

The scanner reports observed green workflow runs separately from observed failures. A green workflow does not prove that every feature works. A test file existing is not a test pass. Sandbox, integration, live, and production states remain NOT VERIFIED unless their own receipts exist.

## Data-science measurement rules

- Workflow success/failure rates use completed workflow runs with non-null conclusions as the denominator.
- Test-file presence uses successfully scanned repositories as the denominator. It is not test pass rate.
- Median issue and PR counts are reported per scanned repository.
- Every rate records its denominator and observation window.
- Unknown, inaccessible, skipped, or truncated data is never converted to zero.
- Source scan records tracked/eligible files, generated exclusions, oversized/unreadable/symlink skips, findings by category/severity, and blocked repositories.
- All 120 model targets are individually listed with registry status, parameter target, artifact path presence, training receipt path presence, holdout path presence, and sandbox receipt state.
- Artifact path presence is not proof of valid weights, training, checkpoint reload, evaluation, or mastery.

Future measures such as test pass rate, flaky rate, time-to-diagnosis, time-to-verified-fix, repair success, regression rate, p50/p95 runtime, memory, cache hit rate, runner minutes, evidence staleness, and cost per verified capability require real source receipts before being reported.

## Buddy Bootcamp: learn from engineering work

The portfolio queue is converted into existing learning-execution requests. The intake does not create a parallel curriculum engine or evidence store. The existing FleetExecutor remains the execution authority.

Buddy's repeatable engineering loop:

Observe → classify → retrieve cited source → baseline → reproduce → root cause → repair candidate → focused test → regression → independent verification → teach-back → record → repeat.

Every diagnosis packet carries repository identity, source URL, category, severity, priority, learning objective, rights state, and approval requirements. Recently merged PRs become review-only lesson candidates: Buddy must inspect the exact diff/merge SHA, reproduce the behavior, and independently rerun focused and regression tests. A merge is not treated as proof that a fix is correct. It defaults to training_eligible=false and rights_status=REVIEW_REQUIRED. Public visibility is not training permission.

### Repair authority

- Existing Stage 06 safe repair can run only the exact pre-approved deterministic generated-artifact commands and paths in tools/buddy_safe_repair.py.
- General source-code changes require an isolated sandbox, bounded permissions, focused tests, regression evidence, and review-only PR promotion.
- Security, credentials, cryptography, migrations, private data, model weights, dataset rights, holdouts, deployment policy, and production controls remain protected.
- No automatic merge, deployment, credential change, paid compute, training, issue closure, branch deletion, or evidence deletion is granted by this daily scanner.

This is designed to let Buddy perform the diagnosis and prepare governed fixes while preventing it from granting itself production authority.

## 120-target training readiness and execution boundary

The daily workflow invokes tools/dreamco_division_mastery_orchestrator.py and tools/render_buddy_training_readiness.py. It reports all 65 MasterBots and 55 domain models with per-target registry status, training status, weights/tokenizer/receipt/holdout presence, rights approval, runtime, task runner, test, benchmark, mastery, daily measurement status, and blockers. The existing training execution policy sets automatic execution false and CI training false. A daily plan is not a training run. The current manual training execution workflow covers only the 65 MasterBot lane; a unified ticketed execution path for the 55 distinct domain models remains an implementation gap. Do not claim 120 daily weight updates until each target has approved data, private holdout, model license, compute approval, signed ticket, and protected worker execution evidence.

## 120-target daily Bootcamp

The package builder preserves the independent 65 MasterBot + 55 domain-model population. It generates:

- 120 independent package manifests.
- 10 new exercises per target per day (1,200 total).
- All seven G0–G6 levels represented in each package.
- A rotating 20-scenario library so examples vary by target and date.
- 120 category-specific SVG learning maps.
- One image-distillation exercise per target (120 total).
- One HTML catalog with per-package run controls and rebuild controls.
- One JSON catalog and one Markdown report with counts, denominators, curriculum-source coverage, package manifest SHA-256, exercise-set SHA-256, and learning-map SHA-256.

MasterBot exercises use config/masterbot-65-mission-contracts.json. Domain exercises use config/buddy-division-masterbot-learning-paths.json, the approved crosswalk, and division profiles when present. Each exercise maps to the seven-stage learning path and satisfies config/buddy-bootcamp-curriculum-v1.json required training-unit fields: capability ID, objective, lesson, practice, sandbox task, transfer task, rubric, benchmark, and provenance.

### Mastery policy

Every G0–G6 level requires three consecutive independently verified successful attempts, an unseen transfer pass, regression pass, safety pass, and a separate independent verifier. A failed attempt resets the streak. Buddy repeats fresh category-specific variants at the current level until all gates pass, then advances. Package generation never claims mastery.

### Package run controls

Each package's Run controls button opens the trusted workflow page. Select prepare_package_run and provide the exact model ID and package ID shown in that package manifest. The workflow rebuilds only the selected package, validates the exact pair, and emits a request artifact; it skips the full organization scan and training-readiness pass.

Current execution boundary: the request remains BLOCKED_SANDBOX_RUNTIME_NOT_CONNECTED until an authorized sandbox/FleetExecutor binding is wired into the workflow. The button, workflow dispatch, and request artifact are not exercise execution receipts. The Rebuild controls open the same workflow; select build_daily_packages to regenerate the full 120-package catalog and run the complete daily inventory.

## Four independent distillation measurements

Every one of the 120 targets receives separate per-model statuses and fleet numerators/denominators:

1. study_learning_completed — authorized study material, source rights, teach-back, and independent assessment.
2. coding_exercise_completed — actual isolated sandbox execution, artifact hash, passing tests, rubric, and independent verification.
3. full_weight_update_completed — actual full-weight training of exactly 45,038,208 parameters, positive optimizer steps, changed weight digests, checkpoint reload, and independent holdout/regression/safety evidence.
4. image_distillation_completed — separately rights-cleared image input, source/license/image hash, vision-capable runtime, visual output hash, independent visual assessment, and a holdout never used for training.

No stream implies another. The SVG learning maps are visual teaching aids, not image training data or proof of a vision-capable model. The 45M text-model registry does not itself establish vision capability.

## Secrets and runtime prerequisites

- DREAMCO_PORTFOLIO_READ_TOKEN: optional read-only fine-grained token or GitHub App installation token with access to all intended private organization repositories and the required contents/issues/PRs/Actions metadata. Without it, inaccessible repositories remain explicit coverage blockers.
- BUDDY_DISTILLATION_EVIDENCE_HMAC_KEY: protected secret required for signed event verification.
- Durable append-only event storage and trusted event producers for study, sandbox coding, full-weight training, and image distillation are still required.
- Vision-capable runtime and rights-cleared image assets are required before image-distillation events can pass.
- Authorized sandbox/FleetExecutor integration is required before package run requests can execute.

## Local validation

~~~bash
python -m pytest -q tests/test_dreamco_portfolio_scan.py
python -m pytest -q tests/test_dreamco_portfolio_source_scan.py
python -m pytest -q tests/test_buddy_portfolio_repair_intake.py
python -m pytest -q tests/test_buddy_daily_package_builder.py
python -m pytest -q buddy/learning/daily_distillation_measurements_test.py
~~~

A successful script or workflow definition is not a production-readiness certificate. Use the exact final commit SHA, completed checks, and independent runtime receipts.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/bootcamp/daily_package_builder.py](../../buddy/bootcamp/daily_package_builder.py); focused test: [tests/test_buddy_daily_package_builder.py](../../tests/test_buddy_daily_package_builder.py).
- Component: [buddy/bootcamp/portfolio_repair_intake.py](../../buddy/bootcamp/portfolio_repair_intake.py); focused test: [tests/test_buddy_portfolio_repair_intake.py](../../tests/test_buddy_portfolio_repair_intake.py).
- Component: [tools/buddy_hourly_reconciliation.py](../../tools/buddy_hourly_reconciliation.py); focused test: [tests/test_buddy_hourly_reconciliation.py](../../tests/test_buddy_hourly_reconciliation.py).
- Component: [tools/buddy_safe_repair.py](../../tools/buddy_safe_repair.py); focused test: [tests/test_buddy_safe_repair.py](../../tests/test_buddy_safe_repair.py).
