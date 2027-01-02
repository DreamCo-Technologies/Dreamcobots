# Universal Visual Task Assistant

**Status:** Approved product direction; foundational contract proposed. Runtime implementation and production readiness are not implied by this document.

## Product objective

Buddy is a universal task assistant that can understand user-authorized visual context and guide people through work across domains. Automotive is one specialist vertical, not the product boundary.

A user should be able to describe a goal, share a photo, start a camera session, upload a video, or explicitly share a screen. Buddy should then combine visual understanding, task planning, conversational guidance, relevant media, and evidence-based progress checks.

## Existing repository assets to extend

- `config/universal_task_engine_policy.json` defines the domain-neutral task lifecycle and evidence requirements.
- `config/universal_task_capability_contract.json` defines composable capability contracts and honest completion rules.
- `buddy/evaluation/vision_evaluator.py` and `buddy/training/vision_training.py` provide image-model evaluation and gated classifier-training foundations; neither establishes a general vision-language runtime.
- `config/buddy_video_intelligence_pipeline.json` defines authorized video ingestion, adaptive sampling, timestamped evidence, retrieval, and verification.
- `media_studio/services/storyboard_planner.py` and `media_studio/services/creator_pipeline.py` provide storyboard/job foundations, but the current Creator Pipeline documentation explicitly says most video production types do not yet have real renderers.
- `buddy/server/creator_studio_api.py` provides an authenticated creator-router factory, but the host must mount it with trusted dependencies.
- The existing 120-model fleet remains independent. Shared visual services are capability adapters, not replacement model identities.

## Shared architecture

1. **Universal client shell:** responsive conversation and task workspace for supported web, mobile, desktop, tablet, and smart-display surfaces.
2. **Consent-aware capture host:** operating-system/browser-mediated camera, microphone, file, and screen permissions; persistent capture indicator; pause, stop, expiry, and revocation.
3. **Visual ingestion:** image validation, video metadata, adaptive frame sampling, OCR when needed, timestamp alignment, source hashing, and short-lived storage.
4. **Vision provider abstraction:** interchangeable local or approved remote vision-language providers. Raw images/frames must never be routed to a text-only model as if it can see them.
5. **Observation ledger:** typed observations with source hash, timestamp, confidence, region/frame reference, provenance, and explicit uncertainty.
6. **Universal task engine:** goal, constraints, steps, prerequisites, risks, expected visual states, user confirmations, failure history, and completion evidence.
7. **Media retrieval and production:** relevant sourced images/videos, original diagrams, annotations, narration, captions, and rendered instructional video through the existing Media Studio pipeline.
8. **Domain adapters:** automotive, home/DIY, cooking, education, technology, creative work, business, outdoor/garden, and later domains. Adapters add expertise without owning separate camera or task runtimes.
9. **Evaluation and evidence:** cross-domain holdouts, temporal grounding, progress/error recognition, privacy, accessibility, quality, latency, cost, and exact-revision release evidence.

## Core user journey

1. User describes the task and chooses a modality.
2. Buddy explains what will be captured and requests only the required permission.
3. Host verifies scoped consent and starts capture with a visible indicator.
4. Buddy identifies what it can observe, what is uncertain, and what additional view or measurement is needed.
5. Buddy creates a stepwise plan with risks, tools/materials, and success criteria.
6. Buddy presents instructions alongside sourced media or original illustrative diagrams.
7. User performs a step; Buddy checks a new photo/frame or explicit user confirmation against the expected state.
8. If the result is unclear or wrong, Buddy asks for another view, explains the discrepancy, or replans without erasing prior progress.
9. Completion requires evidence appropriate to the task; safety-critical work can require qualified human review.

## Required boundaries

- Capture permission is not permission to retain, train on, publish, or commercially use media. Each purpose requires separate scope.
- Camera/screen access is never passive or hidden. The native host owns device permission and emergency stop behavior.
- Raw media is ephemeral by default. Retention is tenant/owner-scoped and explicitly authorized.
- Do not identify people or infer sensitive traits, health, emotion, intent, or identity from appearance.
- Do not automate dangerous physical actions. High-risk tasks require explicit human control and domain-specific safety checks.
- Distinguish retrieved evidence, generated illustration, model hypothesis, user statement, and verified observation.
- A storyboard, catalog entry, model listing, test fixture, or queued job is not proof of a real rendered artifact or live model inference.

## Delivery sequence

### Phase 1 — Contract and inventory
- Establish the visual-session, observation, task-step, media-output, and evidence contracts.
- Reconcile the contracts with existing task, video, consent, creator, and 120-model registries.
- Add schema and policy validation tests.

### Phase 2 — Secure still-image assistance
- Add authenticated upload and image-analysis routes using a real vision-capable provider abstraction.
- Enforce file type, byte/pixel limits, tenant ownership, rate limits, safe storage, and prompt/input validation.
- Return grounded observations with uncertainty and source hashes.
- Add a conversation UI for upload, image preview, citations/regions, and follow-up.

### Phase 3 — Live camera and screen sessions
- Implement host-mediated browser/native capture with explicit permissions and visible indicators.
- Add pause/stop/expiry/revocation and streaming backpressure.
- Never claim a browser-only implementation supports every native platform.

### Phase 4 — Universal task guidance
- Connect observations to the existing universal task engine.
- Persist task state and evidence, not raw media by default.
- Add progress verification, error recovery, safety gates, and domain adapters.

### Phase 5 — Video understanding and instructional media
- Integrate adaptive video sampling and timestamped observations.
- Reuse Creator Pipeline for original instructional media.
- Add real image/video/audio renderers only after model, weight, license, cost, and quality verification.
- Deliver playable files only after artifact, captions, rights, and safety checks pass.

### Phase 6 — Cross-device release
- Add responsive clients and supported native capture adapters.
- Test permission denial, interruption, offline recovery, low bandwidth, accessibility, and device capability differences.
- Verify continuity only through authenticated task state, not assumed cross-device camera access.

## Acceptance criteria

A phase is complete only when its user journey works end to end against the authenticated host and real provider dependencies. Required evidence includes:

- Unit, API, integration, privacy, security, and accessibility tests.
- Explicit consent, revocation, expiry, tenant isolation, and deletion tests.
- Real image/video inference receipts bound to the exact model/provider revision.
- Held-out evaluations across at least the domain families in `config/universal_visual_task_contract.json`.
- Timestamped visual grounding and calibrated uncertainty.
- A verified rendered artifact before claiming video generation is live.
- Exact commit SHA, test results, unresolved failures, and remaining blockers.

## Initial known gaps from the main-branch audit

- No dedicated camera-session runtime or host permission/indicator contract was found in the inspected repository paths.
- The existing `POST /api/buddy/analyze-image` route has a first hardening slice: same-origin + signed OAuth checks run before its bounded JSON parser; requests are rate limited; remote `imageUrl` fetching is rejected; Base64, MIME signatures, dimensions, prompt length and a 20-megapixel ceiling are checked; source SHA-256 is returned and this handler does not persist raw media. This is not yet a complete upload-security or consent implementation: its lightweight image-header validation is not a full hardened decoder, the canonical ConsentVault receipt is not yet bound to the route, and tenant-scoped durable upload storage is intentionally absent because raw media is not retained.
- Existing vision training/evaluation code is classifier-oriented, not evidence of general image/video question answering.
- The Creator Pipeline is renderer-agnostic; its own documentation says real video generation is not yet delivered for most production types.
- The authenticated Creator Studio router factory is not, by itself, proof that the production host mounts it with real trusted dependencies.

These are audit findings at the inspected revision, not claims about uninspected external services or future changes.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [buddy/training/vision_training.py](../../buddy/training/vision_training.py); focused test: [tests/test_vision_training.py](../../tests/test_vision_training.py).
