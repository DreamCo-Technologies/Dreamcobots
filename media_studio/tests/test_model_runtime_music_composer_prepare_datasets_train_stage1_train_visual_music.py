"""Changed-source evidence aliases for the media training/runtime modules.

The underlying tests live in test_dataset_checkpoint_media.py. These explicit wrappers
make the module-to-test relationship discoverable by DreamCo's changed-test audit.
"""
from .test_dataset_checkpoint_media import (
    test_dataset_requires_rights_and_transcript,
    test_model_runtime_loads_only_hash_verified_component_sets,
    test_music_composer_contract_shapes,
    test_stage1_trainer_rejects_audio_without_rights_provenance,
    test_stage2_3_dataset_requires_real_ordered_video_clips_and_music,
)


def test_prepare_datasets_rights_and_transcript_evidence(tmp_path):
    test_dataset_requires_rights_and_transcript(tmp_path)


def test_model_runtime_hash_verified_reload_evidence(tmp_path):
    test_model_runtime_loads_only_hash_verified_component_sets(tmp_path)


def test_music_composer_shape_evidence():
    test_music_composer_contract_shapes()


def test_train_stage1_rights_provenance_evidence(tmp_path):
    test_stage1_trainer_rejects_audio_without_rights_provenance(tmp_path)


def test_train_visual_music_real_video_and_music_evidence(tmp_path):
    test_stage2_3_dataset_requires_real_ordered_video_clips_and_music(tmp_path)
