# Google and freeCodeCamp Bootcamp Integration

## Purpose

This change connects two separate learning tracks through one offline readiness preflight. It reuses the canonical registries, source policy and freeCodeCamp study-guide queue already in Dreamcobots. It does not create a competing curriculum engine or provenance database.

## Google track

The current Google track is the DreamCo-authored **Google Systems Engineering Track** in `registry/google_bootcamp_track.json`, with 15 additive GCAP modules and the detailed plan in `study_plans/GOOGLE_BOOTCAMP_GCAP.md`.

The track currently includes original DreamCo module plans for tool routing, long-context caching, grounded search, multimodal ingestion, Gemma adaptation/export, Vertex AI, BigQuery ML, Google Workspace automation, cloud security, and related systems engineering. These are DreamCo lesson plans, not Google Career Certificates, official Google course content, Google certification preparation guarantees, or Google-endorsed material.

The 15 modules are also registered in `config/buddy-course-track-registry.json` and parsed by Buddy's existing `buddy/learning/course_track_registry.py` adapter. They enter the internal course inventory as owner-review backlog records, not learner-visible approved lessons. No requested division key is guessed into the canonical crosswalk.

The track's existing blockers remain visible:
- The expected CAP-001 through CAP-300 base capability source is absent/unverified.
- The canonical division crosswalk is still pending owner review; GCAP module keys must not be guessed into current divisions.
- Module plans are drafts, not completed labs, independently passed assessments, or mastery evidence.

Google search discovery is treated as discovery only. The existing source registry classifies Google results as `DISCOVERY_ONLY`; every original source must be separately reviewed before study, derivative use, evaluation, redistribution or model training. Official product documentation may inform original DreamCo teaching, but Google course text, assessment structure, branding and certification claims are not copied or implied.

## freeCodeCamp track

The freeCodeCamp track is already registered in Buddy's course-track registry and reuses:
- `tools/sync_freecodecamp_catalog.py` for public metadata inventory;
- `tools/build_freecodecamp_division_queues.py` and the existing routing/crosswalk assets;
- `tools/build_freecodecamp_study_guides.py` for per-video work queues and detailed guide validation;
- `config/authorized-transcripts/manifest.json` for item-level video-transcript permission records;
- `tools/ingest_freecodecamp_github_curriculum.py` for pinned-commit, local-Git-checkout curriculum candidate export with a separate human approval receipt for any training use;
- `config/freecodecamp-detailed-video-study-guide.schema.json` and the existing authoring prompt.

The live website is not crawled by this integration. The GitHub curriculum exporter reads only a local, clean, pinned Git checkout; it verifies the root BSD-3-Clause marker, records per-file hashes and defaults all exported records to training-ineligible. An exact commit/scope/license-bound human approval receipt is required before the exporter can mark any record training-eligible. This receipt is an internal gate, not a legal opinion. Public video metadata is not a transcript or a grant of rights. A guide may be authored only when study, derivative-summary and evaluation permissions are separately evidenced and the authorized transcript's path and SHA-256 validate. Model-weight training is a separate permission and is not started by this workflow.

The checked-in catalog is currently a **partial 1,740-row metadata snapshot**. The expected upstream playlist count has not been proven against every unique video ID. The transcript manifest currently has zero authorized transcripts. These remain blockers; neither metadata count nor a generated queue is described as completed study.

## Shared readiness preflight

Run locally:

```bash
python tools/audit_bootcamp_track_readiness.py
make test-bootcamp-tracks
```

The preflight:
1. Validates the Google track schema, all 15 GCAP IDs, original-authorship markers, study plan, base capability and division-mapping evidence.
2. Validates the freeCodeCamp catalog schema, official channel identity, unique video IDs, category references, inventory evidence and disabled automatic media/transcript ingestion.
3. Delegates transcript rights, source match, path containment, SHA-256 and guide review checks to the existing freeCodeCamp queue builder.
4. Emits separate `validation_status` and `release_readiness` fields. Structurally valid data can still be release-blocked by missing upstream evidence.
5. Runs offline only. It does not download sources, create transcripts, run model training, provision cloud compute, certify skills or sign a release.

## Release gates

A future full-source release requires the CAP-001–CAP-300 source and an approved canonical crosswalk for Google; verified complete upstream video inventory and per-item permissions/approved guides for the selected freeCodeCamp scope; current attribution/notices; independent assessment and holdout evidence; and a separately authorized model-training run if model weights are part of the release.

A preflight pass is not legal clearance, certification, mastery, model training or production readiness.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/learning/course_track_registry.py](../buddy/learning/course_track_registry.py); focused test: [tests/test_buddy_course_track_registry.py](../tests/test_buddy_course_track_registry.py).
- Component: [buddy/learning/course_track_registry.py](../buddy/learning/course_track_registry.py); focused test: [tests/test_course_track_registry.py](../tests/test_course_track_registry.py).
- Component: [tools/build_freecodecamp_division_queues.py](../tools/build_freecodecamp_division_queues.py); focused test: [tests/test_freecodecamp_division_queues.py](../tests/test_freecodecamp_division_queues.py).
- Component: [tools/build_freecodecamp_study_guides.py](../tools/build_freecodecamp_study_guides.py); focused test: [tests/test_freecodecamp_study_guides.py](../tests/test_freecodecamp_study_guides.py).
