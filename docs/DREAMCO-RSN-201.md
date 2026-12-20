# DREAMCO-RSN-201 — Universal Reasoning Mastery Curriculum

## Purpose

DREAMCO-RSN-201 defines 24 task-scoped reasoning tactics across seven families. It supersedes the six-module DREAMCO-RSN-101 course as the expanded curriculum taxonomy while preserving the earlier course identifier and records for historical traceability.

## Routing and token budgets

Each tactic declares a target model tier (\`45m\`, \`350m\`, or \`1b\`) and a budget for explicit, user-visible rationale or verification summaries. These are routing targets, not guarantees about hidden model computation or universal tokenizer-equivalent limits. RSN-01 requests no rationale for deterministic transforms. The router should select the least expensive capable model and escalate only when measured confidence, task risk, or verifier failure justifies it.

The course does not require models to reveal private chain-of-thought. Training targets should contain concise conclusions, decision summaries, formal proofs where appropriate, executable artifacts, and independently checkable evidence.

## Taxonomy

The curriculum contains RSN-01 through RSN-24, grouped into Reflex & Compression; Formal & Deductive; Causal & Probabilistic; Search & Planning; Adversarial & Verification; Creative & Cross-Domain; and Strategic & Meta-AI.

## Dataset boundaries

The builder emits 48 curriculum SFT examples and 24 GRPO candidate records. These are author-created curriculum seeds, not verified model trajectories. All rows are marked \`eligible_for_training: false\`. GRPO candidates use the Foundry-compatible \`test_suite\` field but deliberately contain no fabricated owner-authored tests. They must receive independent tests, rights/provenance review, deterministic train/validation/holdout assignment, and owner authorization before inclusion in the signed Foundry manifest.

Holdout exams must live in a separate, access-controlled evaluation source. They must never be copied into SFT prompts, GRPO prompts, training splits, or candidate artifacts. A passing reference-code test validates only the reference implementation; it does not demonstrate that Buddy learned a tactic.

## Certification semantics

\`validate_generated_files\` validates taxonomy identity, row counts, JSONL structure, and quarantine flags. It does not issue a mastery certificate. Model mastery requires an actual model/checkpoint identity, held-out tasks, independent graders, repeated evaluation, calibration measurements, and signed evidence bound to exact source and checkpoint hashes.

## Nightly workflow integration

The existing \`.github/workflows/foundry_fast_train.yml\` nightly job generates quarantined self-play candidates and does not update weights. This course does not modify that workflow or claim that a GRPO optimizer exists. Once the missing owner-authored \`test_suite\` records and signed dataset authorization are available, candidates can be admitted through the existing Foundry process. Actual weight updates remain a separate, explicitly authorized GPU workflow.

## Safety and governance

- No external tools or network access are granted by a tactic definition.
- Model tier labels are target routing tiers, not proof that the corresponding model artifacts exist or are trained.
- Reasoning token budgets apply to explicit rationale/trace output and should be measured using the deployed tokenizer.
- No nightly process may promote a checkpoint, merge a PR, or deploy a service.
- Preserve source history and prior course evidence; do not relabel DREAMCO-RSN-101 receipts as RSN-201 mastery.
