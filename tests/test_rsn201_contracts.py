"""Negative and completeness tests for DREAMCO-RSN-201 curriculum contracts."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from bootcamp.courses.buddy_universal_reasoning_course import (
    TACTICS,
    build_course,
    validate_generated_files,
    validate_taxonomy,
)


def test_every_tactic_has_an_executable_lab_contract():
    assert len(TACTICS) == 24
    for tactic in TACTICS:
        assert tactic.module_id
        assert tactic.family
        assert tactic.selection_rule.strip()
        assert tactic.procedure
        assert all(step.strip() for step in tactic.procedure)
        assert tactic.lab_prompt.strip()
        assert tactic.verification.strip()


def test_only_zero_rationale_reflex_has_zero_budget():
    zero_budget = [t for t in TACTICS if t.rationale_token_budget == 0]
    assert [t.module_id for t in zero_budget] == ["RSN-01"]
    assert all(t.deterministic_zero_rationale for t in zero_budget)
    assert all(
        t.deterministic_zero_rationale == (t.rationale_token_budget == 0)
        for t in TACTICS
    )


def test_taxonomy_rejects_duplicate_or_missing_ids():
    broken = (replace(TACTICS[0], module_id="RSN-02"),) + TACTICS[1:]
    with pytest.raises(ValueError, match="each RSN-01 through RSN-24"):
        validate_taxonomy(broken)


def test_taxonomy_rejects_unsupported_tier_and_negative_budget():
    with pytest.raises(ValueError, match="unsupported model tier"):
        validate_taxonomy((replace(TACTICS[0], target_tier="9b"),) + TACTICS[1:])
    with pytest.raises(ValueError, match="cannot be negative"):
        validate_taxonomy((replace(TACTICS[0], rationale_token_budget=-1),) + TACTICS[1:])


def test_taxonomy_rejects_duplicate_names():
    broken = TACTICS[:1] + (replace(TACTICS[1], name=TACTICS[0].name),) + TACTICS[2:]
    with pytest.raises(ValueError, match="names must be unique"):
        validate_taxonomy(broken)


def test_generated_rows_cannot_be_promoted_by_editing_a_flag(tmp_path: Path):
    curriculum, sft, grpo = (
        tmp_path / "course.json",
        tmp_path / "sft.jsonl",
        tmp_path / "grpo.jsonl",
    )
    build_course(curriculum, sft, grpo)
    rows = [json.loads(line) for line in sft.read_text(encoding="utf-8").splitlines()]
    rows[0]["eligible_for_training"] = True
    sft.write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="remain quarantined"):
        validate_generated_files(curriculum, sft, grpo)


def test_generated_sft_rejects_holdout_prompt_leakage(tmp_path: Path):
    curriculum, sft, grpo = (
        tmp_path / "course.json",
        tmp_path / "sft.jsonl",
        tmp_path / "grpo.jsonl",
    )
    build_course(curriculum, sft, grpo)
    rows = [json.loads(line) for line in sft.read_text(encoding="utf-8").splitlines()]
    rows[0]["prompt"] = "Use the private holdout answer key."
    sft.write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="holdout material"):
        validate_generated_files(curriculum, sft, grpo)


def test_generated_grpo_rows_retain_foundry_schema_and_quarantine(tmp_path: Path):
    curriculum, sft, grpo = (
        tmp_path / "course.json",
        tmp_path / "sft.jsonl",
        tmp_path / "grpo.jsonl",
    )
    build_course(curriculum, sft, grpo)
    rows = [json.loads(line) for line in grpo.read_text(encoding="utf-8").splitlines()]
    assert {row["module_id"] for row in rows} == {t.module_id for t in TACTICS}
    assert all(row["task_id"].startswith("dreamco-rsn-201-") for row in rows)
    assert all(row["test_suite"].strip() for row in rows)
    assert all(row["eligible_for_training"] is False for row in rows)
    assert all(
        row["status"] == "candidate_requires_owner_authored_test_suite"
        for row in rows
    )
