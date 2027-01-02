# Buddy Resumable 256-Shard Test Matrix

## Purpose

The workflow `.github/workflows/buddy-resumable-test-matrix.yml` distributes discovered repository tests across 256 deterministic shards. Each shard is a separate GitHub Actions job with a six-hour job ceiling. The scheduler limits active matrix jobs to 20 at a time; 256 jobs are not assumed to run simultaneously.

## Execution sequence

Each shard discovers test files using repository test naming conventions and runs its assigned tests in two phases:

1. `initial` — run each assigned test, retrying a failure once in the same workflow run.
2. `regression_retest` — run each test again after its initial pass, also retrying a failure once.

A failing test does not stop the other tests assigned to the shard. Its exact path, exit code, bounded stdout/stderr, attempt number, and timestamp are saved as evidence. The test remains pending until a later attempt exits successfully.

## Checkpoints and continuation

- Each test is keyed by its repository-relative path and content SHA-256. A changed test file is treated as new work.
- Each shard writes its state atomically after attempts and uploads state plus diagnostics as a 30-day artifact.
- The continuation workflow downloads the previous run's shard artifacts and dispatches another pass only when a shard exhausted its time budget or its report is missing.
- Persistent test failures are retried once within each phase, then held for diagnosis instead of blindly burning five more full matrix runs. A new commit clears prior completion/failure blocks so changed code receives a fresh test pass.
- Automatic continuation is bounded to five additional passes. Persistent failures then require diagnosis and a code repair; the system does not hide or waive them.
- A missing checkpoint is treated as unfinished work, never as a pass.

## Runtime and cost controls

The job timeout is 360 minutes. The test process budget is 19,800 seconds (5 hours 30 minutes), leaving a 30-minute margin to write and upload checkpoint artifacts before GitHub terminates the job. A shard exits early when its work is complete; six hours is a ceiling, not a requirement to idle or repeat already-passing work indefinitely.

The matrix uses at most 20 concurrent jobs to match the initial operating target while respecting actual GitHub runner availability and plan limits. GitHub may queue jobs; it does not guarantee 20 runners are always available.

## Safety and truth boundaries

- Workflow permissions are read-only for repository contents; no repository secrets are passed to test processes.
- Tests run with `DREAMCO_NETWORK=off`, `DREAMCO_EXTERNAL_WRITES=forbidden`, and `DREAMCO_TEST_MODE=1`. These are policy signals for test code, not an operating-system network firewall.
- Only test files discovered under `tests/` are executed; commands are built from file type and passed as argument arrays, not shell strings from a manifest.
- A zero exit code is required to mark a test phase complete.
- This workflow tests repository code. It does not launch model training, modify model weights, approve external compute, or certify Bootcamp mastery.
- Training and six-hour model experiments remain separate, explicitly authorized workloads with their own checkpoints, budgets, and evidence gates.

## First verification

The pull-request contract job checks deterministic sharding, test discovery, safe command construction, and continuation limits. The full 256-shard run is manually dispatched after the pull request is merged.

## Failure-learning and daily distillation integration

The matrix summary job converts failed test receipts and time-budgeted pending work into metadata-only lesson candidates using the existing `tools/buddy_failure_learning.py` classifier and MasterBot routing. It does not copy stdout/stderr, secrets, or arbitrary test output into lesson records. Test failures route to the quality/testing owner (MasterBot 63) with code-lab collaboration (MasterBot 41); timeout observations remain unverified.

The scheduled `benchmark-lessons-daily.yml` workflow retrieves only the pre-sanitized `buddy-resumable-test-failure-lessons` artifact from the latest completed manual matrix run; it does not download raw shard logs. It republishes the JSON evidence record plus Mermaid learning-flow digest as a 30-day artifact. If no run or sanitized artifact exists, the report explicitly leaves missing evidence unknown.

A candidate is not a verified lesson and is never automatically admitted to training. Promotion requires reproduction of the original failure, an isolated repair, targeted and full regression passes, an independent holdout, safety checks, and human review. This integration does not train any of the 65 model weights or claim Bootcamp mastery.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [tools/buddy_failure_learning.py](../tools/buddy_failure_learning.py); focused test: [tests/test_buddy_failure_learning.py](../tests/test_buddy_failure_learning.py).
