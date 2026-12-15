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
- Public registry metadata discovery requires an explicit `external_discovery=True` from the host. It does not invoke an external model, download packages or execute code.
- Knowledge-gap persistence is opt-in and requires the host to mark the query redacted. Gap records are written under ignored `.dreamco/`, never the public guide catalog or website data.


## Internal-first Buddy query routing

- `buddy_knowledge_router.py` is the shared query entry point: it retrieves approved guide documents first, then ranks matching lessons from the shared Bootcamp registry, then returns an explicit knowledge gap.
- Any Fleet task can set `learning_task: true`; `FleetExecutor` then routes the original objective through Buddy's internal-first learning router before the selected engine or model is invoked. It returns internal guide content or a Bootcamp study assignment without calling a model. If no internal route exists, external model fallback is disabled unless the task explicitly sets `allow_external_learning_fallback: true`.
- Internal learning defaults to the `read_only` permission level. External model fallback is disabled unless the task explicitly sets `allow_external_learning_fallback: true`; that fallback is attempted only after an internal gap.
- Direct callers can use `buddy.fleet_runtime.router.complete_learning()` for the same internal-first behavior.
- A Bootcamp lesson is a study assignment, not a completed answer or mastery claim. The route records `queued_not_studied` and never awards mastery.
- The router never invokes a model, contacts a registry, downloads a package, or executes external code. External discovery remains a separate, explicit opt-in action.
- Gap persistence is off by default because raw user queries should not be written to repository files without a deliberate caller choice. Set `record_gap=True` only when the caller is authorized to persist that query.
- Results expose whether the route was an approved internal guide, a Bootcamp lesson, or a knowledge gap. External model routing is always reported as not performed.


## Engineering action learning ledger

`engineering_action_trace.py` records the observable steps used to engineer and verify DreamCo: repository and branch identity, exact commit, verified file hashes, curriculum IDs, workflow/run/job/step references, tool name and sanitized input summary, Gmail read-only action category, outcome, evidence status, and reviewer decision.

- The default SQLite ledger is stored under `~/.dreamco/engineering_action_traces.sqlite3`, outside the repository. Tests use isolated temporary databases.
- Gmail capture is limited to read-only `search_threads` and `get_thread` action metadata. The ledger never stores email bodies, subjects, recipients, raw search queries, attachments, or message content. Opaque thread IDs remain private evidence pointers and are omitted from exported training examples.
- Secret-like keys, email addresses, bearer credentials, API tokens, private keys, raw body fields, prompt/instruction text, and unsupported values are filtered or redacted before persistence.
- Failed, blocked, proposed, and unverified events are retained for diagnosis; they are not silently converted into successful training examples.
- Training export accepts only exact events marked `VERIFIED`, assigned to the train split, independently labeled correct, privacy-reviewed, permission-approved, rights-verified, and linked to an independent holdout. Holdout, failed, unverified, unreviewed, and unapproved events are excluded.
- Exported examples retain exact branch/commit/file/workflow/curriculum provenance and the tool category, but never private Gmail thread IDs or message content.
- The ledger records action/result facts and concise decision summaries, not hidden chain-of-thought. It teaches reproducible engineering operations, safe tool use, root-cause validation, and evidence discipline.

Run the contract locally with:

```bash
python -m unittest tests.test_engineering_action_trace -v
```

A passing ledger contract proves only safe trace handling and export gates. It does not prove Buddy has trained on the records or achieved the 92% independently graded reporting threshold.
