# Buddy Mastery Bootcamp

The bootcamp is a closed-loop learning program for Buddy. It does not claim mastery because a lesson was read; it requires measurable benchmark evidence.

See the [Capability Mastery and Revenue Operations Curriculum](../../docs/BUDDY_CAPABILITY_MASTERY_AND_REVENUE_CURRICULUM.md) for the complete capability map, commercial task playbooks, division model-weight pathway, per-run learning order, resource-summary standard, benchmark-guide requirements, and repository-wide completion gates.

## Daily cycle

1. Inspect benchmark history.
2. Select the largest high-impact capability gap.
3. Choose the study resource with the best expected improvement per minute.
4. Study authorized material.
5. Build a small sandbox exercise.
6. Run the targeted benchmark.
7. If it fails, classify the failure and choose the next prerequisite/resource.
8. If it passes, run an unseen holdout.
9. Run regression tests.
10. Record score delta, time, cost, retries and external calls.
11. Promote only after repeated validated success.

## Graduation

A capability graduates when it repeatedly passes its target benchmark, passes an independent holdout, and introduces no unacceptable regression. Graduation is versioned so a later failure can reopen the capability for study.

## Efficient learning

The bootcamp favors targeted remediation over broad rereading. It uses benchmark failures as the curriculum driver, tracks which resources improve which capabilities, and can reuse authorized evidence for future learners/models without exposing client data or copying restricted external material.

## freeCodeCamp source and division queues

The public freeCodeCamp channel is registered as a metadata-only discovery source at `buddy/bootcamp/sources/freecodecamp/`. The scheduled catalog job discovers public video metadata and assigns multi-label subject tags. It does not download video/audio or scrape transcripts.

Generate deterministic study candidates for the canonical 65 divisions with:

```bash
python tools/sync_freecodecamp_catalog.py
python tools/build_freecodecamp_division_queues.py
python tools/build_freecodecamp_division_queues.py --check
python -m unittest discover -s tests -p 'test_freecodecamp_division_queues.py' -v
```

The generated division queue contains up to 30 ranked candidate references per division by default and is retained as a GitHub Actions review artifact rather than a committed 45,000-line duplicate snapshot. Each division receives shared technical foundations plus explicitly mapped specialty tracks. A division without a defensible specialty mapping receives a foundation-only queue and remains flagged for owner review; the planner does not invent a specialty.

Every queued item starts as `queued_not_studied`. Rights review remains required, and media/transcript ingestion and training eligibility remain false. A queue item can advance only after authorized study material is turned into an original lesson or notes, a sandbox exercise is completed, and targeted, holdout, and regression evidence is recorded. Queue generation itself never changes a model or grants mastery.

Learning evidence is evaluated by `tools/validate_freecodecamp_learning_evidence.py`. Its result distinguishes rights-pending, study-pending, studied-but-unverified, and mastered. Mastery requires verified rights evidence, a study attestation and original-notes hash, a passed sandbox artifact, and separate target, holdout, and regression run IDs. Even a mastered capability record does not authorize training on the source material; training rights remain a separate review.

## Complete freeCodeCamp routing into Buddy's live study scheduler

The full source-route manifest is generated with `python tools/build_freecodecamp_routes.py` for audit/review artifacts. It keeps one route record for every discovered video and grants all 65 divisions catalog access; subject tags add specialty recommendations without hiding the shared catalog. Unclassified items remain discoverable through a review lane.

Buddy's runtime adapter is `buddy.learning.freecodecamp_source`. It reads the canonical FreeCodeCamp catalog directly and validates the complete inventory plus the 65-division registry; it does not depend on a committed generated route snapshot.

- `resources_for_division(division_id)` returns every catalog candidate for that division.
- `select_next_for_division(division_id, capability_gaps, recent=...)` delegates next-lesson selection to the existing evidence-driven study scheduler.
- Each resource points to the original official source and prescribes original notes, sandbox practice, target benchmark, holdout, and regression steps.

This is a real route into the scheduler, not an automatic video-watching claim. The scheduler selects a lesson; a worker or learner must open the official source and complete the study and practice steps. Video/audio downloads, transcript ingestion, and model training remain disabled unless separately authorized. The CI workflow regenerates and validates the complete route manifest as an artifact and runs the adapter tests. The committed catalog remains partial until the verified refresh is reviewed and committed; runtime study remains fail-closed while it is partial.

## Temporary study-download cleanup

If an authorized study worker needs temporary files, it must create an attempt-scoped workspace with `buddy.learning.study_artifact_cleanup.study_download_workspace(base_dir)`. The context manager removes that workspace in a `finally` block after success, failure, or cancellation. It refuses paths outside the configured managed root and does not follow symlink workspaces.

Keep learning evidence, provenance, benchmark results, and original learner-authored notes in the approved evidence store outside this temporary directory. Do not upload media or temporary study files as GitHub Actions artifacts or commit them to the repository. The current freeCodeCamp catalog workflow reads metadata only; it does not download lesson media. GitHub-hosted runner files are also discarded when each job's ephemeral runner is torn down.

## DreamCo-authored lesson factory

External sources are reference inputs, not the curriculum output. Buddy must create an independently authored DreamCo lesson for each selected division/capability gap. A lesson package includes:

- fresh, plain-language explanation and learning objectives
- original worked examples and code or domain examples
- guided, independent, and stretch practice
- a hands-on project with acceptance criteria
- quiz questions with original answer explanations
- sandbox tasks, targeted benchmark, unseen holdout, and regression checks
- accessibility notes, prerequisites, source provenance, and rights status

The lesson contract is `buddy/bootcamp/sources/original-lesson.schema.json`; use `buddy/bootcamp/templates/original-lesson.md` as the authoring template. Validate JSON lesson packages with:

```bash
python tools/validate_original_lesson.py path/to/lesson.json
python -m unittest tests.test_original_lesson -v
```

The authoring policy forbids copying transcripts, course text, exercises, or answer keys. Public metadata and source links may identify topics; actual source material may be used only within the applicable permission. Mark every lesson with provenance and rights review. Training DreamCo model weights on source-derived material remains disabled unless a separate rights approval explicitly permits it. Original DreamCo-authored lesson assets can be stored and reused under DreamCo's own content policy, subject to review.

## Daily original-lesson production target

The daily target is five original DreamCo lesson packages for each of the 55 domain divisions (275 planned slots per UTC day). The 20 shared-platform MasterBots are counted separately in the 65-MasterBot inventory and are not additional domain divisions in this lesson-plan crosswalk. A slot remains `queued_not_created` until the lesson, rights review, schema validation, sandbox results, target and holdout benchmarks, and regression evidence are complete. A work plan is not a completed lesson.

## Engineering Intelligence Academy

The Engineering Intelligence Academy is part of Software and Platform Engineering and extends the existing GitHub Foundations, CI/CD/MLOps, failure-learning, and Buddy mastery systems. It is not a new division or competing curriculum engine.

- **Instructor:** GPT-6 demonstrates safe, observable repository engineering steps and independently grades Buddy.
- **Student:** Buddy studies verified examples, reproduces repairs in isolated branches/sandboxes, explains the method, and completes unseen transfer tasks.
- **Evidence source:** minimized Gmail GitHub-alert classifications correlated to authoritative GitHub workflow, job, step, commit, branch, test, and PR evidence.
- **Learning record:** `buddy/learning/engineering_action_trace.py` records redacted action/result facts with exact provenance. Raw Gmail bodies, secrets, private user data, and hidden reasoning are excluded.
- **Assessment:** `buddy/learning/engineering_competency.py` creates a fresh 100-question examination for each unique repository test cycle. The exam covers ten domains and requires at least 92/100 plus independent practical verification.
- **Remediation:** below 92%, or any failed practical/safety gate, routes Buddy back to targeted instruction and a new examination on the next test cycle.
- **Qualification:** passing permits only supervised, bounded engineering tasks. Human approvals for code-change review, merges, production deployments, paid compute, credentials, and model training remain separate.

See [Engineering Intelligence Academy and Qualification Contract](../../docs/bootcamp/GITHUB_FOUNDATIONS_AND_REPOSITORY_QUALITY.md#buddy-engineering-intelligence-academy) and [Buddy Learning](../learning/README.md). The implementation and its tests are being reviewed in PR #19523. Until exact-head CI and review pass, the academy is an implementation candidate, not a production-active feature.
