# Cross-repository dispatch readiness

## Current state

- Canonical orchestration remains in `DreamCo-Technologies/Dreamcobots`.
- The standalone `DreamCo-Technologies/dreamco-media-studio` repository did not exist at the last repository lookup. The local bootstrap scripts can create it privately when an owner runs them with authenticated GitHub CLI access.
- The package manifest is catalogued only. It deliberately reports `runtime_verified: false` and `integration.contract_status: pending`.
- No `DREAMCO_CROSS_REPO_TOKEN` is configured by this change, and no repository-dispatch receiver is enabled.
- Current package code includes model architecture scaffolds, rights-aware dataset preparation, strict checkpoint verification, and local MP4 assembly. It does not contain the concrete trained voice/image/video/music adapters needed to render a full scene from a remote job.

## Why the receiver is not enabled yet

A workflow that accepts a payload and then fabricates synthetic identities, emits placeholder media, or writes a success receipt would create false evidence. The existing `BuddyDirectorEngine` is adapter-driven: concrete local adapters must be supplied, and the engine must verify project-scoped consent, source rights, model-license evidence, and artifact paths before a scene can be produced. A random synthetic embedding is not a substitute for a real consent flow or a trained generation model.

Until the adapters exist and pass integration tests, Buddy must not advertise `media.video.produce_scene`, claim an MP4 was rendered, or promote this repository beyond `catalogued`.

## Required implementation sequence

1. Create the standalone repository privately using `bash scripts/init_and_push.sh` or `scripts/init_and_push.ps1`.
2. Verify that the extracted repository has `.dreamco/capability.json` at its root and that its own CI is green on an immutable commit.
3. Implement concrete, local model adapters for music, voice, image, video, and lip-sync. Each adapter needs deterministic input/output contracts and a test fixture that does not contain personal biometric data.
4. Add a dispatch-job JSON Schema with strict size limits, job-ID validation, allowed render modes, explicit consent/rights references, model checkpoint digests, and bounded resource/time requests.
5. Implement the receiver as a separate, authenticated workflow. It must validate the payload, reject unknown or unauthorized identity IDs, run the renderer without exposing secrets to untrusted code, and upload only verified artifacts.
6. Produce a receipt containing the immutable source commit, job ID, artifact paths, byte sizes, SHA-256 digests, consent/rights evidence references, model checkpoint digests, and a terminal status. Verify downloaded artifact bytes before recording `dispatch_receipt_sha256_verified`.
7. Add the central Buddy dispatcher only after the receiver workflow and repository exist. Store a fine-grained token as a GitHub Actions secret in Dreamcobots, scoped only to the standalone Media Studio repository. Never commit the token or pass it through the job payload.
8. Require a human approval record before promotion. Sandbox and production verification remain separate lifecycle states.

## Future workflow contract

The proposed event name is `dreamco-media-render`. The payload should contain a unique `job_id`, `scene_id`, `mode`, prompt/script references, identity references, music settings, resource limits, and evidence references. Do not place raw media, biometric embeddings, secrets, or unrestricted local file paths in the dispatch payload.

Expected outputs are `receipt.json`, a verified MP4, and a verified WAV only after a real render succeeds. A planning-only or failed job must report `planned_not_rendered` or `failed`; it must never produce a success receipt.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/integration/cross_repo_dispatcher.py](buddy/integration/cross_repo_dispatcher.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
