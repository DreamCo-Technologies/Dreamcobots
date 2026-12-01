# Media Studio datasets, checkpoints, and audiovisual export

## Dataset preparation

Install the media dependencies and run from the repository root:

    python -m pip install -e "./media_studio[media]"
    python media_studio/training/prepare_datasets.py --raw-root raw_media --out-root data

Expected inputs are raw_media/voice/<speaker_id>, raw_media/music/<genre>, and raw_media/videos. Every source needs a sibling rights sidecar named <filename>.<extension>.rights.json containing training_use_approved=true, a non-empty license, and a consent_record reference. Voice also requires a matching .txt transcript; music requires a .txt lyrics or description file; video requires a .txt scene description.

The preparer normalizes audio to mono/24 kHz, slices non-silent voice and fixed-length music clips, estimates BPM and spectral tags, and extracts video keyframes. It does not treat public availability as training permission. Embedded video audio is not silently promoted into voice training data; extract and review it separately with its own rights and consent record.

Generated metadata retains the source SHA-256, rights record, and transformation details. The dataset manifest status is prepared_not_training_approved. Counts are not training authorization.

## Checkpoint loading

Use core.checkpoint_loader.load_verified_checkpoint(module, path, expected_sha256). The expected hash must come from a separately reviewed manifest or trusted handoff. Loading is weights-only, strict about parameter names and tensor shapes, and rejects non-finite tensors. A hash stored only inside a checkpoint is not a trust anchor.

## MP4 export

core.media_assembler.NativeMediaAssembler writes video and audio streams into one MP4 through torchvision's PyAV/FFmpeg backend. H.264/AAC support depends on the local PyAV/FFmpeg build. The exporter reads the output back and requires both streams. If encoding is unavailable, it raises and removes the partial output rather than returning a silent MP4 as success.

## Readiness boundary

Dataset preparation does not train a model. Stage 2/3 training and the full Studio server/render orchestration remain separate work until model classes, rights/consent integration, checkpoint manifests, and runtime adapters are aligned across the existing package and Stage 08 director. Never report production rendering or trained-checkpoint verification without an actual run, exact checkpoint hash, holdout evaluation, and rights/consent evidence.
