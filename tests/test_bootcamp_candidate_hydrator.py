"""Candidate authorship tests, not evidence of model learning."""

import json
from dataclasses import replace

import pytest

from buddy.learning.bootcamp_candidate_hydrator import (
    MAPPINGS,
    build_manifest,
    candidate,
    task,
)
from buddy.learning.bootcamp_readiness import (
    Exercise,
    classify,
    digest,
    evaluate_integer,
    key,
)
from buddy.learning.course_track_registry import load_course_lessons


def test_actual_catalog_mapping_is_bounded_and_never_promotes():
    rows = list(load_course_lessons())
    report = build_manifest(rows, limit=3)
    assert report["mapped_candidate_count"] == len(MAPPINGS)
    assert (
        report["metadata_records"]
        == report["mapped_candidate_count"] + report["unmapped_metadata_count"]
    )
    assert report["batch_count"] == report["next_offset"] == 3
    assert report["promoted_count"] == 0
    assert not report["training_started"]
    by_key = {key(row): row for row in rows}
    all_candidates = build_manifest(rows, limit=50)["candidates"]
    assert len({c["exercise"]["prompt"] for c in all_candidates}) == len(MAPPINGS)
    for c in all_candidates:
        ex = Exercise(**c["exercise"])
        source = c["source_document"].encode()
        assert digest(source) == ex.source_sha256
        assert ex.fingerprint() == c["exercise_sha256"]
        assert json.loads(source)["expected_integer"] == ex.expected_integer
        assert evaluate_integer(ex, str(ex.expected_integer))
        assert not evaluate_integer(ex, str(ex.expected_integer + 1))
        assert not evaluate_integer(ex, "true")
        assert not evaluate_integer(ex, json.dumps(str(ex.expected_integer)))
        assert c["rights_status"] == "review_required"
        assert not c["approved"]
        assert (
            classify(by_key[ex.lesson_key], ex, source, lambda *_: True)
            == "catalog_not_study_eligible"
        )
    second = build_manifest(rows, limit=3, offset=3)
    assert not {c["exercise"]["lesson_key"] for c in report["candidates"]} & {
        c["exercise"]["lesson_key"] for c in second["candidates"]
    }
    assert report == build_manifest(rows, limit=3)


@pytest.mark.parametrize(
    ("template", "answer"),
    [
        ("fifo", 107),
        ("lifo", 107),
        ("sort", 105),
        ("priority", 102),
        ("binary-search", 0),
        ("json-object", 207),
        ("month-days", 29),
        ("hash-bucket", 3),
        ("tree-height", 3),
        ("tree-lookup", 105),
    ],
)
def test_original_template_known_answers(template, answer):
    assert task(template, 0)[1] == answer


def test_unmapped_and_invalid_inputs_fail_closed():
    rows = list(load_course_lessons())
    mapped = next(r for r in rows if r.lesson_id in MAPPINGS)
    for invalid in (
        replace(mapped, track_id="other"),
        replace(mapped, lesson_id="unknown"),
        replace(mapped, source_video_id="other"),
        replace(mapped, content_status="authored"),
    ):
        with pytest.raises(ValueError):
            candidate(invalid)
    for limit in (0, -1, 51, True):
        with pytest.raises(ValueError):
            build_manifest(rows, limit=limit)
    with pytest.raises(ValueError):
        build_manifest([mapped, mapped])
    with pytest.raises(ValueError):
        build_manifest(rows, offset=-1)
