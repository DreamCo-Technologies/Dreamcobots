# DreamCo Buddy Bootcamp — Complete Implementation and Evidence Map

## Purpose

This document maps the proprietary education directive to the repository's canonical implementations, open integration pull requests, and evidence still required. It is an implementation record, not a claim that every requested subsystem is production-ready.

## Canonical architecture

The canonical training target catalog is `config/generated/canonical-120-division-catalog.json`. It defines 120 independent identities: 65 MasterBots and 55 distinct domain models. The approved crosswalk records 45 primary links, 10 collaborator links, and 20 shared-platform MasterBots, with zero unresolved mappings. The validation command in this change checks these invariants without rewriting or collapsing identities:

```bash
python3 scripts/validate_120_division_education_contract.py
```

The catalog's model status is authoritative. A model record with a planned weight path or target parameter count is not a trained checkpoint. The current canonical manifest labels planned models `SPECIFIED_NOT_TRAINED`; no trained-weight count is inferred from a file path.

## Original seven-college education system

The first-party blueprint is `config/dreamco-proprietary-education-curriculum.json`. It defines the seven requested colleges, all G0-G6 levels, competencies, college-specific subject modules, mastery requirements, and capstone direction.

The deterministic compiler in `scripts/build_dreamco_curriculum.py` expands that blueprint into 49 college/level course records and 147 lesson drafts. Every course includes objectives, prerequisites, lessons, worked examples, exercises, answer-key rubrics, independent test contracts, practical labs, assessment criteria, projects, remediation, final examination requirements, and completion-evidence fields.

Separate exports are available:

- `scripts/generate_original_lessons.py`
- `scripts/generate_original_labs.py`
- `scripts/generate_original_assessments.py`
- `scripts/generate_original_projects.py`

Validation:

```bash
python3 scripts/build_dreamco_curriculum.py
python3 scripts/validate_curriculum_completeness.py
python3 scripts/validate_original_content.py
python3 -m unittest tests.test_proprietary_bootcamp
```

The compiler does not run generated code, grant training permission, publish lessons, or award mastery. Content ownership remains a candidate status until contributor assignments and rights records are verified. The clean-room ownership implementation is coordinated with PR #19475 rather than duplicated here.
This branch also adds `scripts/source_rights_gate.py`, `scripts/cleanroom_blueprint_extractor.py`, `scripts/originality_similarity_checker.py`, `scripts/build_curriculum_ownership_manifest.py`, and `scripts/validate_training_corpus_rights.py`, plus `contracts/curriculum-ownership.schema.json`, `contracts/dataset-provenance.schema.json`, and the seven-family `config/dreamco-dataset-factory.json`. Ownership manifests remain candidate-only until independent contributor/owner review and signed provenance are verified. The clean-room ownership PR remains the integration authority for shared rights and distribution controls.

## Rights, training, and model distribution integration

These open PRs are distinct integration dependencies and must be reviewed at their exact head commits before merge:

| PR | Existing scope | Integration rule |
|---|---|---|
| #19473 | KMS-backed Buddy data sovereignty, consent, and Creator Studio controls | Reuse the existing identity, consent, and secret boundaries; do not introduce a second vault. |
| #19474 | Five-prerequisite training readiness gate | Every training worker must require authorized datasets, private holdouts, signed training tickets, compute authorization, and a verified worker. |
| #19475 | Clean-room curriculum rights, ownership workflow, and local model distribution contracts | Reuse its provenance, rights, ownership, distribution, and third-party notice contracts. |
| #19437 | Canonical 120-target full-weight training catalog and recipes | Keep the 65 + 55 target split and independent weights. |

This change adds `buddy/training/vision_training.py` as a worker adapter. It accepts the canonical readiness decision as an injected dependency and refuses to train unless all five prerequisite flags pass. It additionally checks that the requested device is explicitly present in the compute authorization. The adapter does not create a second authorization service.

No PR in this group should be considered merged or production-ready based on its title. Verify its current head SHA, CI checks, review state, and base SHA immediately before merge.

## Image and multimodal distillation

The existing `buddy/datasets/image_distillation.py` is the rights-aware image intake layer. It validates item-level rights, consent, privacy, safe decoding, metadata removal, hashes, duplicate candidates, and deterministic group splits. Its result is deliberately review-required, not automatically training-authorized.

This change adds:

- `buddy/training/vision_training.py`: full-parameter supervised image-classification training behind the five-prerequisite gate.
- `buddy/evaluation/vision_evaluator.py`: no-gradient private-holdout classification evaluation.
- `scripts/build_image_training_corpus.py`: signed dataset manifest and group-preserving split index validation.
- `scripts/evaluate_image_distillation.py`: checkpoint hash and real evaluation receipt verification.
- `contracts/image-training-dataset.schema.json`: dataset manifest contract.
- `docs/IMAGE_DISTILLATION.md`: lifecycle, boundaries, and limitations.

This is a supervised image-classification vertical slice. It is not yet a trained object detector, segmentation model, OCR model, video model, audio model, or general multimodal foundation model. No image training run or vision metric is claimed by this change.

## Documentation lifecycle and compute efficiency

The central repository contains a large Markdown corpus. The prior generated repository inventory already counted files and top-level areas, but did not classify every Markdown document by plan/test evidence. This change adds:

- `tools/build_documentation_catalog.py`
- `docs/documentation-status-register.json`
- `tests/test_documentation_catalog.py`

Every tracked Markdown file is classified as one of:

1. `plan_only` — a plan/roadmap/proposal/strategy/vision/concept document.
2. `needs_work` — an explicit incomplete-work marker is present.
3. `needs_testing` — implementation references exist but there is no matching test receipt.
4. `tested` — an explicit register entry binds the exact document SHA-256 to a 40-character test commit SHA, a successful check, a durable HTTPS run URL, and evidence references.
5. `catalogued` — indexed, but evidence is insufficient for another lifecycle state.

The catalog is intentionally conservative. A test file mentioned in prose does not prove the test passed. A document can only be marked tested by a matching evidence record. It does not move or delete files. This preserves historical paths and avoids expensive duplicate rebuilds.

The Command Center data generator now produces `documentation-catalog.json` and `bootcamp-readiness.json` into both canonical and website data directories. The new Docs and Bootcamp tabs display counts and percentages. Percentages distinguish structural coverage from rights approval, publication, trained weights, and production verification.

## Builder experience and hosted build workspace parity

Existing Buddy Vibe components include:

- `buddy_os/builders/vibe_engine.py`: deterministic local-first scaffolding for software, 3D prototypes, hardware invention plans, video games, and simulation-only robotics.
- `buddy_os/server/app.py`: local API, project ZIP export, and governed sandbox mission routes.
- `server/routes/vibe_studio_factory.py`: business/role-to-project compilation.
- `server/routes/github_branch_publisher.py`: review-branch publishing integration.
- `server/model-source-connection-policy.ts`: provider source catalog, setup paths, credential-reference checks, and live-probe truth contract.
- `client/src/pages/ConnectionsPage.tsx`: governed connection planning; raw credentials are not entered into this UI.

Important gap: the existing Vibe engine explicitly labels outputs `SCAFFOLDED_NOT_EXTERNALLY_VERIFIED` and does not execute generated project code. A complete hosted build workspace still requires an isolated build/test worker, live preview environment, authenticated project workspace, dependency/environment setup wizard, deployment adapters, build logs, rollback, persistent project state, and user-facing lifecycle controls. Those must be built on the existing Vibe engine and GitHub publisher, not by creating a competing builder.

Important secret UX gap: the current Connections page stores a vault/environment reference rather than accepting raw credentials. This is safer, but not yet a guided secret manager. The intended user flow is: choose provider/model → see exact permissions and cost → securely add or connect a secret through the existing vault/KMS → validate without revealing the secret → run an exact-model probe → save a versioned provider profile → select it per project. Secret values must never be stored in browser state, project files, Git, logs, or public Command Center data.

## Command Center evidence

Run:

```bash
python3 tools/generate_command_center_data.py
python3 tools/generate_command_center_data.py --check
python3 -m unittest tests.test_command_center_data tests.test_documentation_catalog tests.test_proprietary_bootcamp tests.test_vision_training
node --check website/command-center/app.js
```

The generated Bootcamp snapshot reads the canonical 120-target catalog and the seven-college blueprint. It reports the model-status distribution, structural course coverage, published course count, and vision worker presence. It deliberately reports zero trained weights and zero published courses unless the canonical evidence sources change.

The generated documentation catalog scans tracked Markdown files only. The repository-wide inventory still includes all tracked files and is generated by the existing canonical Command Center generator. Do not hardcode historical repository counts into the dashboard.

## Current lifecycle assessment

| Component | Current state in this change | What remains before production |
|---|---|---|
| Seven colleges and G0-G6 blueprint | Implemented | Owner approval, full lesson review, curriculum publication |
| 49 course / 147 lesson compiler | Implemented, deterministic | Sandbox execution, independent tests, reviewer approvals |
| 120-division validator | Implemented against canonical catalog | Merge and exact-head CI |
| Division learning maps | Suggested routes generated | Owner approval for each mapping |
| Mastery evaluator | Candidate-only; never awards mastery | Trusted signature verification, delayed retention, ledger integration |
| Markdown documentation catalog | Implemented | Run generator in CI and review generated distribution |
| Command Center Docs/Bootcamp views | Implemented in static UI | Publish generated JSON and verify live deployment |
| Image intake | Existing implementation | Dataset approval and signed provenance |
| Vision classification training adapter | Implemented, not run | Integrate actual canonical gate result, authorized worker, real dataset, holdout, evaluation |
| Full multimodal model family | Not implemented | Separate task-specific models, datasets, and evaluations |
| Model ownership and local distribution | Coordinated with PR #19475 | Merge/reconcile rights and distribution PR; actual artifacts and signatures |
| Five-prerequisite training gate | Coordinated with PR #19474 | Merge/reconcile gate and verify worker integration |
| Vibe builder | Existing scaffolding and ZIP export | Isolated execution, preview, deploy, rollback, persistent project workspace |
| Secret/model onboarding | Existing provider setup and reference-only connection flow | Guided vault/KMS UX and exact provider probes |
| Revenue and R&D agents | Separate PR #19476 | Exact-head CI, merge approval, live provider and market validation |

## Non-negotiable truth rules

- A curriculum blueprint is not a published course.
- A generated lesson is not a tested lesson.
- A completed lesson is not model training.
- A model configuration is not trained weights.
- An adapter is not an independently trained full model.
- A source URL or license label is not training permission.
- A generated project is not an executed or deployed application.
- A configured credential reference is not a verified provider connection.
- A proposed business opportunity is not revenue.
- A candidate hypothesis is not a medical cure or patentability opinion.
- No production-ready state is emitted without exact evidence for the relevant lifecycle stage.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/datasets/image_distillation.py](../buddy/datasets/image_distillation.py); focused test: [tests/test_buddy_image_distillation.py](../tests/test_buddy_image_distillation.py).
- Component: [buddy/training/vision_training.py](../buddy/training/vision_training.py); focused test: [tests/test_vision_training.py](../tests/test_vision_training.py).
- Component: [buddy_os/builders/vibe_engine.py](../buddy_os/builders/vibe_engine.py); focused test: [tests/test_vibe_engine.py](../tests/test_vibe_engine.py).
- Component: [tools/build_documentation_catalog.py](../tools/build_documentation_catalog.py); focused test: [tests/test_documentation_catalog.py](../tests/test_documentation_catalog.py).
