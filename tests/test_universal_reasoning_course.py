"""Structural and data-integrity tests for DREAMCO-RSN-201."""

import json
from pathlib import Path

from bootcamp.courses.buddy_universal_reasoning_course import (
    TACTICS,
    build_course,
    validate_generated_files,
    validate_taxonomy,
)


def test_taxonomy_has_all_24_unique_tactics_and_seven_families():
    validate_taxonomy()
    assert len(TACTICS) == 24
    assert len({t.module_id for t in TACTICS}) == 24
    assert len({t.family for t in TACTICS}) == 7


def test_budgets_and_tiers_are_valid():
    assert TACTICS[0].module_id == "RSN-01"
    assert TACTICS[0].target_tier == "45m"
    assert TACTICS[0].rationale_token_budget == 0
    assert all(t.target_tier in {"45m", "350m", "1b"} for t in TACTICS)
    assert all(t.rationale_token_budget >= 0 for t in TACTICS)


def test_builds_48_sft_examples_and_24_quarantined_grpo_candidates(tmp_path: Path):
    curriculum, sft, grpo = (
        tmp_path / "course.json",
        tmp_path / "sft.jsonl",
        tmp_path / "grpo.jsonl",
    )
    summary = build_course(curriculum, sft, grpo)
    assert summary["tactics"] == 24
    assert summary["sft_examples"] == 48
    assert summary["grpo_candidates"] == 24
    assert summary["training_eligible"] is False
    assert len(summary["manifest_sha256"]) == 64
    assert validate_generated_files(curriculum, sft, grpo)["all_quarantined"] is True


def test_manifest_hash_is_deterministic_except_generation_timestamp(tmp_path: Path):
    c1, s1, g1 = tmp_path / "c1.json", tmp_path / "s1.jsonl", tmp_path / "g1.jsonl"
    c2, s2, g2 = tmp_path / "c2.json", tmp_path / "s2.jsonl", tmp_path / "g2.jsonl"
    a, b = build_course(c1, s1, g1), build_course(c2, s2, g2)
    assert a["manifest_sha256"] == b["manifest_sha256"]
    assert s1.read_bytes() == s2.read_bytes()
    assert g1.read_bytes() == g2.read_bytes()


def test_grpo_candidate_schema_uses_foundry_test_suite_not_test_code(tmp_path: Path):
    c, s, g = tmp_path / "c.json", tmp_path / "s.jsonl", tmp_path / "g.jsonl"
    build_course(c, s, g)
    rows = [json.loads(line) for line in g.read_text().splitlines()]
    assert all("test_suite" in row and "test_code" not in row for row in rows)
    assert all(
        row["status"] == "candidate_requires_owner_authored_test_suite" for row in rows
    )
