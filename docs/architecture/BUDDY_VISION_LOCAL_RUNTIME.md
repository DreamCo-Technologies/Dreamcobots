# Buddy Vision: local-first runtime slice

**Status:** implementation candidate; repository and CI verification pending. This document does not claim live camera capture, installed model weights, or production inference.

## Delivered in this slice

- Shared Python orchestration for still-image and host-authorized live-camera frames.
- Purpose-bound session checks fail closed unless the host verifies the consent receipt, the session is active/unexpired, the modality is allowed, and the capture indicator is visible. Consent/session state is rechecked after provider/detector inference and immediately before a new observation is cached, preventing a mid-inference revocation from producing a stored result.
- Source SHA-256, provider revision, policy revision, prompt, tenant, owner, session and modality bind cache identity.
- SQLite stores observation metadata only; raw image bytes are not persisted. Persistent cache files are restricted to owner-only permissions and SQLite secure-delete is enabled. Session revocation purges only that tenant/session's cache.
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


## Authenticated still-image endpoint hardening

The existing `POST /api/buddy/analyze-image` route is now guarded by same-origin validation, the signed Buddy OAuth session, and an eight-request-per-minute rate limit. The global 100 KB JSON parser defers this route so the route can authenticate before invoking its own 9 MB bounded JSON parser. The route accepts Base64 JPEG, PNG, or WebP only; remote `imageUrl` values are rejected to avoid server-side remote fetching/SSRF. The image validator checks canonical Base64, declared MIME against file signatures, dimensions and a 20-megapixel ceiling; prompt length is capped at 1,200 characters. Responses include a SHA-256 source fingerprint and dimensions; this route does not persist the submitted bytes and provider errors are returned without upstream detail.

**Remaining limitations:** this upload route is a user-initiated still-image action, not a live camera-session implementation. It does not yet issue or verify a canonical ConsentVault receipt, and its lightweight format-header checks are not a substitute for a hardened full image decoder. The provider must still safely decode the bytes. Bind the canonical consent/rights policy and add a decoder with decompression-bomb protections before treating this as a complete production upload pipeline.


## Capture-consent receipt binding adapter

`buddy.vision.consent.CanonicalConsentReceiptVerifier` is a fail-closed adapter for the host's canonical capture-consent authority. The host must inject a lookup that verifies the canonical receipt signature and checks the live revocation source; this adapter then binds receipt ID, tenant, owner, purpose, modalities, active state, revocation state and expiry to the exact `VisualSession`. A session cannot outlive its grant. This is deliberately separate from creator likeness/commercial licensing in `media_studio`: permission to analyze a camera or screen is not inferred from permission to use a person's likeness.

The adapter is not a production integration until a real host lookup is wired and tested against the authoritative consent store. A stub or client-supplied claims object is not evidence of consent.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [server/buddy-local-chat-adapter.ts](server/buddy-local-chat-adapter.ts)
- [tools/buddy_local_bridge.py](tools/buddy_local_bridge.py)
- [tools/buddy_local_chat.py](tools/buddy_local_chat.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-local-chat-adapter.test.ts](tests/buddy-local-chat-adapter.test.ts)
- [tests/test_buddy_local_bridge.py](tests/test_buddy_local_bridge.py)
