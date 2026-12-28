# DreamCo Media Studio — Stage 3 integration

## What this change adds

- stages/08_media_studio/engines/music_composer.py: a PyTorch mel-space velocity and F0-pitch prediction network.
- stages/08_media_studio/core/director_engine.py: an adapter orchestrator that uses the existing Media Director asset-rights gate, checkpoint-license gate, and exact-file ConsentRegistry.
- stages/08_media_studio/run_dreamco_studio.py: a plan-only command-line entry point that uses the existing Stage 08 shot-list contract.
- CPU-only safety-contract tests and a scoped GitHub Actions workflow.

## Important capability boundary

The music network is an architecture/training target, not a pretrained music model. It predicts mel-space values and a pitch guide; it does not decode waveforms, perform stereo mastering, or independently create a finished song. compose_track refuses to run until a trained state dict has been loaded from a file whose SHA-256 matches the supplied expected hash.

The director is an orchestration contract. It requires locally hosted adapters for music, voice, image, video, and lip-sync. This repository change does not invent missing model implementations, download weights, call third-party APIs, provision a GPU, or claim a production render has been verified.

## Consent and rights

- Real-person cast entries must provide exact image and voice reference files.
- Both references must pass the existing buddy.media.consent.ConsentRegistry for the requested purpose.
- All production assets must pass stages/08_media_studio/director.py's canonical sellability gate.
- Every model checkpoint and dependency must pass buddy.media.model_license_gate.verify_model_record.
- Unknown rights, absent consent, revoked consent, expired consent, missing checkpoint evidence, or unreviewed dependencies fail closed.
- Synthetic cast entries are identified as synthetic and do not require biometric enrollment.

The CLI intentionally does not enroll users, friends, or synthetic identities. It never treats random tensors or a boolean supplied by a caller as proof of consent.

## Plan-only use

From the repository root:

    python stages/08_media_studio/run_dreamco_studio.py stages/08_media_studio/shot-list.example.json --output media-plan.json

The result is planned_not_rendered. Actual rendering requires concrete local adapters, trained checkpoints, exact-file rights manifests, and verified consent records.

## Validation

The Stage 3 workflow compiles the new modules and runs the new safety-contract tests plus the existing Media Director and model-license regression suites. A green CI run verifies these contracts only; it is not evidence of trained model quality, a completed media render, GPU execution, or production readiness.
