# DreamCo Media Studio

Local-first PyTorch research foundation for DreamCo's Stage 1 voice/identity, Stage 2 visual/video, and Stage 3 music workflows. This package is intentionally separate from Buddy's runtime and remains an experimental capability until real-data training, evaluation, rights checks, and production inference are independently evidenced.

## Included

- Consent-vault foundation with project-scoped records, single-use invite tokens, revocation, HMAC integrity, and embedding-file integrity checks.
- Buddy persona bridge that requires authenticated consent-grant allowlists and separate voice/likeness permissions before resolving vault embeddings.
- Face and speaker encoder, acoustic model, image VAE/DiT, video network, lip-sync network, and mel/F0 music-composer architectures.
- Rights-aware local dataset preparation for voice, music, and video keyframes.
- Fail-closed Stage 1 and research-only Stage 2/3 training entry points.
- SHA-256-anchored checkpoint loading and runtime status/reload hooks.
- Native MP4 assembly using local PyAV/FFmpeg libraries with H.264/AAC read-back verification; no shell subprocess or hosted media API.
- Focused CPU contract tests and GitHub Actions workflow.
- One-command local bootstrap, test, and safe GitHub publication script.

## Honest capability status

These are model architectures and training workflows, **not pretrained production models**. Dataset preparation does not grant rights or consent. A source is training-eligible only when its sidecar records the required authorization and provenance. Training outputs must be evaluated and checkpoint hashes independently trusted before inference is enabled.

The Stage 2/3 trainer is research-only. It does not establish temporal lip-sync quality, production face generation, or finished music generation. The current work does not claim a production vocoder or production-ready movie pipeline.

## One-command setup and publish

From this directory (`media_studio/` inside the canonical Dreamcobots repository), run:

```bash
bash scripts/init_and_push.sh
```

On Windows PowerShell, use:

```powershell
.\scripts\init_and_push.ps1
```

For either platform, pass `--skip-push` (Bash) or `-SkipPush` (PowerShell) to run setup and tests without creating or pushing the standalone repository.

The script creates missing package directories without overwriting existing files, creates/uses `.venv`, installs CPU-matched PyTorch packages and media/test dependencies, installs the package, runs `pytest tests -q`, and then publishes the standalone package to `DreamCo-Technologies/dreamco-media-studio`. It requires an authenticated GitHub CLI (`gh auth login`) with permission to create repositories in the DreamCo-Technologies organization.

**Safety defaults:** the remote repository is created private if it does not exist; use `--public` (Bash) or `-Public` (PowerShell) only if public release is intended. An existing repository must already match the requested visibility; the script will not silently change it. The script never force-pushes, refuses to replace an unrelated `origin`, and stops if an existing remote history cannot be fast-forwarded. Use `bash scripts/init_and_push.sh --skip-push` for local setup and tests only. Personal media, biometric vaults, datasets, checkpoints, secrets, and generated renders are excluded by `.gitignore`.

The canonical source of truth remains `DreamCo-Technologies/Dreamcobots`; these scripts create a separate extractable repository only when explicitly run by an authenticated owner. The standalone repository has not yet been created; repository creation and push have not been executed by CI or during PR review.

## Cross-repository dispatch readiness

Buddy remains the only orchestrator. The manifest at `.dreamco/capability.json` is intentionally `catalogued`, with `runtime_verified: false` and a pending integration contract. No repository-dispatch receiver or cross-repository token is enabled yet. The current package contains model architectures and local preparation/export components, but it does not yet provide the concrete, trained voice/image/video/music adapters required to produce a complete scene from a dispatch payload. A dispatch workflow must not return `scene.mp4` or a successful render receipt until those adapters, consent checks, rights checks, and end-to-end artifact verification exist. See `docs/CROSS_REPO_DISPATCH_READINESS.md` for the release gate.

## Data preparation

Put locally held, authorized media under:

```text
raw_media/
  voice/<speaker>/*.{wav,flac,mp3}
  music/<genre>/*.{wav,flac,mp3}
  videos/*.{mp4,mov,mkv,avi}
```

Each source needs a sibling `.rights.json` file (for example, `sample.wav.rights.json`) with `training_use_approved: true`, a non-empty `license`, and a non-empty `consent_record`. This is a local provenance assertion, not independent legal verification.

Voice sources also need a transcript. A source no longer than the default four-second clip can use `sample.txt`. Longer recordings must provide timestamp-aligned `sample.wav.segments.json` data, for example:

```json
{
  "segments": [
    {"start_seconds": 0.0, "end_seconds": 3.2, "text": "First aligned phrase"},
    {"start_seconds": 3.2, "end_seconds": 6.8, "text": "Second aligned phrase"}
  ]
}
```

The preparer refuses to duplicate one full-recording transcript across unrelated clips. Music files require a sibling `.txt` description or lyrics file; video files require a sibling `.txt` scene description. BPM is an estimate and remains unknown when the signal is insufficient. Brightness/energy tags are explicitly heuristic; this pipeline does not perform ASR or infer consent.

Then run from the canonical Dreamcobots root:

```bash
python -m media_studio.training.prepare_datasets --help
```

From the extracted standalone repository root, use:

```bash
python -m training.prepare_datasets --help
```

Preparation writes normalized 24 kHz audio, labeled music segments, video keyframes, and a provenance manifest. A prepared manifest is not a training approval or a training result.

## Training and checkpoints

Install the media extras and test dependencies in the repository's supported environment, then run the Stage 1 and Stage 2/3 commands documented in `docs/DATASETS_CHECKPOINTS_AND_EXPORT.md`. Checkpoints are loaded only when their SHA-256 matches a separately trusted digest and their keys, tensor shapes, and values pass validation. Do not place trust digests beside untrusted checkpoint files.

## Install and tests

```bash
python -m pip install -e '.[media]'
python -m pip install pytest
python -m pytest tests -q
```

MP4 export requires compatible local PyAV, H.264, and AAC codec support. If the encoders or read-back verification are unavailable, export fails rather than reporting a silent or partial file as a successful audiovisual render.

## Consent and security

- HMAC is integrity/authenticity protection, **not encryption at rest**.
- Protect the SQLite ledger, embedding files, keys, backups, and local device with OS-level access controls and encryption.
- A bearer invite token is not proof of a friend's legal identity; use an authenticated session and an explicit, informed consent action.
- Consent is revocable and project-scoped in this foundation. Do not infer consent from possession of media or from a requester-supplied flag.
- The unauthenticated webcam/microphone FastAPI server and public-network listener from the proposal are deliberately not included. They require authenticated accounts, CSRF/origin controls, private binding, upload limits, rate limits, and explicit consent UX before implementation.


## Voice Studio

The consent-gated Voice Studio service and offline MOSS-TTS-Nano ONNX adapter are documented in [docs/VOICE_STUDIO.md](docs/VOICE_STUDIO.md). Voice references are encrypted in the CAP-11 identity vault; model artifacts require immutable revisions, per-file SHA-256 inventory, a recorded license review, and independent model-registry attestation. CPU tests use a deterministic test double and do not certify neural output quality. A real model run remains integration-pending until the exact approved model package is installed and independently exercised.
