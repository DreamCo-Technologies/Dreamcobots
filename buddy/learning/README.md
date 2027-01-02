# Buddy Learning

Buddy's learning system separates **evidence collection** from **mastery claims**.

## Pipeline

- `action_failure_learning.py` — stable signatures and failure taxonomy.
- `benchmark_progress.py` — pass-rate/native-pass-rate calculations and mastery gating.
- `benchmark_learning_policy.json` — repeated-pass, holdout, regression, and dependency policy.
- `LEARNING_FROM_FAILURES.md` — failure-to-retest evidence contract.
- `record_buddy_benchmark_learning.py` — converts deterministic benchmark output into durable evidence.
- `study_resource_scheduler.py` — selects the next study source from unresolved capability gaps.
- `study_data_schema.json` — categorizes study evidence for authorized future training/reuse.

The benchmark runner remains the source of truth for benchmark execution. The recorder only serializes its result for later comparison; it does not execute untrusted output or alter production code.

## Mastery

A passing run is not automatically mastery. Buddy's policy requires repeated native passes, an independent holdout, and regression protection before a capability is promoted.

## Adaptive study loop

`benchmark failure -> capability gap -> rank resources -> study authorized material -> sandbox practice -> targeted retest -> holdout -> regression -> mastery`

The Top-1000 study curriculum is separate from the protected DreamCo model catalog. Resources are ranked by relevance to failures, technical authority, hands-on value and freshness. Study evidence is categorized by source, capability, material type, benchmark and provenance so authorized learning artifacts can later support other users/models without exposing private/client data.

## Universal library knowledge

- `universal_library_registry.py` searches only approved, rights-eligible DreamCo library guides and records internal knowledge gaps without automatic external routing.
- `library_registry_discovery.py` performs opt-in metadata-only queries against 10 registered adapters (npm, Maven Central, MetaCPAN, crates.io, NuGet, RubyGems, Packagist, Hugging Face model/dataset metadata, and exact-name PyPI lookup). It never downloads or executes package code. The other 28 ecosystem lanes remain explicitly marked for manual first-party catalog review.
- `course_track_registry.py` exposes the 38 existing library ecosystem discovery lanes, all 531 unverified candidates parsed from the existing library mastery curriculum, and approved library guides in the shared 55-domain / 65-MasterBot lesson queue.
- `tools/create_buddy_library_guide_draft.py` creates review-required guide skeletons; it cannot grant rights or approve a guide.
- `tools/buddy_library_knowledge.py` exposes search, gap, report and explicit opt-in discovery commands.

A guide enters internal search and the course queue only after it is approved and passes the guide evidence and rights checks. Drafts, stale items and blocked items remain visible in the coverage report but are not presented as Buddy knowledge.

## Runtime bridge and local retrieval

- `runtime_bridge.py` exposes `BuddyLearningBridge.library_knowledge()` and `library_learning_queue()` and `library_coverage()` to the host-mediated Buddy runtime; the queue is scoped to a canonical division or MasterBot lane.
- `buddy/datasets/unknown_router.py` invokes the same internal-first route for library, framework, SDK, package and API questions; it reuses the existing explicit external-discovery gate.
- The bridge searches approved internal guides first through `foundry.local_rag.LocalRagStore`; the index is local, dependency-free TF-IDF and does not call an embedding or frontier model.
- An unapproved/missing guide returns a gap and any matching seed candidates, clearly labeled as unverified.
- Public registry metadata discovery requires an explicit `external_discovery=True` from the host. It does not download packages or execute code.
- Knowledge-gap persistence is opt-in and requires the host to mark the query redacted. Gap records are written under ignored `.dreamco/`, never the public guide catalog or website data.

## Internal-first Buddy query routing

- `buddy_knowledge_router.py` is the shared query entry point: it retrieves approved guide documents first, then ranks matching lessons from the shared Bootcamp registry, then returns an explicit knowledge gap.
- Any Fleet task can set `learning_task: true`; `FleetExecutor` routes the objective through Buddy's internal-first learning router before the selected engine or model is invoked. It returns internal guide content or a Bootcamp study assignment without calling a model. External fallback remains disabled unless explicitly authorized by the task.
- Internal learning defaults to the `read_only` permission level.
- A Bootcamp lesson is a study assignment, not a completed answer or mastery claim. The route records `queued_not_studied` and never awards mastery.
- The router never invokes a model, contacts a registry, downloads a package, or executes external code. External discovery remains a separate, explicit opt-in action.
- Gap persistence is off by default because raw user queries should not be written to repository files without deliberate authorization.

## Engineering action learning ledger

`engineering_action_trace.py` records observable engineering actions, exact repository/branch/commit identity, verified file hashes, curriculum IDs, workflow/run/job/step references, sanitized tool summaries, Gmail read-only action categories, outcomes, evidence status, and independent reviewer decisions.

- The default SQLite ledger is `~/.dreamco/engineering_action_traces.sqlite3`, outside the repository.
- Gmail capture is limited to read-only labels and minimized metadata. Do not open or persist raw message bodies, subjects, recipients, attachments, secrets, or unrelated personal data; correlate failure causes from authoritative GitHub run/job/step evidence.
- Failed, blocked, proposed, and unverified events remain available for diagnosis but cannot become positive training examples.
- Training export requires VERIFIED status, train split, independent correct label, privacy review, explicit permission, source-rights verification, and a separate holdout assignment.
- The ledger stores observable action/result facts, not hidden chain-of-thought.

## Engineering Intelligence Academy and 92% qualification

`engineering_competency.py` creates a fresh, cycle-specific examination of exactly 100 questions after each repository test cycle. It covers GitHub/branches, Gmail failure investigation, CI/CD, Python/C/Rust/Swift selection, testing/sandboxing, pull requests/issues, Bootcamp/model training, security/production, data/evaluation, and failure recovery/operations.

- `tools/create_buddy_engineering_exam.py` creates a fresh exam bound to owner/repository, branch, exact 40-character commit SHA, and test-run ID. It writes only the student question set to a local file with restrictive permissions; the private answer key remains in `~/.dreamco/engineering_action_traces.sqlite3`. Run it on a persistent trusted local runner, not an ephemeral hosted runner that would discard the private grading ledger.

- Each exam is keyed to a unique repository test-cycle ID; duplicate cycle IDs are rejected. The question set and private answer key are stored in `~/.dreamco/engineering_action_traces.sqlite3` outside the repository; `load_exam()` reloads the instructor-side grading record. Only the question set is presented to Buddy.
- Buddy must answer all 100 questions. The minimum objective score is 92/100.
- A score of 92–99/100 permits supervised engineering only; it does not count as mastery. Scores below 92 or failed practical checks require targeted remediation followed by a new, cycle-specific examination.
- Full engineering mastery requires three distinct exam forms, each scored 100/100 with all five practical checks passing and an independent signed reviewer attestation. Reused question-set hashes, duplicate cycles, modified grading results, and unpersisted results are rejected.
- Qualification requires an Ed25519-signed reviewer attestation from an identity listed in `config/buddy-engineering-reviewers.json`; the policy is default-deny and ships with no trusted reviewers.
- The signed attestation binds the reviewer, candidate, exact exam cycle, question-set SHA-256, all five practical check results, and their evidence references. Evidence references must be GitHub Actions run URLs or full SHA-256 digests.
- Self-review, untrusted reviewers, unsigned evidence, altered evidence references, and failed practical checks are rejected even at 100/100.
- Results record correct/incorrect counts, failed question IDs, practical evidence results, reviewer identity, review timestamp, attestation digest, and qualification state.
- An administrator must add a trusted reviewer's public Ed25519 key through a reviewed policy change; the corresponding private key must remain outside the repository and must never be committed.
- Passing grants supervised engineering autonomy only. Merge, deployment, paid compute, and model-training authorization remain separate human-controlled gates.
- The exam is a competency assessment; it does not itself train model weights or establish model mastery.

Run the contracts:

```bash
python -m unittest tests.test_engineering_action_trace -v
python -m unittest tests.test_engineering_competency -v
```

A passing unit test proves only the tested software contract. It does not prove Buddy has completed an exam, passed practical work, trained weights, or achieved production readiness.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [tools/create_buddy_engineering_exam.py](../../tools/create_buddy_engineering_exam.py); focused test: [tests/test_create_buddy_engineering_exam.py](../../tests/test_create_buddy_engineering_exam.py).
