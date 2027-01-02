# DreamCo Bootcamp: Global Knowledge Study Architecture

## Purpose

Bootcamp is the shared study zone for DreamCo's specialist models and human learners. It should transform authorized books, encyclopedias, open courses, official documentation, software registries, and discoverable repositories into original, source-grounded learning materials and measurable practice.

This document defines the intended workflow. It does not claim that ingestion, model training, or universal catalog coverage is already implemented.

## Study pipeline

1. **Discover** sources from approved catalogs and registries. Capture canonical identifiers, versions, revisions, language, region, and retrieval time.
2. **Review rights before content retrieval.** Publicly reachable does not mean reusable. Record the license or permission, attribution and share-alike obligations, allowed excerpting, redistribution, and model-training permissions separately.
3. **Capture provenance.** Pin the exact edition, revision, package version, repository commit, source URL, and content hash.
4. **Process complete source units.** Track book chapters, page ranges, encyclopedia entries, documentation sections, and repository manifests. Report missing, unreadable, restricted, and skipped units instead of silently treating them as complete.
5. **Create original DreamCo teaching assets.** Produce human-friendly summaries, structured concepts, definitions, examples, glossaries, exercises, AI/robot use cases, and human-AI collaboration activities. Preserve citations to source units.
6. **Route to specialist lanes.** Use the canonical 65 MasterBot registry and reviewed 55-domain crosswalk. Do not guess ownership when mappings are ambiguous. Shared foundations can be assigned to multiple lanes explicitly.
7. **Practice safely.** Use isolated sandboxes, bounded permissions, pinned dependencies, and no automatic execution of untrusted repositories.
8. **Assess and benchmark.** Measure recall, reasoning, practical task performance, citation accuracy, transfer, and regression against held-out material.
9. **Publish approved knowledge.** Version the lesson, source manifest, rights record, lane mapping, coverage report, assessment, and review decision.

## Required distinction: reading, learning, and training

- **Ingested:** authorized source material was retrieved and its provenance recorded.
- **Studied:** the model completed the assigned learning tasks and source-grounded assessments.
- **Practiced:** the model completed bounded exercises in a sandbox.
- **Mastered:** repeated assessments and independent benchmarks meet the lane's defined threshold without critical regression.
- **Weight-trained:** an explicitly authorized training run changed model weights or adapters, produced a verifiable checkpoint, and passed independent holdout evaluation.

These states must never be conflated. A summary, index, retrieval result, or completed workflow is not proof of model-weight training.

## Mandatory professional engineering curriculum

CI/CD, platform engineering, reliability engineering, data engineering, and MLOps are mandatory college subjects for every relevant learning lane, not optional add-ons. Their canonical competency, lab, assessment, and cross-domain adoption requirements are defined in `docs/bootcamp/CI_CD_AND_MLOPS_COLLEGE_STANDARD.md`. Reuse the existing CI/CD handbook, learning-quality standard, engineering roadmap, universal model-quality curriculum, and college registries; do not create parallel curriculum engines or evidence stores. Coverage must be mapped to the existing G0–G6 progression and verified with practical work and unseen assessments.

## Global code and capability intelligence

The software catalog should cover languages, runtimes, compilers, package managers, libraries, frameworks, SDKs, APIs, protocols, services, databases, developer tools, and source repositories. Each record should describe:

- Capabilities and tasks enabled.
- Human professional use cases and AI-agent use cases.
- Project-fit signals, tradeoffs, limitations, and alternatives.
- Runtime/platform compatibility and dependency requirements.
- Maintenance, release freshness, security advisories, and known risks.
- License, attribution, source provenance, and permitted use.
- Region and language availability where known.
- Specialist lane ownership and evidence-backed recommendation results.

Recommendations should rank fit, compatibility, security, license, maintenance, cost, latency, and deployment constraints—not popularity alone. Coverage dashboards must expose unknown, stale, unsupported, and unreviewed areas. No finite catalog should claim to contain every piece of code in the world.

## Copyright, privacy, and safety gates

- Prefer public-domain, openly licensed, and explicitly authorized educational resources.
- Record source-specific license obligations, including Wikimedia attribution and share-alike requirements where applicable.
- Do not copy or redistribute restricted textbooks or repositories without permission.
- Do not train on content unless the intended training use is authorized.
- Do not ingest secrets, private user code, or customer data without explicit permission and privacy controls.
- Treat external repository code as untrusted data; catalog metadata first and execute only in a hardened sandbox after review.

## Completion evidence

A lane is complete only when its required sources and units are accounted for, rights are reviewed, study coverage is measured, assessments are passed, and benchmark evidence is recorded. Model-weight learning additionally requires an authorized run ticket, training manifest, checkpoint hash, and independent holdout report.

## Existing foundations to reuse

- `config/vibe-coding/capability-taxonomy.json`
- `buddy/learning/course_track_registry.py`
- `buddy/learning/study_resource_scheduler.py`
- `config/library_ecosystems.json`
- `config/buddy-course-track-registry.json`
- `config/masterbot-65-registry.json`
- PR #18917: global programming-language and execution-intelligence Bootcamp track

The next implementation slices should add tested source adapters, a canonical catalog API, complete-unit processors, rights-aware lesson generation, 65-lane coverage reporting, and the assessment/benchmark bridge. Each slice must include dependency manifests, tests, provenance, and failure reporting.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/learning/course_track_registry.py](../buddy/learning/course_track_registry.py); focused test: [tests/test_buddy_course_track_registry.py](../tests/test_buddy_course_track_registry.py).
- Component: [buddy/learning/course_track_registry.py](../buddy/learning/course_track_registry.py); focused test: [tests/test_course_track_registry.py](../tests/test_course_track_registry.py).
- Component: [buddy/learning/study_resource_scheduler.py](../buddy/learning/study_resource_scheduler.py); focused test: [tests/test_study_resource_scheduler.py](../tests/test_study_resource_scheduler.py).
