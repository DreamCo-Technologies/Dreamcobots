import hashlib
import json
import wave
from pathlib import Path

import pytest

from buddy.teaching.dual_teacher_studio import (
    ConsentError,
    DualTeacherEngine,
    MediaBackendError,
)


def write_test_wav(target):
    with wave.open(str(target), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(24000)
        audio.writeframes(b"\x00\x00" * 240)


def engine(tmp_path, **kwargs):
    return DualTeacherEngine(
        db_path=tmp_path / "vault.sqlite3",
        output_dir=tmp_path / "media",
        consent_key=b"x" * 32,
        **kwargs,
    )


def test_consent_requires_owner_authentication_and_is_signed(tmp_path):
    studio = engine(tmp_path)
    pending = studio.register_teacher_asset(
        "teacher", "student", "both", b"portrait-and-voice"
    )
    assert pending.status == "PENDING"
    with pytest.raises(ConsentError):
        studio.approve_consent(pending.consent_id, "teacher")
    assert studio.approve_consent(
        pending.consent_id, "teacher", owner_authenticated=True
    )
    assert studio.verify_likeness_permission("student", "teacher", "voice")
    assert studio.verify_likeness_permission("student", "teacher", "image")


def test_wrong_owner_cannot_approve_or_revoke(tmp_path):
    studio = engine(tmp_path)
    pending = studio.register_teacher_asset("teacher", "student", "voice", b"voice")
    assert not studio.approve_consent(
        pending.consent_id, "attacker", owner_authenticated=True
    )
    assert not studio.revoke_consent(
        pending.consent_id, "attacker", owner_authenticated=True
    )


def test_revocation_invalidates_permission(tmp_path):
    studio = engine(tmp_path)
    pending = studio.register_teacher_asset("teacher", "student", "voice", b"voice")
    studio.approve_consent(pending.consent_id, "teacher", owner_authenticated=True)
    assert studio.verify_likeness_permission("student", "teacher", "voice")
    assert studio.revoke_consent(
        pending.consent_id, "teacher", owner_authenticated=True
    )
    assert not studio.verify_likeness_permission("student", "teacher", "voice")


def test_media_is_never_stubbed_and_requires_backend(tmp_path):
    source_asset = tmp_path / "consented-reference.wav"
    write_test_wav(source_asset)
    studio = engine(tmp_path, asset_resolver=lambda _digest, _owner: source_asset)
    pending = studio.register_teacher_asset(
        "teacher", "student", "voice", source_asset.read_bytes()
    )
    studio.approve_consent(pending.consent_id, "teacher", owner_authenticated=True)
    with pytest.raises(MediaBackendError, match="no real voice"):
        studio.create_dual_lesson(
            topic="Testing",
            requester_id="student",
            teacher_owner_id="teacher",
            human_script="Lesson",
            human_hints=["Concept", "Edge case", "Skeleton"],
            model_training_prompt="Explain tests",
            model_target_completion="Use tests",
            verification_test_code="assert True",
            audience="human",
            use_voice=True,
        )


def test_real_backend_output_is_hashed_and_receipted(tmp_path):
    source_asset = tmp_path / "consented-reference.wav"
    write_test_wav(source_asset)

    def voice_backend(script, target, reference):
        assert reference == source_asset
        write_test_wav(target)
        return target

    studio = engine(
        tmp_path,
        voice_backend=voice_backend,
        asset_resolver=lambda _digest, _owner: source_asset,
    )
    pending = studio.register_teacher_asset(
        "teacher", "student", "voice", source_asset.read_bytes()
    )
    studio.approve_consent(pending.consent_id, "teacher", owner_authenticated=True)
    lesson = studio.create_dual_lesson(
        topic="Testing",
        requester_id="student",
        teacher_owner_id="teacher",
        human_script="Lesson",
        human_hints=["Concept", "Edge case", "Skeleton"],
        model_training_prompt="Explain tests",
        model_target_completion="Use tests",
        verification_test_code="assert True",
        audience="human",
        use_voice=True,
    )
    assert lesson.audio_output_path
    assert hashlib.sha256(Path(lesson.audio_output_path).read_bytes()).hexdigest()
    with studio._connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM media_receipts").fetchone()[0] == 1


def test_commercial_media_requires_explicit_commercial_rights(tmp_path):
    source_asset = tmp_path / "consented-reference.wav"
    write_test_wav(source_asset)

    def voice_backend(script, target, reference):
        assert reference == source_asset
        target.write_bytes(b"RIFF-real-test-fixture")
        return target

    studio = engine(
        tmp_path,
        voice_backend=voice_backend,
        asset_resolver=lambda _digest, _owner: source_asset,
    )
    pending = studio.register_teacher_asset(
        "teacher",
        "student",
        "voice",
        source_asset.read_bytes(),
        commercial_rights=False,
    )
    studio.approve_consent(pending.consent_id, "teacher", owner_authenticated=True)
    with pytest.raises(ConsentError, match="commercial rights"):
        studio.create_dual_lesson(
            topic="Commercial course",
            requester_id="student",
            teacher_owner_id="teacher",
            human_script="Lesson",
            human_hints=["Concept", "Edge case", "Skeleton"],
            model_training_prompt="",
            model_target_completion="",
            verification_test_code="",
            audience="human",
            use_voice=True,
            commercial_use=True,
        )


def test_model_lessons_export_as_jsonl_with_evidence(tmp_path):
    studio = engine(tmp_path)
    lesson = studio.create_dual_lesson(
        topic="Rust ownership",
        requester_id="student",
        teacher_owner_id="teacher",
        human_script="",
        human_hints=[],
        model_training_prompt="Explain borrowing",
        model_target_completion="Borrowing references data",
        verification_test_code="assert True",
        audience="ai_model",
        dataset_split="train",
        training_rights_confirmed=True,
        source_license="MIT",
        source_provenance="https://github.com/DreamCo-Technologies/Dreamcobots",
        privacy_reviewed=True,
    )
    output = tmp_path / "sft.jsonl"
    assert studio.export_sft_jsonl(output, split="train") == 1
    row = json.loads(output.read_text().strip())
    assert row["metadata"]["evidence_sha256"] == lesson.evidence_sha256
    assert row["metadata"]["split"] == "train"


def test_likeness_generation_rejects_source_asset_digest_mismatch(tmp_path):
    source_asset = tmp_path / "wrong-reference.wav"
    write_test_wav(source_asset)
    backend_called = False

    def voice_backend(script, target, reference):
        nonlocal backend_called
        backend_called = True
        write_test_wav(target)
        return target

    studio = engine(
        tmp_path,
        voice_backend=voice_backend,
        asset_resolver=lambda _digest, _owner: source_asset,
    )
    pending = studio.register_teacher_asset(
        "teacher", "student", "voice", b"the-consented-source"
    )
    studio.approve_consent(pending.consent_id, "teacher", owner_authenticated=True)
    with pytest.raises(ConsentError, match="digest does not match"):
        studio.create_dual_lesson(
            topic="Testing",
            requester_id="student",
            teacher_owner_id="teacher",
            human_script="Lesson",
            human_hints=["Concept", "Edge case", "Skeleton"],
            model_training_prompt="",
            model_target_completion="",
            verification_test_code="",
            audience="human",
            use_voice=True,
        )
    assert backend_called is False


def test_unlicensed_model_lessons_are_not_exported(tmp_path):
    studio = engine(tmp_path)
    studio.create_dual_lesson(
        topic="Unlicensed source",
        requester_id="student",
        teacher_owner_id="teacher",
        human_script="",
        human_hints=[],
        model_training_prompt="Explain ownership",
        model_target_completion="Ownership controls resource lifetimes",
        verification_test_code="assert True",
        audience="ai_model",
    )
    output = tmp_path / "sft.jsonl"
    assert studio.export_sft_jsonl(output, split="train") == 0
    assert output.read_text(encoding="utf-8") == ""


def test_cc_by_training_data_requires_attribution(tmp_path):
    studio = engine(tmp_path)
    with pytest.raises(ValueError, match="attribution notice"):
        studio.create_dual_lesson(
            topic="Attribution",
            requester_id="student",
            teacher_owner_id="teacher",
            human_script="",
            human_hints=[],
            model_training_prompt="Explain attribution",
            model_target_completion="Credit the source",
            verification_test_code="assert True",
            audience="ai_model",
            dataset_split="train",
            training_rights_confirmed=True,
            source_license="CC-BY-4.0",
            source_provenance="https://example.org/source",
            privacy_reviewed=True,
        )


def test_file_consent_is_bound_to_exact_source_digest(tmp_path):
    source = tmp_path / "teacher.wav"
    write_test_wav(source)
    studio = engine(tmp_path)
    record = studio.register_teacher_asset_file("teacher", "student", "voice", source)
    assert record.asset_sha256 == hashlib.sha256(source.read_bytes()).hexdigest()
