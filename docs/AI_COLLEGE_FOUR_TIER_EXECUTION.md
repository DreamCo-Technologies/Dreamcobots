# AI College four-tier execution contract

## Purpose

This contract extends the canonical 65-lane MasterBot registry with explicit execution responsibility: 45 canonical domain lanes (IDs 1–45) plus 20 shared platform lanes (IDs 46–65). The repository also reconciles 55 domain portfolios by promoting ten supplemental portfolios; those ten remain separate from the canonical 45-domain/20-platform MasterBot registry and are not silently relabeled as MasterBots. The contract does not replace the existing 55-domain curriculum builder or six-module course system.

## Ordered execution model

1. **AI-first:** digital research, planning, drafting, coding, data analysis and simulation. Tool permissions and external side effects remain bounded.
2. **Robot / physical automation:** only tasks with a real physical executor. Hardware scope, hazard assessment, safety interlocks and emergency-stop procedures are mandatory.
3. **Human + AI + robot swarm:** the AI role, robot role and qualified human supervisor must be named. Handoffs, stop conditions, escalation and rollback are explicit.
4. **Human-mandatory:** regulated sign-off, bedside care, legal representation, accountable professional judgment and other high-stakes decisions remain with qualified humans. Assistance does not transfer liability or authority to an AI.

A task is routed by its actual execution responsibility, not by a blanket assumption that every task can or should be automated.

## Source-backed occupational mapping

The builder reads `config/masterbot-65-registry.json`, `config/generated/masterbot-55-domain-crosswalk.json`, and `config/ai-college-task-assignments.json`. The assignment scaffold contains all 65 lane IDs with four empty task arrays; this makes missing task coverage visible rather than pretending it is complete. The current owner-approved crosswalk has 45 primary domain links, 10 collaborator links for supplemental domain portfolios, and 20 shared-platform MasterBots (IDs 46–65), with zero unresolved MasterBot/domain mappings. The 10 collaborator-linked portfolios remain separate domain training targets and are not promoted into the 65 MasterBots. Exact-name matches without explicit owner approval remain proposals. Mapping approval does not authorize privileged routing, training, or production promotion. Each assigned task must include a source system, pinned source version, source record ID, occupation code, source URL and rights-review state. O*NET is the preferred occupational backbone, but task statements are never fabricated when a mapping is absent.

The generated 65 course shells intentionally mark empty tiers as `pending`. Missing data is not evidence that a tier is unnecessary. A future assignment-schema extension may mark a tier `not_applicable` only with a documented rationale and reviewer.

## O*NET task ingestion

O*NET 31.0 publishes a downloadable Task Statements dataset with occupation code, occupation title, task ID, task statement, task type, update date and domain source. The official database license is CC BY 4.0. DreamCo's importer preserves those source fields, the exact database version, a SHA-256 digest of the imported source file, and the required USDOL/ETA attribution.

Obtain the official O*NET 31.0 Task Statements CSV from [the O*NET database download page](https://www.onetcenter.org/database.html), then run:

```bash
python tools/import_onet_task_statements.py --input /path/to/Task\ Statements.csv --version 31.0
python -m unittest tests.test_import_onet_task_statements -v
```

The importer writes reviewable JSONL candidates to `stages/02_curriculum/onet_task_candidates.jsonl` and a Buddy-compatible index to `data/onet/onet-task-index.json`. The index matches the existing O*NET parser in `buddy/learning/course_track_registry.py`; that adapter exposes imported task records only as `authoring_backlog` items, with owner review required and model-training eligibility disabled. The index is marked complete only when the imported row count matches the expected count for the pinned release (18,838 for the current O*NET 31.0 Task Statements file) and no incomplete rows were skipped. It does not assign a DreamCo lane or execution tier. Candidate mappings remain pending until separate lane, tier, privacy, rights and training-policy review. The importer rejects missing source columns and duplicate occupation/task identifiers. A SHA-256 digest is an integrity check, not a cryptographic signature.

## Generate and test

```bash
python tools/build_ai_college_task_routing.py
python -m unittest tests.test_build_ai_college_task_routing -v
```

Output defaults to `stages/02_curriculum/ai_college_manifests/`. The generator reports 45 domain lanes, 20 shared platform lanes, proposed mapping counts, and task-mapping gaps. It does not commit generated files, start model training, or claim graduation. It rejects malformed source records or missing execution controls.

## Buddy scheduler integration

`buddy/learning/ai_college_course_router.py` exposes each canonical course shell as an authoring resource through the existing `study_resource_scheduler`. Use `resources_for_masterbot(name)` to retrieve a lane's course-authoring work or `plan_next_for_masterbot(name, capability_gaps)` to create a reviewable plan. The returned status is `queued_for_course_authoring`; it is not a completed lesson, study attempt, training run or mastery result. The adapter explicitly keeps model-weight training and paid compute authorization false.

Run its contract tests with:

```bash
python -m unittest tests.test_ai_college_course_router -v
```

## Graduation

Course generation is not graduation. `tools/validate_ai_college_graduation_evidence.py` checks a course manifest against `schemas/ai-college-graduation-evidence.schema.json`. It verifies the exact manifest SHA-256 and requires source-backed tasks, all four tier decisions, sandbox, unseen holdout and regression passes, a passing safety gate, qualified human approval, completed reverse-engineering/distillation/vibe-coding labs, a real authorized distillation run and checkpoint hash, and a capstone delegated to at least three other canonical divisions with integration evidence. The validator can return only `ELIGIBLE_FOR_FINAL_GRADUATION_REVIEW` or `BLOCKED`; it never awards graduation or authorizes training.

Run it with:

```bash
python tools/validate_ai_college_graduation_evidence.py --manifest path/to/course.json --evidence path/to/evidence.json
python -m unittest tests.test_ai_college_graduation_evidence -v
``` Graduation remains blocked until task mappings are reviewed, sandbox tests pass, unseen holdout and regression tests pass, required physical safety evidence is present, and human sign-off is recorded for mandatory human tasks. Master's-level capstones require real delegation to at least three other divisions and retained integration evidence.

## Training and IP controls

Reverse engineering is limited to owned or explicitly authorized targets. Third-party sources remain subject to item-level license, attribution, privacy and training-rights review. Distillation requires a separately authorized run ticket and verified teacher-output rights. Failure traces are eligible for preference training only after the repair is verified and privacy/training rights are approved.

SHA-256 digests provide integrity checks, not cryptographic signatures. No course manifest, catalog record or generated file starts training or certifies a model checkpoint.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/learning/ai_college_course_router.py](../buddy/learning/ai_college_course_router.py); focused test: [tests/test_ai_college_course_router.py](../tests/test_ai_college_course_router.py).
- Component: [buddy/learning/course_track_registry.py](../buddy/learning/course_track_registry.py); focused test: [tests/test_buddy_course_track_registry.py](../tests/test_buddy_course_track_registry.py).
- Component: [buddy/learning/course_track_registry.py](../buddy/learning/course_track_registry.py); focused test: [tests/test_course_track_registry.py](../tests/test_course_track_registry.py).
- Component: [tools/build_ai_college_task_routing.py](../tools/build_ai_college_task_routing.py); focused test: [tests/test_build_ai_college_task_routing.py](../tests/test_build_ai_college_task_routing.py).
