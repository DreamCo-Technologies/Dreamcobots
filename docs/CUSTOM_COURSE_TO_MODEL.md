# Custom course → trained model

Buddy Bootcamp already contains the signed-manifest Foundry trainer. This workflow connects a custom course to that existing trainer; it does not treat source links, lesson completion, or a dataset profile as training permission.

## Current executable path

1. Author a course syllabus with objectives, original lessons, exercises, and answer keys.
2. Build dataset JSONL from material that is owned by DreamCo or explicitly licensed for the intended training use. Keep public-reference-only sources out of the training manifest.
3. Run privacy, secret, quality, deduplication, contamination, and split checks.
4. Obtain a policy-owner-approved Ed25519-signed dataset manifest. The manifest must record commercial-use permission, policy decision ID, approver, dataset hashes, categories, and deterministic split assignment.
5. Pin the exact base-model revision and record its commercial and derivative-weight license evidence.
6. Create a Foundry recipe and tokenizer artifacts. For SFT/LoRA, use the existing stages/05_model_foundry/train_weights.py runner. DPO requires verified preference pairs with lab-passed chosen responses and lab-failed rejected responses. Pretraining requires policy-signed token-shard manifests.
7. Create a request from examples/trainable-course-package.request.example.json, replace every placeholder with real approved paths and ticket IDs, and run:

   python tools/export_trainable_course.py --request path/to/request.json --out artifacts/course-packages/course-id

8. Review course-package.json and README.md. The exporter runs the Foundry preflight and does not update weights.
9. Only after a human approves the compute budget and run ticket, execute the recorded command with --execute --authorize-weight-updates --authorization-reference APPROVED-RUN-TICKET.
10. Evaluate the checkpoint against untouched private holdouts and independent domain/runtime/safety benchmarks. Generate the model card, deployment manifest, rollback evidence, and commercial rights review before release.

## Supported methods versus roadmap

| Method | Current state |
|---|---|
| SFT | Existing weight trainer |
| LoRA | Existing adapter path in trainer |
| DPO | Existing trainer; strict lab-evidence requirements |
| Continued pretraining | Existing packed-token stage with signed shard manifests |
| Teacher demonstrations | Can be converted to verified SFT trajectories when output rights are explicit |
| QLoRA | CUDA-guarded 4-bit NF4/PEFT path added; requires compatible GPU worker validation |
| Logit/feature KD | Reusable loss primitives added; complete teacher/student training loop pending |
| On-policy distillation / GRPO | Group-relative and clipped policy-loss primitives added; signed rollout generation/reward runner pending |
| From-scratch 45M/65-model pretraining | Research lane only; compute and dataset volume must be provisioned and measured |

Do not represent planned methods as executable capabilities until there is a runner, tests, and benchmark evidence.

## Model ladder and graduation

- L0 Course: syllabus, lessons, provenance and rights review.
- L1 Tiny student: an actual LoRA/SFT checkpoint and hidden course exam.
- L2 Distilled student: rights-cleared teacher trajectories and independently measured student/teacher gap.
- L3 Division specialist: owner-approved domain curriculum, tools, benchmarks, safety and regression suites.
- L4 Release candidate: reproducible checkpoint, public benchmark, private holdout attestation, cost/latency, model card and rollback.
- L5 Commercial: redistribution rights, independent signoff, support policy and human commercial approval.

The machine-readable requirements live in config/buddy-model-ladder-frontier-gap.json. The interactive browser dashboard is at website/model-foundry.html; GPU queue, synthetic data and benchmark tooling are documented in docs/GPU_TRAINING_FACTORY.md and docs/ADVANCED_BENCHMARKING.md.

## Important boundaries

- The package request is not itself a signed rights authorization. The Foundry cryptographic verifier is authoritative.
- The exporter stores references and hashes; it does not copy customer data or alter signed manifests.
- A preflight-passed package is not a completed training run.
- A checkpoint is not proof of model quality. Publish benchmark methodology and results, including failures.
- A custom course can produce a domain specialist; it cannot guarantee frontier-model competitiveness. That claim requires independently reproducible evidence.
