# DreamCo Dual Teacher Studio and Learning Standard

## Mission

Buddy teaches two audiences through separate but coordinated tracks:

1. **Human learners:** Socratic instruction, accessible explanations, progressive hints, interactive exercises, real-world task context, and feedback.
2. **AI model learners:** versioned instruction/response examples, explicit provenance, train/validation/holdout separation, executable evaluation, and regression evidence.

The tracks may share approved subject knowledge, but human-facing conversational material is not automatically model-training data. Personal learner data is private by default and is not shared into platform training.

## Learning loop

Define goals and prerequisites → baseline assessment → teach → practice in an isolated sandbox → evaluate → diagnose gaps → adapt the next lesson → reassess → retain versioned evidence.

Every capability records its target, assessment version, dataset/split, attempt, score, rubric, evaluator version, test results, timestamp, and exact model/checkpoint identity. Training steps and loss reduction are not mastery. Mastery requires independent holdout evidence and a declared threshold.

## Human pedagogy

- Use Socratic prompts and accessible explanations.
- Provide exactly three escalating hints: conceptual nudge, edge-case warning, and structural skeleton.
- Support diagrams, captions, keyboard navigation, screen-reader semantics, and adjustable reading level.
- Run submitted code only in a bounded sandbox with CPU, memory, wall-clock, filesystem, and network limits.
- Record learner progress only with appropriate privacy controls and retention policy.
- Adapt pace and difficulty from demonstrated performance, not demographic assumptions.

## Model pedagogy

- Store clean, licensed, provenance-backed examples in JSONL.
- Keep train, validation, and private holdout sets separate.
- Never export private learner data or consent-restricted media into training.
- Evaluate tool use, coding, instruction following, factuality, safety, retention, and regressions.
- Compare the same versioned benchmark across model/checkpoint versions.
- Report per-target results for 65 MasterBot and 55 domain-model identities; do not collapse the 120 records.

## Identity, voice, and avatar governance

- Default consent is PENDING; no self-grant or implied consent.
- Require authenticated owner approval, scope-specific asset hashes, purpose, grantee, expiry/review policy, and revocation.
- Consent signatures must be verified before every synthesis operation.
- Record consent ID, source asset digest, model/backend/version, output digest, and generation event.
- Revocation blocks future synthesis and export. Define takedown handling for already-generated media.
- Clearly label synthetic media and preserve provenance metadata/watermark where technically supported.
- Never clone a third party without documented authorization.
- HMAC in the current offline engine is tamper-evident shared-secret authentication, not a public-key signature or legal proof of identity. Production API approval must authenticate the asset owner independently. Prefer a managed identity provider and asymmetric signatures for portable verification.

## Media backend policy

The consent/governance layer does not itself synthesize media. It accepts real, configured voice/avatar adapters and verifies non-empty outputs and hashes. It must never manufacture placeholder WAV/MP4 files or claim that a backend ran when it did not.

Candidate projects and licenses must be checked against the exact pinned version, model weights, dependencies, and commercial terms before use. MIT/Apache-2.0 source code does not automatically make every checkpoint, dataset, portrait, voice sample, or generated asset commercially unrestricted. Keep a per-artifact rights manifest. No budget is assumed: CPU/local paths are preferred; optional GPU rendering is queued and explicitly enabled.

## Run All integration

The repository-wide Run All should:
- inventory all teaching modules, routes, UI surfaces, lesson schemas, model datasets, adapters, and tests;
- run offline consent and receipt tests on ordinary CI runners;
- verify that no media stubs are represented as real outputs;
- validate train/validation/holdout separation and provenance manifests;
- run curriculum and model-fleet structural audits;
- run real inference only when an explicitly configured local/remote backend is available;
- report backend-not-configured as NOT_RUN/BLOCKED, never PASS;
- publish JSON and Markdown evidence tied to the exact commit SHA.

## Educational product quality

Measure learning gains with pre/post assessments, delayed retention checks, task transfer, completion, hint dependence, accessibility, and learner feedback. Evaluate instructors on explanation accuracy, clarity, adaptation, safety, and outcomes. Do not optimize only for engagement or completion.

## Production gate

Production readiness requires authenticated consent, revocation tests, real media backend verification, sandbox isolation, data privacy controls, accessibility checks, independent learning evaluation, security review, operational monitoring, backup/restore, and a documented incident/takedown process. A passing unit test or workflow badge alone is insufficient.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/teaching/dual_teacher_studio.py](buddy/teaching/dual_teacher_studio.py)
- [buddy/teaching/dual_teacher_api.py](buddy/teaching/dual_teacher_api.py)
- [buddy/teaching/dual_teacher_runtime.py](buddy/teaching/dual_teacher_runtime.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_dual_teacher_api.py](tests/test_dual_teacher_api.py)
- [tests/test_dual_teacher_studio.py](tests/test_dual_teacher_studio.py)
