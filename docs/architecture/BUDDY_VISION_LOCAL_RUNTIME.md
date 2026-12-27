# Buddy Vision: local-first runtime slice

**Status:** implementation candidate; repository and CI verification pending. This document does not claim live camera capture, installed model weights, or production inference.

## Delivered in this slice

- Shared Python orchestration for still-image and host-authorized live-camera frames.
- Purpose-bound session checks fail closed unless the host verifies the consent receipt, the session is active/unexpired, the modality is allowed, and the capture indicator is visible.
- Source SHA-256, provider revision, policy revision, prompt, tenant, owner, session and modality bind cache identity.
- SQLite stores observation metadata only; raw image bytes are not persisted. Session revocation purges only that tenant/session's cache.
- ONNX adapter accepts an already-loaded, SHA-pinned session plus explicit preprocessing and decoder functions. It does not guess tensor layouts or download weights.
- MediaPipe Face Mesh adapter emits only a low-confidence lip-aperture activity cue. It does not identify people, infer emotion/health/intent, or transcribe speech.
- Text-only Buddy voice-output bridge requires explicit voice-output enablement and speaks uncertainty with the summary. Microphone capture and speech recognition remain separate host-authorized capabilities.

## Integration boundaries

The browser/native host remains the sole owner of camera and microphone permissions, visible indicators, pause/stop, expiry and revocation. This package does not open devices or start background capture. The authenticated `/api/buddy/analyze-image` route and Creator Studio router must be audited and wired by their existing owners; this package must not bypass authentication or trust request-body identity fields.

## Local setup

The core package and tests use Python's standard library. Optional integrations are supplied by the host:

- ONNX Runtime: provide an already-loaded inference session, a model SHA-256, preprocessing and decoding adapters.
- MediaPipe: provide an initialized Face Mesh processor and RGB frame array.
- Voice: provide Buddy's approved speech-output callback and set `voice_output_enabled=True` only after the host verifies the user's explicit setting/permission.

No dependencies, weights, cloud credentials, or camera permissions are installed or requested by this package.

## Verification

Run `python3 -m unittest tests.test_buddy_vision_runtime -v`. Passing the synthetic suite proves contract behavior only; it is not real-model, camera, audio, integration, or production evidence.

## Remaining gates

1. Bind the consent verifier to the canonical consent ledger and authenticated principal.
2. Connect the existing camera-session lifecycle and persistent capture indicator; never use a server-side camera opener.
3. Add verified image decoding with MIME, byte and pixel limits at the authenticated upload boundary.
4. Pin and license-review selected ONNX and MediaPipe model assets; produce exact model hashes and held-out detection metrics.
5. Integrate voice output with existing Buddy speech settings and test interruption/stop behavior.
6. Add route-level tenant-isolation, revocation-race, privacy, latency and offline tests on the exact merged base SHA.
