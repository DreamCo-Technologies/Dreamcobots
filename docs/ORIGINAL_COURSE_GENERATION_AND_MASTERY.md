# DreamCo original course generation and Buddy mastery

## What the generator produces

Run from the repository root:

```bash
python scripts/generate_original_courses.py \
  --taxonomy data/sources/category_taxonomy.json \
  --out bootcamp_courses
```

The generator validates the canonical three-pillar taxonomy and emits 34 structured course drafts:
- 14 software engineering categories
- 12 occupational-domain categories
- 8 AI-modality categories

Each draft includes four lesson structures, learning outcomes, a Human/AI/Robotics responsibility matrix, two applied labs, a grading rubric, and a SHA-256 content hash. The output also contains `master_course_catalog.json` and `provenance_manifest.json`.

**Important:** these outputs are course scaffolds, not complete faculty-authored courses. The generator does not create domain-specific lecture text, prove originality, certify commercial rights, award credits, or demonstrate learner mastery. Faculty must author and review the substantive instructional material, examples, assessments, and lab solutions.

## Integrity and non-destructive generation

- Hashes are computed over canonical UTF-8 JSON. They detect content changes; they do not prove authorship or legal ownership.
- The generator is deterministic. Running it again against an unchanged taxonomy and unchanged output returns the same content.
- Existing files are never overwritten. If an output path already contains different content—including a manually reviewed or edited course—the generator stops and preserves that file. Generate a new version in a new output directory for a new taxonomy revision.
- The daily workflow starts from a clean checkout, generates the 34 drafts, and archives them with the daily report as a 14-day workflow artifact.

## Daily automation and training boundary

The scheduled Daily repo cycle regenerates and verifies the course bundle, then records catalog and manifest hashes in its daily report. It does **not** train Buddy's neural weights. Training remains blocked until a separate explicit zero-cost authorization, rights checks, holdout separation, and the model-training gates pass. Course generation is not training evidence.

## Buddy study and teach-back runner

List course readiness:

```bash
python scripts/buddy_study_runner.py \
  --root . \
  --catalog-dir bootcamp_courses
```

The runner verifies the catalog, manifest, all 34 course hashes, and the course-to-manifest mapping. Newly generated drafts appear as `awaiting_faculty_review`; they cannot earn course mastery.

### Approval prerequisites

A course can enter the study flow only after its actual instructional content has been authored and reviewed. The course JSON must carry all of these values:

- `course_status: FACULTY_REVIEWED_APPROVED_FOR_STUDY`
- `content_authorship_status: FACULTY_REVIEWED_ORIGINAL_CONTENT`
- `rights_status: APPROVED_FOR_INTERNAL_STUDY`
- `human_review_required: false`

The separate `course_approvals.json` ledger, stored beside the master catalog, must use schema `DREAMCO-COURSE-APPROVALS-v1`. Its `approvals` object is keyed by course ID. Each record must include:
- `status: approved`
- `approved_for_study: true`
- `approved_course_sha256` matching the exact reviewed course file
- `reviewer_id`, `approval_ref`, and `reviewed_at`
- `authorized_reviewers`, listing permitted teach-back reviewers

The approval ledger is not generated automatically. It must be reviewed and committed through the repository's authorized human-review process. The local runner checks its structure, reviewer allowlist, and hash binding; it does not independently authenticate a GitHub identity or verify a digital signature. Repository review controls remain necessary.

### Recording a learner attempt

Supply an evidence JSON with schema `DREAMCO-BUDDY-COURSE-EVIDENCE-v1`, a learner ID, course ID, exact course hash, and both lab and teach-back records. Each record references an evidence JSON file inside the repository root and its SHA-256 hash.

The lab artifact must use schema `DREAMCO-SANDBOX-LAB-EVIDENCE-v1`, status `LAB_PASSED`, and match the course hash and sandbox run ID.

The teach-back submission artifact must use schema `DREAMCO-TEACH-BACK-SUBMISSION-v1`, status `SUBMITTED`, and match the course hash, designated reviewer ID, and unseen question ID.

Then run:

```bash
python scripts/buddy_study_runner.py \
  --root . \
  --catalog-dir bootcamp_courses \
  --evidence path/to/learner-attempt.json
```

The runner writes progress through the existing `stages/03_learning_engine/learning_engine.py` SQLite engine. The default local database is `~/.dreamco/private/learner-progress.sqlite3`; its parent directory is restricted to the current user and the database file is set to owner-only permissions on POSIX systems.

A passed lab is required before teach-back can be recorded. The runner stores the teach-back submission as `PENDING_AUTHENTICATED_REVIEW`; it does not call the LearningEngine's mastery-awarding teach-back method. An authenticated reviewer must independently evaluate the submission before a trusted application can call `LearningEngine.record_teach_back` and set `TEACH_BACK_VERIFIED`. The local runner does not authenticate reviewer identity or verify signatures. A pending score is not mastery evidence, does not authorize model-weight training, does not certify an entire division, and does not grant a commercial credential.

## Workflow artifacts

The PR workflow runs taxonomy and generator tests, generates all 34 scaffolds, and uploads the catalog and manifest. The scheduled daily workflow archives its generated bundle and daily evidence. CI must pass on the exact PR head before merge.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_buddy_pages_mastery_evidence.py](tools/build_buddy_pages_mastery_evidence.py)
- [tools/validate_buddy_library_mastery_work_queue.py](tools/validate_buddy_library_mastery_work_queue.py)
- [tools/dreamco_division_mastery_orchestrator.py](tools/dreamco_division_mastery_orchestrator.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_dreamco_division_mastery_orchestrator.py](tests/test_dreamco_division_mastery_orchestrator.py)
