# DreamCo Voice Studio — Phase 2

## Scope

This package adds consent-gated voice-reference enrollment and local speech generation. It is a concrete runtime integration, not a trained DreamCo voice model. The production inference adapter targets the OpenMOSS MOSS-TTS-Nano ONNX CPU runtime. It uses a locally installed moss-tts-nano command and a pre-downloaded model directory; it does not call a hosted inference API.

## Model selection and licensing

The initial adapter supports only:

- TTS: OpenMOSS-Team/MOSS-TTS-Nano-100M-ONNX
- Audio tokenizer: OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX
- Model family license: Apache-2.0, subject to exact revision and artifact verification.

MOSS-TTS-Nano is documented by its upstream project as a 100M-parameter CPU-capable model with voice cloning and 48 kHz stereo output. DreamCo still requires exact immutable revisions, per-file SHA-256 digests, a recorded license review, and an independently injected model-registry license verifier before the adapter will initialize. A manifest field alone is not treated as proof.

The Chatterbox repository is deliberately not selected as the default because its upstream project posted a retirement notice in August 2026. Model choices must reflect maintenance status as well as code and weight licenses.

## Install the local runtime

Use a dedicated Python 3.12 environment for the upstream MOSS-TTS-Nano package. Follow its official setup instructions and install the ONNX CPU runtime. Keep the upstream checkout and model files outside this repository. Do not run the upstream downloader from a production inference worker.

The expected local model directory contains the TTS and audio-tokenizer ONNX artifacts and this DreamCo-generated file:

dreamco-model-manifest.json

Example manifest:

    {
      "schema_version": 1,
      "model_id": "OpenMOSS-Team/MOSS-TTS-Nano-100M-ONNX",
      "tokenizer_id": "OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX",
      "license": "Apache-2.0",
      "model_revision": "<40-character immutable commit SHA>",
      "tokenizer_revision": "<40-character immutable commit SHA>",
      "license_review": {
        "review_id": "<DreamCo license review reference>",
        "reviewer": "<authorized reviewer>",
        "reviewed_at": "<ISO-8601 timestamp>",
        "license_url": "https://github.com/OpenMOSS/MOSS-TTS-Nano",
        "commercial_use": true
      },
      "artifacts": [
        {"kind": "tts", "path": "<relative model file>", "sha256": "<64-character SHA-256>"},
        {"kind": "audio_tokenizer", "path": "<relative tokenizer file>", "sha256": "<64-character SHA-256>"}
      ]
    }

The manifest is validated at engine startup. A trusted registry verifier must independently validate the manifest. All listed files must be regular files inside the model root; symlinks, path traversal, missing files, digest mismatches, missing revisions, missing review records, or unapproved licensing stop startup.

Run inference in offline mode. The adapter sets HF_HUB_OFFLINE=1, TRANSFORMERS_OFFLINE=1, and HF_DATASETS_OFFLINE=1, invokes the packaged command without a shell, and requires a local model directory. It uses ONNX Runtime CPU by default; GPU support can be added as a separately verified adapter.


### Pinned model download and manifest creation

Install the optional download helper in the model-preparation environment:

    python -m pip install -e "./media_studio[voice-model-tools]"

Resolve and review the exact immutable commit SHAs for both official Hugging Face repositories, then run:

    python media_studio/scripts/prepare_moss_tts_nano.py \
      --models-root /secure/local/models/moss-tts-nano \
      --tts-revision <40-character-model-commit-sha> \
      --tokenizer-revision <40-character-tokenizer-commit-sha> \
      --runtime-revision <40-character-runtime-source-commit-sha> \
      --review-id <DreamCo-license-review-reference> \
      --reviewer <authorized-reviewer> \
      --reviewed-at 2026-12-02T00:00:00Z \
      --commercial-use-approved

The command downloads only the two pinned weight repositories, inventories every downloaded model file, calculates SHA-256 digests, and writes the manifest atomically. Install the upstream CLI from the exact runtime source revision recorded in the same manifest. It refuses an existing manifest, incomplete revision IDs, symlinks, and empty downloads. Do not copy model weights into Git. The explicit commercial approval switch records a reviewer decision; it does not replace the independent model-registry verifier required at runtime.

## Consent and enrollment

The caller must supply tenant and subject IDs obtained from the authenticated server session. Do not accept identity IDs from browser form fields as proof of identity.

1. Create a voice consent record in ConsentPolicyStore with the required enroll and generate operations.
2. Ensure the record's purpose and commercial scope match the intended job.
3. Call VoiceStudio.enroll_reference with a 1–30 second, mono or stereo, uncompressed 16-bit PCM WAV.
4. The reference recording is validated for sample rate, duration, silence and clipping, then encrypted in the identity vault.
5. Call VoiceStudio.synthesize with an authenticated requester, exact voice asset ID, text and purpose.
6. The service rechecks consent and revocation before reading the encrypted reference audio and again after inference before returning the generated bytes. Commercial jobs require explicit commercial consent. If consent is revoked while the local model is running, the inference may finish locally, but its output is discarded and never returned to the caller.

The voice asset must be owned by the authenticated subject and have modality voice. Reference audio is never written into the repository or an unencrypted persistent cache.

## Python integration

    from engines.moss_tts_nano import MossTTSNanoEngine
    from services.voice_studio import VoiceStudio

    engine = MossTTSNanoEngine(
        models_root="/secure/local/models/moss-tts-nano",
        license_verifier=dreamco_model_registry.verify_license_manifest,
    )
    studio = VoiceStudio(consent_store, engine)

    # consent_store must be initialized with trusted consent and liveness verifiers.
    result = studio.synthesize(
        tenant_id=authenticated_tenant_id,
        authenticated_requester_id=authenticated_subject_id,
        voice_asset_id=voice_asset_id,
        text="Welcome to DreamCo Media Studio.",
        purpose="movies",
        require_commercial=True,
    )
    # result.audio is verified PCM WAV bytes; persist it through the approved asset/export service.

## Verification boundaries

The focused CPU test suite verifies consent checks, revocation, modality checks, audio validation, output integrity, and model-manifest rejection. The deterministic engine in tests is only a test double; it is not evidence of neural speech quality.

A production inference verification still requires a real, locally installed MOSS-TTS-Nano ONNX checkpoint, the independent model-license registry verifier, and an approved reference recording. Until that hardware/model run produces an independently inspected WAV artifact and quality report, neural inference remains integration_pending, not production-verified.

## Upstream references

- https://github.com/OpenMOSS/MOSS-TTS-Nano
- https://github.com/OpenMOSS/MOSS-TTS
- https://huggingface.co/OpenMOSS-Team/MOSS-TTS-Nano-100M-ONNX
- https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX

## Strict session-bound private voice clone entry point

Use `media_studio.services.consented_voice_clone.ConsentedVoiceClone` for new private clone integrations. It composes the canonical signed/encrypted consent vault, existing VoiceStudio, and the local MOSS adapter. Legacy VoiceStudio API callers do **not** automatically acquire the extra session-bound grant; do not expose them as a public clone endpoint. The server must supply the authenticated tenant, requester, session, exact asset ID and a separately trusted Ed25519 grant public key. The signed grant binds the canonical consent ID, consenting subject, exact reference WAV asset name and SHA-256, allowed purpose, approved exact text SHA-256, license-review reference, permission kind (self or licensed), approved attribution, disclosure, operations and at most 24-hour expiry. The signed canonical consent itself must be finite and name/hash-bound. No impersonation, inferred consent or public figure identity cloning is authorized. Issuing the grant and verifying the subject and source license are separate trusted server responsibilities; caller flags are not identity evidence. Private synthesis is not publishing authorization. Channel/territory/transformation-restricted consents are blocked by this entry point until a corresponding approved output adapter is configured.

The actual WAV carries a RIFF INFO ICMT synthetic disclosure and approved attribution, with grant and reference digest provenance in the local result. RIFF metadata is removable; it is **not** a forensic watermark. The result never asserts neural clone verification or production readiness. Consent and grant are checked before and after local generation, and revoked/expired output is withheld. Output should remain private until the distinct approved export/publication flow verifies consent, metadata and rights.

The MOSS process requires a verifiable separate Linux network namespace (only loopback), exact rechecked local model files, a private temporary HOME and bounded output. An unsupported, unprovisioned or unverified environment is blocked. Environment variables alone are not network isolation. Do not run arbitrary runtime code, install third-party packages or download model files through this path. A trusted local runtime must live in a separately hardened worker; local CLI argument visibility means confidential scripts need additional process isolation. CPU synthetic-tone contract tests exercise signed consent, reference encryption, rights, exact script/session and disclosure—not neural voice cloning. No external voice sample was used and no real ONNX model has been exercised yet.
