# Buddy Creator Pipeline

## Purpose

This package adds the durable creator-production job control plane used by Buddy's
future YouTube, podcast, music-video, commercial, film, audiobook and short-form
workflows. It is deliberately renderer-agnostic.

## Implemented in this phase

- Typed production requests for voiceovers, podcasts, audiobooks, songs, music videos, YouTube videos, Shorts, commercials, jingles, radio spots, tutorials, explainers, trailers, films and animation.
- Free-form visual styles and music genres, target-platform selection, optional supplied script text, and bounded durations/aspect ratios.
- Tenant- and authenticated-owner-scoped job reads.
- SQLite-backed job persistence and idempotent submission.
- Model identity, checkpoint SHA-256 and license evidence are bound to each approved model decision.
- Explicit pending, running, succeeded and failed transitions.
- Fail-closed per-asset CAP-11 authorization for self and collaborator voice/likeness/character assets.
- Separate trusted provenance/license verification for original synthetic and open-source licensed assets, including a commercial-safe SPDX allowlist and CC-BY attribution evidence.
- Local MOSS-TTS-Nano voiceover adapter through the existing VoiceStudio, including encrypted reference-audio retrieval and CAP-11 rechecks.
- Renderer capability declarations are mandatory; unsupported production types and renderers without an explicit capability set are rejected before a job is queued.
- Separate model-registry decisions for commercial model use.
- Consent and model-rights rechecks before and after rendering.
- Bounded, validated artifact outputs, atomic writes, SHA-256 manifests and private file modes.
- Revocation during rendering prevents output persistence.
- Authenticated worker heartbeats and stale-job recovery prevent abandoned RUNNING jobs from remaining indefinitely; recovery marks them failed and removes partial artifacts.
- No ownership transfer is implied by a successful rights check.

## Integration contract

The application must inject:
1. A configured ConsentPolicyStore using the authenticated server subject and tenant.
2. A trusted asset-rights verifier backed by the canonical asset/provenance registry for synthetic and open-source assets.
3. A trusted model-rights verifier backed by the canonical DreamCo model registry.
4. A real renderer adapter whose models, weights, runtime dependencies and licenses have
   been independently approved and whose quality has been evaluated.
5. Durable storage and an authenticated download API before exposing artifacts to customers.
6. A supervised internal worker that invokes run_pending, refreshes heartbeats, and runs stale-job recovery.

CreatorPipeline is not an HTTP router and must not receive user IDs from untrusted
payloads. The calling API must obtain them from its authentication middleware. The authenticated router factory lives in buddy/server/creator_studio_api.py and requires the host to inject both principal and pipeline dependencies. It exposes job submission and owner-scoped status reads only; it never trusts tenant/user fields in request JSON.

A trusted internal worker calls CreatorPipeline.run_pending(limit=...) to process a bounded batch. This method must never be exposed as a public customer endpoint. Workers should heartbeat long-running jobs and call recover_stale_jobs from a separate maintenance task with a timeout larger than the expected render duration.

## Not claimed

This phase does not include natural-language script generation, neural inference,
voice cloning, music synthesis, image/video generation, lip synchronization, YouTube
publishing, payment processing, or a production web editor. The only concrete renderer currently included is the MOSS voiceover adapter for `voiceover`, `podcast`, and `audiobook`. Music, music video, YouTube video, commercials, film, animation, image/video generation, lip-sync, and sound-effect types are catalogued request types, not delivered renderer capabilities. The tests use deterministic test renderers and do not establish neural output quality. Missing real adapters fail closed at submission rather than accepting a job that will predictably fail later.

## Required next integrations

- Buddy intent-to-storyboard planner and validated scene graph.
- Independently approved MOSS model weights, real CPU inference, speech quality evaluation, and additional voice adapters.
- Music generation with a verified waveform codec/vocoder.
- Image/video inference and temporal consistency evaluation.
- Lip-sync evaluation and dubbing/localization.
- Host application mounting, customer quotas, job cancellation and worker supervision.
- Object storage, secure artifact delivery, and YouTube OAuth/publishing.
- End-to-end quality, rights, privacy, load and cost tests.
