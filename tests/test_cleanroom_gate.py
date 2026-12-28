"""Regression tests for DreamCo's clean-room similarity gate."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "stages/02_clean_room_synth/clean_room.py"
SPEC = importlib.util.spec_from_file_location("dreamco_clean_room_tested", MODULE_PATH)
clean_room = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(clean_room)


def valid_guide():
    return {
        "guide_id": "dreamco-test-001",
        "title": "Original synthetic data lesson",
        "learning_objectives": ["Explain a made-up data pipeline"],
        "lesson": "A fictional workshop teaches a novel sequence of steps.",
        "practice_lab": "Build a toy pipeline with generated sample records.",
        "assessment": "Diagnose a fictional pipeline failure.",
        "safety_notes": ["Use synthetic data only."],
    }


def test_missing_reference_corpus_fails_closed():
    result = clean_room.clean_room_gate(valid_guide(), [])
    assert result["accepted"] is False
    assert "missing_reference_corpus" in result["validation_errors"]


def test_empty_reference_entry_fails_closed():
    result = clean_room.clean_room_gate(valid_guide(), ["   "])
    assert result["accepted"] is False
    assert "invalid_reference_corpus" in result["validation_errors"]


def test_identical_reference_is_rejected():
    guide = valid_guide()
    candidate = " ".join(
        str(value) for value in guide.values() if isinstance(value, (str, list))
    )
    result = clean_room.clean_room_gate(guide, [candidate], threshold=0.18)
    assert result["accepted"] is False
    assert result["max_ngram_jaccard"] >= 0.18


def test_distinct_reference_can_pass_heuristic_but_requires_human_review():
    result = clean_room.clean_room_gate(
        valid_guide(),
        ["Astronomy notes discuss stellar spectra and orbital mechanics."],
    )
    assert result["accepted"] is True
    assert result["requires_human_rights_review"] is True
    assert "not proof" in result["warning"]


def test_invalid_threshold_fails_closed():
    result = clean_room.clean_room_gate(valid_guide(), ["A sufficiently long unrelated reference corpus."], threshold=1.5)
    assert result["accepted"] is False
    assert "invalid_similarity_threshold" in result["validation_errors"]
