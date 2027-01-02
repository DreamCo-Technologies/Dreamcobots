# DreamCo Media Foundry

## Status

The first deliverable is a CPU-only production planner and rights-gated adapter contract. It does not download model weights, call hosted APIs, create media, or claim a render has completed. GPU workers remain optional executors.

## Architecture

- Buddy supplies a structured production request.
- The Stage 08 director validates the request and creates a shot plan.
- `buddy/media/sellability_gate.py` is the canonical asset-rights decision point.
- Real-person reference media must additionally pass the exact-file consent registry.
- A worker injects render adapters; the control plane has no hard-coded provider.
- Outputs should carry provenance sidecars and pass the existing media quality gate.

## CPU planning worker

The provider-neutral service in `stages/08_media_studio/worker/` exposes liveness/readiness endpoints and an authenticated plan-submission endpoint. It persists only validated plans beneath a configured spool directory. It binds to loopback by default, requires a runtime bearer token, limits request bodies, and runs in a non-root container. It does not execute arbitrary commands or render media. See the worker README for deployment and network-boundary guidance.

## Plan-only workflow

Run `python stages/08_media_studio/director.py stages/08_media_studio/shot-list.example.json --output media-plan.json`. The output status is `planned_not_rendered`. This is suitable for a CPU runner.

## Render adapter contract

A worker adapter implements `render_shot(shot, context)` and returns an `asset_uri`. Call `render_production` with an explicit rights manifest, a non-empty model checkpoint manifest, a local license-evidence root, and an adapter mapping. Every asset must pass the canonical sellability gate and explicitly set commercial redistribution permission to true. Every model checkpoint and dependency must pass `buddy.media.model_license_gate.verify_model_record`. All render inputs must be sellable; `train_only` and `reference_only` assets cannot be rendered.

Each checkpoint record must also declare one unique pipeline `component` role. The director derives required roles from the production plan rather than trusting the manifest: visual productions require `video`; dialogue requires `voice`; music cues require `music`; image prompts require `image`; dialogue with cast identities requires `lip_sync`; and sound-effect cues require `sound_effects`. The Stage 3 engine independently requires every adapter stage it invokes (`music`, `voice`, `image`, `video`, and `lip_sync`). Missing or duplicate component records block rendering.

The Stage 3 engine renders each scene in a unique private workspace and rechecks real-person consent after inference. If an exact-file consent grant or project-scoped identity authorization is revoked or invalidated during rendering, the scene workspace and intermediate outputs are discarded; no success manifest is returned.

For real-person references, include `subject_type: real_person`, `reference_path`, `consent_registry_path`, `kind` (`voice` or `image`), and `consent_purpose`. The registry checks the exact file hash, scope, revocation and expiry.

## Rights and ownership

Open weights are not a blanket grant of rights to outputs, training data, voices, likenesses, or redistributed checkpoints. Record the exact model checkpoint, code license, dependency licenses, dataset provenance, consent scope and customer agreement for each release. DreamCo-original assets may be marked internally owned only when owner-assignment and rights evidence requirements are met. Unknown or incomplete rights are blocked.

## Explicit non-goals for this phase

- No model training or LoRA fine-tuning.
- No GPU provisioning or paid endpoint creation.
- No voice or likeness cloning without existing consent gates.
- No automatic publishing to YouTube or other platforms.
- No promise of 4K, multi-minute continuity, watermark robustness, or unrestricted commercial rights without measured validation and legal review.

## Model license verification

The candidate registry at `config/buddy-media-model-registry.example.json` is intentionally unapproved. Candidate names are discovery leads, not license conclusions. Before commercial deployment, create a reviewed record for the exact checkpoint and supply a checkpoint file path contained within the evidence root and verify its actual bytes against the checkpoint SHA-256, plus the SPDX license identifier, local license evidence file and hash, model-card HTTPS URL, explicit commercial-use and redistribution permissions, and a non-empty dependency inventory. The gate hashes the checkpoint file itself on every verification; a declared hash without the corresponding file is not sufficient. `buddy.media.model_license_gate.verify_model_record` fails closed unless all required evidence is present and every dependency has a reviewed MIT or Apache-2.0 license record. This gate does not clear training datasets, likenesses, outputs, trademarks, or customer content; those remain separate rights decisions.


## Isolated execution contract

The worker-side `execution_contract.py` defines a provider-neutral boundary for future GPU executors. It validates worker capabilities, bounded resource requests, the plan file's location and SHA-256, job-state transitions, and returned artifact paths, MIME types, sizes, and hashes. Symlinks and path traversal are rejected. This module does not provision GPUs or execute workloads. Concrete providers must run in isolated workers and call the canonical rights, consent, and checkpoint-license gates before generation.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/media/sellability_gate.py](../buddy/media/sellability_gate.py); focused test: [tests/test_sellability_gate.py](../tests/test_sellability_gate.py).
