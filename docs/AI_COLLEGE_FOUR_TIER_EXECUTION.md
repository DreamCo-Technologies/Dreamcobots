# AI College four-tier execution contract

## Purpose

This contract extends the existing 65-lane course generator with explicit execution responsibility. It does not replace the canonical MasterBot registry, the 45-domain university map, the 55-profile occupational catalog, or the existing six-module course builder.

## Ordered execution model

1. **AI-first:** digital research, planning, drafting, coding, data analysis and simulation. Tool permissions and external side effects remain bounded.
2. **Robot / physical automation:** only tasks with a real physical executor. Hardware scope, hazard assessment, safety interlocks and emergency-stop procedures are mandatory.
3. **Human + AI + robot swarm:** the AI role, robot role and qualified human supervisor must be named. Handoffs, stop conditions, escalation and rollback are explicit.
4. **Human-mandatory:** regulated sign-off, bedside care, legal representation, accountable professional judgment and other high-stakes decisions remain with qualified humans. Assistance does not transfer liability or authority to an AI.

A task is routed by its actual execution responsibility, not by a blanket assumption that every task can or should be automated.

## Source-backed occupational mapping

The builder reads the canonical `config/masterbot-65-registry.json` and an optional `config/ai-college-task-assignments.json`. Each assigned task must include a source system, pinned source version, source record ID, occupation code, source URL and rights-review state. O*NET is the preferred occupational backbone, but task statements are never fabricated when a mapping is absent.

The generated 65 course shells intentionally mark empty tiers as `pending`. Missing data is not evidence that a tier is unnecessary. A future assignment-schema extension may mark a tier `not_applicable` only with a documented rationale and reviewer.

## Generate and test

```bash
python tools/build_ai_college_task_routing.py
python -m unittest tests.test_build_ai_college_task_routing -v
```

Output defaults to `stages/02_curriculum/ai_college_manifests/`. The generator does not commit generated files, start model training, or claim graduation. It reports task-mapping gaps and rejects malformed source records or missing execution controls.

## Graduation

Course generation is not graduation. Graduation remains blocked until task mappings are reviewed, sandbox tests pass, unseen holdout and regression tests pass, required physical safety evidence is present, and human sign-off is recorded for mandatory human tasks. Master's-level capstones require real delegation to at least three other divisions and retained integration evidence.

## Training and IP controls

Reverse engineering is limited to owned or explicitly authorized targets. Third-party sources remain subject to item-level license, attribution, privacy and training-rights review. Distillation requires a separately authorized run ticket and verified teacher-output rights. Failure traces are eligible for preference training only after the repair is verified and privacy/training rights are approved.

SHA-256 digests provide integrity checks, not cryptographic signatures. No course manifest, catalog record or generated file starts training or certifies a model checkpoint.
