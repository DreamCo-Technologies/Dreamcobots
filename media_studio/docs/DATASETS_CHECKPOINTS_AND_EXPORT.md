# Media Studio datasets, checkpoints, and audiovisual export

## Dataset preparation

Install the media dependencies and run from the repository root:

    python -m pip install -e "./media_studio[media]"
    python media_studio/training/prepare_datasets.py --raw-root raw_media --out-root data

Expected inputs are raw_media/voice/<speaker_id>, raw_media/music/<genre>, and raw_media/videos. Every source needs a sibling rights sidecar named <filename>.<extension>.rights.json containing training_use_approved=true, a non-empty license, and a consent_record reference. Voice also requires a matching .txt transcript, which is copied beside each prepared WAV for the Stage 1 trainer; music requires a .txt lyrics or description file; video requires a .txt scene description.

The preparer normalizes audio to mono/24 kHz, slices non-silent voice and fixed-length music clips, estimates BPM and spectral tags, and extracts video keyframes through PyAV. It does not treat public availability as training permission. Embedded video audio is not silently promoted into voice training data; extract and review it separately with its own rights and consent record.

Generated metadata retains the source SHA-256, rights record, and transformation details. The dataset manifest status is prepared_not_training_approved. Counts are not training authorization.

## Stage 1 training

After preparing the dataset and confirming at least two distinct speaker folders with reviewed transcripts, run:

    python media_studio/training/train_stage1.py --audio-dir data/train_audio --checkpoint-dir checkpoints/stage1 --epochs 10 --batch-size 8

Stage 1 refuses to train on missing transcripts or fewer than two speakers. Its acoustic/speaker checkpoint is research-only until independently evaluated.

## Stage 2/3 training

Device selection prefers CUDA, then Apple Metal Performance Shaders (MPS) when available, then CPU. Use the --cpu flag to force CPU. MPS operator coverage varies by PyTorch/torchaudio version; validate a small run on the target Mac before starting a long training job.

After a separate dataset review has approved the generated manifest and each source's training rights, run:

    python media_studio/training/train_visual_music.py --image-dir data/train_images --music-dir data/train_music --checkpoint-dir checkpoints/stage2_3 --epochs 10 --batch-size 2

This trainer requires real image keyframes, music segments, and at least eight ordered video keyframes from the same rights-approved source. It trains the image VAE/DiT, video DiT, lip-sync reconstruction network, and mel/F0 music model. The current compact music model predicts mel-space/F0 tensors only; it is not a waveform synthesizer or finished song generator. The trainer uses neutral identity conditioning until a separately trained and verified face-identity model is available. Its face reconstruction loss is not a temporally aligned mouth-motion target, so it must not be described as verified lip-sync. The saved checkpoint is labelled research-only and its generated hash manifest is UNATTESTED; it is not production evidence.

## Automatic model checkpoint loading

Use `core.model_runtime.MediaStudioModelRuntime` with checkpoint paths and SHA-256 values copied from a separately reviewed/trusted handoff. It loads Stage 1 speaker/acoustic weights and all five Stage 2/3 model components, verifies each checkpoint's exact bytes, and reports per-component status. `reload_checkpoints()` re-runs the same verification. The current trainers emit manifests marked `UNATTESTED_CHECKPOINT_HASH`; do not treat those manifests alone as production approval.

The runtime intentionally reports face identity conditioning and final waveform generation as unavailable: the current trainers do not train a face encoder or HiFi vocoder. The music model predicts mel/F0 features, not a playable music waveform.

## Checkpoint loading

Use core.checkpoint_loader.load_verified_checkpoint(module, path, expected_sha256). The expected hash must come from a separately reviewed manifest or trusted handoff. Loading is weights-only, strict about parameter names and tensor shapes, and rejects non-finite tensors. A hash stored only inside a checkpoint is not a trust anchor.

## MP4 export

core.media_assembler.NativeMediaAssembler writes video and audio streams into one MP4 through PyAV's local FFmpeg bindings. H.264/AAC support depends on the local PyAV/FFmpeg build. The exporter reads the output back and requires both streams. If encoding is unavailable, it raises and removes the partial output rather than returning a silent MP4 as success.

## Readiness boundary

Dataset preparation does not train a model. The Stage 2/3 trainer is a research baseline, not production certification or proof of motion/music quality. Stage 2/3 training and the full Studio server/render orchestration remain separate work until model classes, rights/consent integration, checkpoint manifests, and runtime adapters are aligned across the existing package and Stage 08 director. Never report production rendering or trained-checkpoint verification without an actual run, exact checkpoint hash, holdout evaluation, and rights/consent evidence.
