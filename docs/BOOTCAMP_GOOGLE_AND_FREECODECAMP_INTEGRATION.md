# DreamCo Google Systems Engineering Track and Optional External Reference Policy

## Canonical ownership

DreamCo owns the Bootcamp taxonomy, lesson structure, assessments, study plans, and learning infrastructure. External provider taxonomies and course structures are not canonical DreamCo categories, course tracks, learner queues, or required dependencies.

The canonical course registry contains DreamCo-governed tracks only. External source metadata is isolated under `optional_reference_sources` in `config/buddy-course-track-registry.json`; it is not loaded by the course scheduler and is not learner-visible.

## Google Systems Engineering track

The Google Systems Engineering Track is DreamCo-authored in `registry/google_bootcamp_track.json`, with its 15 GCAP modules documented in `study_plans/GOOGLE_BOOTCAMP_GCAP.md`.

The modules cover original DreamCo plans for tool routing, long-context caching, grounded search, multimodal ingestion, Gemma adaptation/export, Vertex AI, BigQuery ML, Google Workspace automation, cloud security, and related systems engineering. They are not Google-authored course content, official Google certifications, Google-endorsed material, or a guarantee of certification.

All 15 modules remain owner-review backlog records, not approved learner lessons, completed labs, independently passed assessments, or mastery evidence. The expected CAP-001 through CAP-300 base capability source remains absent or unverified, and division mappings must not be guessed.

## Optional external source metadata

Hugging Face and freeCodeCamp catalogs are retained only as optional, separately rights-reviewed reference metadata. They do not define DreamCo categories or lesson structure, and they are not required for the canonical Bootcamp to build or operate.

- Metadata discovery is not a grant of study, derivative, evaluation, redistribution, or model-training rights.
- No automatic caption scraping, media download, transcript ingestion, or model training is enabled.
- Item-level rights and provenance must be recorded before any derivative guide is authored.
- Unknown or incomplete rights remain blocked.
- The checked-in video catalog is a partial metadata snapshot, not a complete course inventory or a completed study program.

## Offline readiness preflight

Run locally:

```bash
python tools/audit_bootcamp_track_readiness.py
make test-bootcamp-tracks
```

The preflight validates the DreamCo-authored Google module structure and audits optional external source metadata separately. It does not add external provider parsers to the canonical course registry, download sources, create transcripts, run model training, provision cloud compute, certify skills, or sign a release.

## Release gates

A full Bootcamp release still requires the CAP-001–CAP-300 source, owner-reviewed division crosswalk, original authored lessons, complete assessments, private holdouts, independent evaluation, and evidence-backed mastery. Optional reference metadata cannot satisfy any of these gates.

**Truth boundary:** structurally valid registry records are not completed lessons, source-rights approval, training permission, trained weights, passed mastery, or production readiness.
