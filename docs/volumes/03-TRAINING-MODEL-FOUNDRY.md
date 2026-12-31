# Volume 03 — Training, Bootcamp, and Model Foundry

## Purpose

This volume consolidates the 120-target training contract, Bootcamp curricula, data/rights prerequisites, model architecture, training execution, independent evaluation, checkpoint evidence, and mastery semantics.

## Non-negotiable fleet identity

- Exactly 120 independent targets: 65 MasterBots plus 55 separate Domain Models.
- Do not collapse the two populations or count aliases as separate models.
- Each target has its own identity, curriculum, dataset lineage, checkpoint/artifacts, training receipts, evaluation receipts, private holdout, and mastery state.
- Registered full-weight parameter target remains 54,342,144, but the user-specified canonical MasterBot topology evaluates to 54,342,144 under the same formula. The 9,303,936 mismatch is unresolved; optimizer execution remains blocked. APR-020's 32000/512/12/1376/512 shape is a legacy noncanonical test fixture only.
- Four independent measurement streams: study/learning, coding exercise, actual full-weight update, and image distillation.
- Mastery levels G0–G6; no mastery from generated plans, profiles, or package existence.

## Canonical source map

| Concern | Canonical source |
|---|---|
| Legacy 54M proposal and canonical topology conflict | [Architecture conflict record](../architecture/CANONICAL_120_MODEL_FLEET_54342144.md), `config/model-architecture-decision.json`, `tests/test_masterbot_architecture_contract.py` |
| MasterBot registry | `config/model-fleet-120-registry.json` |
| Domain model registry | `config/domain-55-training-registry.json` |
| Mission contracts | `config/masterbot-65-mission-contracts.json` |
| Domain crosswalk | `config/buddy-division-masterbot-learning-paths.json`, `config/generated/masterbot-55-domain-crosswalk.json` |
| Curriculum schema | `config/buddy-bootcamp-curriculum-v1.json` |
| Daily package builder | `buddy/bootcamp/daily_package_builder.py` |
| Daily learning queue | `buddy/bootcamp/daily_learning_cycle.py` |
| Task router and execution bridge | `buddy/bootcamp/task_learning_router.py`, `buddy/bootcamp/live_learning_bridge.py` |
| Mastery orchestration | `tools/dreamco_division_mastery_orchestrator.py`, `tools/render_buddy_training_readiness.py` |
| Mastery state | `buddy/bootcamp/mastery_progress.json` |
| Measurement contract | `config/buddy-daily-distillation-measurement-contract.json` |
| Measurement verifier | `buddy/learning/daily_distillation_measurements.py` |
| Training policy | `buddy/learning/continuous_learning_policy.md` |
| Rights and dataset governance | REPO-07 data governance, dataset manifests, rights/consent records |
| Independent evaluation | REPO-09 division-evaluator and private holdout custody |
| Isolated execution | REPO-14 sandbox-executor / authorized FleetExecutor |

## Training lifecycle

`source discovery → rights/privacy review → dataset curation → deduplication and quality checks → tokenization → train/validation/holdout assignment → signed run authorization → isolated training → optimizer/weight-delta evidence → checkpoint save → checkpoint reload → independent holdout evaluation → regression/safety/transfer checks → signed receipt → mastery update`

Training claims must prove:
- authorized source and dataset hashes;
- license/consent/privacy approval;
- no holdout leakage;
- exact base model and architecture;
- actual optimizer steps and nonzero measured weight-tensor delta for full-weight training;
- checkpoint artifact hash and successful reload;
- independent evaluation on protected holdout;
- reproducible run metadata, compute identity and signed receipt.

DoRA/AFT or any adapter workflow must demonstrate the actual authorized base/checkpoint, correct tokenization and target masks (including `-100` where required), loss computation, update, restore, and evaluation. A toy model, random adapter, catalog record, queued job, or synthetic receipt must never be represented as a trained production model.

## Bootcamp and mastery

The daily package builder targets 120 learning packages and 1,200 exercises. These are generated curriculum artifacts, not evidence that exercises ran. The daily learning-cycle queue currently defines six distinct work items per target: study/teach-back, coding, full-weight training request, image exercise, benchmark/transfer, and independent grade/remediation. The queue is not an execution engine. Until trusted FleetExecutor/training receipts arrive, attempts, grades, model updates and mastery awards remain zero.

Use a minimum assessment rubric only as the rubric specifies; preserve critical-failure stops, repeated independent passes, unseen transfer, regression, safety, and fresh-evidence requirements. A target marked `SPECIFIED_NOT_TRAINED` or `PLANNED_PATHS_NOT_CREATED` remains so until qualifying evidence exists.

## Source and licensing policy

Classify external resources by rights state (e.g., public domain, permissive commercial, fact extraction only, blocked). Explicitly exclude private prompts, customer/tenant data, secrets, protected holdouts, and unlicensed content from shared model training unless a valid, scoped authorization and rights policy explicitly permits the exact use. Keep source attribution and license terms attached to dataset manifests.

## Funding and advisory learning-candidate supplement

The funding/advisory exporter produces candidate Q&A only. Every row remains PENDING_HUMAN_REVIEW, privacy NOT_REVIEWED, rights NOT_VERIFIED, training permission false, training eligible false, and SPECIFIED_NOT_TRAINED. No row is added to the approved manifest; no checkpoint or mastery record is updated. See [candidate dataset contract](../training/FUNDING_ADVISORY_CANDIDATE_DATASET.md).

## Duplicate/conflict register

| Cluster | Conflicting or overlapping concepts | Resolution |
|---|---|---|
| 65 MasterBots vs 55 Domain Models | Older bot catalogs and division lists may be mistaken for training population | Exactly 120 distinct training identities; validate both registries and crosswalk. |
| Model profiles vs trained weights | Registry rows, HF catalogs, architecture specs, generated packages | None prove a weight update; require measured delta, checkpoint reload and independent evaluation. |
| Daily package generation vs daily training | 120 packages / 1,200 exercises / task queue vs actual worker execution | Keep generation, attempt, grade, weight update and mastery as separate states. |
| Study/coding/image/full-weight evidence | Combined dashboards may obscure measurement type | Maintain four independent streams and explicit denominators. |
| Training vs evaluation | Foundry and evaluator responsibilities overlap in reporting | REPO-08 orchestrates training; REPO-09 owns independent holdout and mastery report. |
| Training-ready vs release-ready | Five-prerequisite TrainingReadinessGate vs deployment certification | Training authorization is not release certification; keep separate gates. |

### Candidate-data duplicate and conflict entries

- Candidate Q&A versus approved dataset: exporter output is pending review, rights unverified and training-ineligible until the canonical dataset compiler and authorization gates accept it.
- Catalog knowledge versus model mastery: repository facts do not prove weight updates, target-level training, evaluation passes or mastery.

## Current blockers to keep visible

- A real authorized isolated FleetExecutor binding is required for task execution and signed receipts.
- Per-target rights-cleared datasets, private holdouts, compute authorization, signed tickets, checkpoint save/reload and independent evaluations must be evidenced.
- GPU access is not implied by GitHub CPU runners or a declared local endpoint.
- Do not claim all 120 trained, mastered, benchmarked or production-ready based on package/registry counts.
- Review funding/advisory Q&A for factual currency, rights, privacy and explicit training permission before any authorized dataset compilation.
- Keep candidate exporter output separate from approved manifests and checkpoint workflows.

## Provenance and status

- Repository: `DreamCo-Technologies/Dreamcobots`
- Source branch: `main`
- Source commit used for this synthesis: `0fd272d6ee9d08bebc2bc3f05945186566f76a31` (2026-12-16T23:10:38Z).
- Markdown preservation catalog: `docs/MARKDOWN_DOCUMENTATION_CATALOG.md`, blob `03e0962d44df20537e0028ab4d9a5b5a65b6d76a`; it inventories 2,004 `.md` blobs at baseline commit `e12c264373db2556657d5a24e0b2288d1a963a18`.
- Current generated category index: `docs/MARKDOWN_CATEGORY_INDEX.md`, blob `ad4780953d857da8f867a3b5179fa70ec544320c`; it reports 2,010 tracked `.md/.mdx` files in 51 top-level categories. These counts have different extensions/snapshot scopes and are not silently reconciled.
- Current docs index: `docs/README.md`, blob `1f075ee798055a20aff2b7e9b7d28285fa8f2e21`.
- Engineering index: `BUDDY_ENGINEERING_INDEX.md`, blob `c97af6b00a4e76b15036945649201009a6eb1eeb`.
- Next-chat handoff: `BUDDY_NEXT_CHAT_HANDOFF.md`, blob `b25a2984d97421273c6a163d74b53a96b0fcef9e`.
- Organization policy: `docs/NOTES_ORGANIZATION.md`, blob `297360fad502e48c1a106586c1cb273b5673475e`.
- Preservation rules: `docs/MARKDOWN_PRESERVATION_AND_STATUS_RULES.md`, blob `4a9c031a092b55befd324179c2e0bc31b6f96191`.
- Architecture conflict register: `docs/ARCHITECTURE_RECONCILIATION.md`, blob `95ebe338a68f5d5868f4e6afb818c6db6b76d671`.
- Root README: `README.md`, blob `b49cd21e70ec8de5975030824130423c79edff4c`.

The seven volumes are curated navigation and synthesis layers over the source corpus, not destructive concatenations. Original files, paths, Git blobs, and historical wording remain intact. A source path being listed does not mean its full contents have been audited or its claims verified. Each claim retains its source path and must be checked against current code, tests, runtime receipts, and exact tested SHA before being promoted to implementation truth.


## Supplemental provenance — capital/advisory implementation

- Funding/resource/advisory foundation: PR #19623, merged by the repository account at merge commit `89140946d6d6bc3a34469dd665b2d84fbb07051b`.
- Proposal/document/training-candidate follow-up: PR #19632, branch `feat/buddy-proposal-documents-training-export-20261216-v2`, source snapshot `c5b7756729d632359f09d87371562dcf1cbd0728`.
- The follow-up snapshot adds proposal and DOCX generation, candidate Q&A export, source-map updates and duplicate/conflict entries. It is a review snapshot, not a verified release.
- At this snapshot, exact-head CI, Ruff/Black, pytest and CodeQL checks were queued; no passing result or production-readiness claim is implied.
- The original volume synthesis provenance above remains unchanged; this is an additive source supplement.
