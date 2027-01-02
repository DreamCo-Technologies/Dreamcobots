# DREAMCO TECHNOLOGIES — BUDDY BOOTCAMP COMPLETE PROPRIETARY EDUCATION, AI DISTILLATION, MODEL OWNERSHIP & PRODUCTION READINESS DIRECTIVE

**Project owner:** DreamCo Technologies  
**Platform:** Buddy Bootcamp  
**Central repository:** `DreamCo-Technologies/Dreamcobots`  
**Mission:** Build a fully independent, commercially deployable AI and robotics education, training, assessment, and model-development institution owned and operated by DreamCo Technologies.

This document is the durable engineering directive. It governs implementation, acceptance criteria, evidence, and lifecycle reporting. It is not proof that a requirement is implemented.

## 1. DreamCo ownership objective

DreamCo must independently author and control its curriculum architecture, courses, original lessons, explanations, objectives, exercises, assignments, programming challenges, starter code, solutions, answer keys, assessments, examinations, practical labs, robotics simulations, AI exercises, training environments, evaluation benchmarks, learning progression, mastery systems, proprietary software, orchestration, Buddy datasets, independently developed model architectures, DreamCo-trained checkpoints and weights, model packaging, distribution, education products, and student/enterprise dashboards.

Every original asset must have authorship, version history, content hashes, contributor assignment evidence, and rights status. A generated lesson, adapter, or checkpoint is not automatically exclusively owned. Rights and provenance controls remain in internal engineering records; student-facing Bootcamp should foreground DreamCo's curriculum and identity.

## 2. G0-G6 original curriculum

The canonical progression is:

- **G0:** Orientation and foundational diagnostics.
- **G1:** Core knowledge and fundamental concepts.
- **G2:** Practical technical competence.
- **G3:** Advanced AI, software, and robotics.
- **G4:** Systems engineering and professional development.
- **G5:** Independent specialization and research.
- **G6:** Mastery demonstration and independent verification.

Every course must contain an original description, measurable objectives, prerequisites, original lessons and step-by-step explanations, exercises, coding challenges where applicable, original assessments, independent projects, automated grading, human review where appropriate, mastery requirements, remediation, a final practical examination, and completion evidence. No empty courses, generic placeholders, fabricated mastery, or unverified completion records.

## 3. Canonical 120-division training architecture

Preserve 120 independent first-class training targets:

- **65 independent MasterBot model records**, each with its own identity, curriculum, datasets, training runs, model artifacts, evaluations, and evidence ledger.
- **55 separate domain-model records**, each with its own specialization, learning objectives, training data, evaluation suite, and checkpoint lineage.

Preserve the approved crosswalk: 45 primary relationships, 10 collaborator relationships, 20 shared-platform MasterBots, and zero unresolved mappings. Do not merge the 55 domain models into the 65 MasterBots.

## 4. Seven original colleges

1. **AI and Machine Learning:** AI fundamentals, neural networks, transformers, LLM development, fine-tuning, distillation, evaluation, multimodal AI, agents, safety/security.
2. **Software and Computer Engineering:** Python, C, C++, Rust, Swift, JavaScript, TypeScript, APIs, backend/frontend, databases, distributed systems, operating systems, compilers, embedded systems, testing/debugging.
3. **Robotics and Autonomous Systems:** robotics, sensors, actuators, motion planning, computer vision, robot control, simulation, navigation, human-robot interaction, safety, hardware integration.
4. **Cybersecurity and Infrastructure:** network/application/cloud security, secure coding, identity, cryptography, threat modeling, incident response, infrastructure automation, privacy engineering.
5. **Business, Entrepreneurship and Commercial Operations:** business development, accounting, operations, marketing, sales, product management, BI, commercial strategy, contracting, project management, customer support.
6. **Science, Mathematics and Research:** mathematics, statistics, physics, chemistry, biology, scientific computing, research methods, data analysis, experimental design, applied engineering.
7. **Human Development, Professional and Applied Skills:** communication, writing, critical thinking, leadership, problem solving, education, workforce development, professional ethics, collaboration, practical workplace skills.

Every college requires DreamCo-authored materials and measurable outcomes.

## 5. Original educational content pipeline

Required generators and validators include:

- `scripts/build_dreamco_curriculum.py`
- `scripts/generate_original_lessons.py`
- `scripts/generate_original_labs.py`
- `scripts/generate_original_assessments.py`
- `scripts/generate_original_projects.py`
- `scripts/validate_curriculum_completeness.py`
- `scripts/validate_original_content.py`
- `scripts/build_curriculum_ownership_manifest.py`
- `scripts/build_bootcamp_learning_maps.py`
- `scripts/run_bootcamp_mastery_evaluations.py`

Generation must identify the skill, define objectives, author explanations/examples/exercises/solutions, create independent tests, execute tests in isolation, evaluate difficulty and coverage, screen for duplication, require human review, record authorship/version evidence, and publish only after approval. No copied textbook passages, third-party lesson prose, copyrighted transcripts, or unauthorized code may enter DreamCo training corpora.

## 6. Clean-room ownership and rights

The rights system must distinguish DreamCo-original work, public-domain facts, permissively licensed material, attribution-required material, unverified training permission, and prohibited material. It must record exact license and permission checks, source revisions, hashes, authorship, human review, and independently signed provenance. Exact-match, n-gram, near-duplicate, and semantic similarity are screening tools, not proof of legal clearance. Private signing keys stay outside GitHub.

Contracts include `contracts/curriculum-ownership.schema.json` and `contracts/dataset-provenance.schema.json`. Rights workflow and clean-room standards are coordinated with the dedicated ownership PR; no duplicate credential or rights authority may be created.

## 7. Dataset factory

The required pipeline is:

`DISCOVER → CLASSIFY → RIGHTS REVIEW → EXTRACT FACTS → CREATE ORIGINAL BLUEPRINT → AUTHOR ORIGINAL CONTENT → VALIDATE → TEST → REVIEW → SIGN → APPROVE → TRAIN`.

Maintain seven separate families: engineering/programming; AI/ML; robotics/autonomy; cybersecurity/infrastructure; business/commercial operations; science/mathematics; professional/applied skills.

Every record needs a unique ID, division, domain, learning objective, difficulty, original prompt and completion, verification test, source/rights references, authoring method, dataset version, content hash, approval status, privacy review, training and commercial permissions, reviewer identity, and timestamp. Raw sources, factual blueprints, and original authored content remain separate. Unreviewed source material is never approved training data.

## 8. Image and multimodal distillation

Image learning is a first-class Bootcamp capability: image understanding, object/scene recognition, visual reasoning, classification, segmentation, OCR, document understanding, VQA, diagram interpretation, spatial reasoning, image-to-text, text-to-image evaluation, image-grounded coding, video, audio, speech recognition/generation, multimodal interaction, and robotics perception.

Required interfaces include `buddy/datasets/image_distillation.py`, `buddy/training/vision_training.py`, `buddy/evaluation/vision_evaluator.py`, `scripts/build_image_training_corpus.py`, `scripts/evaluate_image_distillation.py`, and `docs/IMAGE_DISTILLATION.md`.

Each image record needs item-level permission, provenance, preprocessing history, hash, privacy review, and approved split. Train, validation, and private holdout are separate. Image generation is not image understanding or vision-model training.

## 9. DreamCo model weights

Preserve the 54M Edge, 350M Workstation, and 1B Sovereign tiers. Each model needs architecture, tokenizer, rights-cleared dataset manifest, training configuration, compute authorization, verified worker, checkpoint lineage, full-weight training, evaluation, model card, SHA-256 artifact verification, and release approval.

Distinguish original DreamCo architectures, third-party base dependencies, adapters, fine-tuned checkpoints, independently trained full weights, and quantized distributions. An adapter is not an independently owned full model. The canonical 54M parameter target and exact parameter-count checks remain mandatory.

## 10. Local model distribution

Required modules include buddy/models/model_registry.py (planned — not in the repository yet), `model_downloader.py`, `model_installer.py`, `hardware_detector.py`, `model_integrity.py`, scripts/build_model_distribution_manifest.py (planned — not in the repository yet), and scripts/benchmark_model_hardware.py (planned — not in the repository yet).

Support Apple Silicon/macOS, Windows, Linux, CPU, NVIDIA, AMD, MLX, llama.cpp, and Ollama only where actually supported. Inspect CPU, RAM, VRAM, disk, OS, accelerator, runtime, and quantization compatibility. Show measured speed and actual artifact size only when evidence exists. Support resumable downloads, signed manifests, SHA-256 checks, atomic install, rollback, and offline packages. Never publish private weights or signing credentials in Git.

## 11. Buddy as Bootcamp student and builder

Buddy's measurable learning loop is:

`COLLECT → STUDY → PRACTICE → BUILD → TEST → EVALUATE → CORRECT → RETEST → TEACH BACK → VERIFY → RETAIN`.

Track reading, sandbox exercises, functioning software, actual model training, trained-weight evaluation, and image/multimodal training as separate activities. Reading is not mastery; passing code tests alone is not mastery; mastery requires unseen transfer, delayed retention, teach-back, and signed evidence.

## 12. Four operating modes

One shared Buddy identity, memory, permission system, and capability registry must support:

- **AI-FIRST:** research, planning, coding, analysis, automation, digital execution.
- **ROBOT:** physical tasks, sensors, actuators, hardware control, safety interlocks, emergency stop.
- **HUMAN + AI + ROBOT SWARM:** shared tasks, delegation, coordination, role assignment, supervision, escalation.
- **HUMAN-MANDATORY:** qualified judgment, regulated approvals, high-stakes decisions, legal accountability, medical and safety decisions.

These are selectable operating modes, not four disconnected products.

## 13. Command Center

Use real database-backed records to show the 120-division fleet, 65 MasterBots, 55 domain models, seven colleges, G0-G6 progress, curriculum, rights, training readiness/jobs, compute, checkpoints, image distillation, evaluations, model performance, hardware compatibility, local releases, security/privacy, CI failures, PR state, and production readiness.

Show percentage rates, but always label the denominator and evidence state. Never invent metrics, training runs, mastery, test results, or production status.

## 14. Automated quality and production gates

CI must check curriculum completeness, 120-division consistency, original content, rights/licenses, provenance, privacy/PII, training readiness, private holdouts, signed tickets, compute authorization, verified workers, model architecture/parameter count, checkpoint integrity, image training, model evaluation, local distribution, dependency/supply-chain security, documentation, integration tests, and exact commit SHA.

The five training prerequisites are non-negotiable: authorized datasets, private holdouts, signed training tickets, compute authorization, and a verified worker. Do not weaken gates to obtain a green build.

## 15. Repository and PR requirements

Use `DreamCo-Technologies/Dreamcobots` as central source of truth. Discover the current organization inventory each run; include specialist and language/platform repositories when accessible. Reconcile existing work instead of creating duplicate systems. Review PRs #19473, #19474, #19475, #19437, #19243, #19100, #19005, and #18887 by exact head/base SHA, current CI, and review state. Reuse existing PRs where practical. Do not merge or deploy without required approval.

## 16. Required deliverables

Deliver the seven-college curriculum, G0-G6 structure, 120-division catalog, lesson/lab/assessment/project generation, dataset factory, rights/ownership verification, image/multimodal distillation, full-weight training, model registry and local distribution, Buddy mastery/evidence, four-mode architecture, Command Center, automated CI/security gates, technical docs, tests/reports, merge-ready PRs, and production-readiness evidence matrix.

## 17. Non-negotiable completion rules

No placeholders, fake datasets, fabricated weights or metrics, false mastery, unverified ownership, unapproved training data, missing dependencies, bypassed security, private customer data in shared training, or unauthorized model publication.

Every component follows:

`CATALOGUED → DESIGNED → IMPLEMENTED → REPOSITORY-TESTED → SANDBOX-TESTED → INTEGRATION-TESTED → LIVE-VERIFIED → PRODUCTION-READY`.

For each approved feature, finish implementation, tests, documentation, evidence, and PR work before moving to unrelated ideas.

**Final objective:** DreamCo controls its original curriculum, educational software, assessments, training pipeline, independently developed models, and authorized commercial model distribution. Buddy learns, builds, tests, evaluates, teaches, and improves through measurable internal infrastructure. A status label is never a substitute for evidence.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_image_distillation.py](tests/test_buddy_image_distillation.py)
- [tests/test_build_division_training_matrix.py](tests/test_build_division_training_matrix.py)
- [tests/test_vision_training.py](tests/test_vision_training.py)
