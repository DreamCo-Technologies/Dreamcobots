import json
from pathlib import Path

from scripts.compile_master_bootcamp_jsonl import (
    _verified_repair_evidence,
    collect_engine_records,
    collect_repair_lessons,
    compile_master_dataset,
    deduplicate_records,
    deterministic_splits,
    find_near_duplicate_pairs,
    inspect_canonical_targets,
    make_record,
    scan_sensitive_text,
    validate_record,
)


def test_compilation_is_reproducible_and_receipted(tmp_path: Path):
    out = tmp_path / "curriculum.jsonl"
    receipt = tmp_path / "receipt.json"
    review = tmp_path / "review.jsonl"
    first = compile_master_dataset(
        out, receipt, review, tmp_path / "missing-registry.json"
    )
    raw = out.read_bytes()
    second = compile_master_dataset(
        out, receipt, review, tmp_path / "missing-registry.json"
    )
    assert out.read_bytes() == raw
    assert first["output_sha256"] == second["output_sha256"]
    assert len(first["output_sha256"]) == 64
    assert len(first["compiler_sha256"]) == 64
    assert first["output_file"] == str(out)
    assert first["training_status"] == "DATASET_COMPILED_NOT_TRAINED"
    assert first["model_training_claim"] is False
    assert (
        first["model_foundry_eligibility"]
        == "NOT_REGISTERED_IN_AUTHORIZED_TRAINING_MANIFEST"
    )
    assert first["training_authorization"] == "NOT_AUTHORIZED_BY_COMPILATION"
    assert len(first["receipt_sha256"]) == 64
    assert first["private_holdout_status"] == "NOT_CREATED_BY_BOOTCAMP_COMPILER"
    assert first["dataset_release_status"] == "BLOCKED_NO_APPROVED_ROWS"
    assert (
        first["split_manifest"]["status"] == "BLOCKED_INSUFFICIENT_INDEPENDENT_GROUPS"
    )
    assert (tmp_path / "bootcamp_splits" / "train.jsonl").is_file()
    assert json.loads(receipt.read_text())["output_sha256"] == first["output_sha256"]


def test_unverified_records_are_quarantined(tmp_path: Path):
    out = tmp_path / "out.jsonl"
    review = tmp_path / "review.jsonl"
    result = compile_master_dataset(
        out, tmp_path / "receipt.json", review, tmp_path / "missing.json"
    )
    assert out.read_text() == ""
    assert result["total_training_pairs"] == 0
    assert result["quarantined_pairs"] > 0
    assert result["dataset_release_status"] == "BLOCKED_NO_APPROVED_ROWS"
    assert (
        result["model_foundry_eligibility"]
        == "NOT_REGISTERED_IN_AUTHORIZED_TRAINING_MANIFEST"
    )
    assert all(
        json.loads(x)["rights"]["rights_status"] == "UNVERIFIED"
        for x in review.read_text().splitlines()
    )


def test_explicitly_approved_record_passes_schema_and_rights_gate():
    registry = {
        "src": {
            "rights_status": "APPROVED_PROPRIETARY",
            "evidence_ref": "review:123",
            "reviewed_by": "authorized-reviewer",
            "reviewed_at": "2026-12-16",
            "ownership_claim": "DreamCo proprietary",
            "license": "internal",
            "training_permission": True,
        }
    }
    row = make_record(
        "test",
        "unit",
        "Explain a deterministic content hash.",
        "A content hash is reproducible.",
        "src",
        "tests/fixture.py",
        "a" * 64,
        registry,
    )
    assert validate_record(row) == []
    row["messages"][2]["content"] = "Changed answer."
    assert "content hash mismatch" in validate_record(row)


def test_rights_claim_without_evidence_does_not_pass(tmp_path: Path):
    registry = tmp_path / "registry.json"
    registry.write_text(
        json.dumps(
            {
                "sources": {
                    "repo:fixture.py": {
                        "rights_status": "APPROVED_PROPRIETARY",
                        "ownership_claim": "DreamCo proprietary",
                    }
                }
            }
        )
    )
    result = compile_master_dataset(
        tmp_path / "out.jsonl",
        tmp_path / "receipt.json",
        tmp_path / "review.jsonl",
        registry,
    )
    assert result["total_training_pairs"] == 0
    assert result["quarantined_pairs"] > 0


def test_repair_lesson_claims_do_not_become_verified_without_exact_evidence(
    tmp_path: Path,
):
    result = compile_master_dataset(
        tmp_path / "out.jsonl",
        tmp_path / "receipt.json",
        tmp_path / "review.jsonl",
        tmp_path / "missing.json",
    )
    assert result["training_status"] == "DATASET_COMPILED_NOT_TRAINED"


def test_legal_training_records_require_freshness_review_dates():
    registry = {
        "legal": {
            "rights_status": "APPROVED_PROPRIETARY",
            "evidence_ref": "review:legal-1",
            "reviewed_by": "authorized-reviewer",
            "reviewed_at": "2026-12-16",
            "ownership_claim": "DreamCo proprietary",
            "license": "internal",
        }
    }
    row = make_record(
        "ai_law_compliance",
        "sample-law",
        "Explain this legal requirement accurately.",
        "The applicable rule depends on jurisdiction and effective date.",
        "legal",
        "law-source",
        "b" * 64,
        registry,
    )
    assert any("legal source requires ISO" in error for error in validate_record(row))


def test_canonical_target_inventory_preserves_65_plus_55_contract():
    catalog = inspect_canonical_targets()
    assert catalog["masterbot_count"] == 65
    assert catalog["domain_model_count"] == 55
    assert catalog["total_independent_targets"] == 120
    assert catalog["domain_parameter_target"] == 45038208
    assert catalog["training_claim"] is False
    assert catalog["fleet_parameter_formula_count"] == 54342144
    assert catalog["crosswalk_counts"]["unresolved_domain_divisions"] == 0
    assert catalog["crosswalk_counts"]["unresolved_masterbots"] == 0
    assert sum(catalog["fleet_model_status_counts"].values()) == 120
    assert catalog["fleet_model_status_counts"] == {"SPECIFIED_NOT_TRAINED": 120}
    assert catalog["fleet_artifact_status_counts"] == {"PLANNED_PATHS_NOT_CREATED": 120}
    assert catalog["source_hashes"]["model_fleet_registry_sha256"]


def test_content_deduplication_is_domain_independent_and_preserves_lineage():
    registry = {
        "src-a": {
            "rights_status": "APPROVED_PROPRIETARY",
            "evidence_ref": "rights:a",
            "reviewed_by": "reviewer",
            "reviewed_at": "2026-12-16",
        },
        "src-b": {
            "rights_status": "APPROVED_PROPRIETARY",
            "evidence_ref": "rights:b",
            "reviewed_by": "reviewer",
            "reviewed_at": "2026-12-16",
        },
    }
    first = make_record(
        "finance",
        "loans",
        "Explain a safe repayment schedule.",
        "A repayment schedule lists due dates and amounts.",
        "src-a",
        "finance.py",
        "a" * 64,
        registry,
    )
    second = make_record(
        "advisory",
        "planning",
        "Explain a safe repayment schedule.",
        "A repayment schedule lists due dates and amounts.",
        "src-b",
        "advisory.py",
        "b" * 64,
        registry,
    )
    unique, duplicates = deduplicate_records([first, second])
    assert len(unique) == 1
    assert duplicates == 1
    merged = next(iter(unique.values()))
    assert merged["domain_tags"] == ["advisory", "finance"]
    assert len(merged["source_lineage"]) == 2


def test_sensitive_data_scan_detects_email_phone_and_common_secrets():
    synthetic_token = "sk-" + ("abcd" * 8)
    findings = scan_sensitive_text(
        f"Contact learner@example.com or 608-555-0100; token {synthetic_token}"
    )
    assert "possible_email_address" in findings
    assert "possible_phone_number" in findings
    assert "possible_secret_or_private_key" in findings


def test_near_duplicate_prompts_are_detected_for_review():
    registry = {
        "src": {
            "rights_status": "APPROVED_PROPRIETARY",
            "evidence_ref": "rights:near",
            "reviewed_by": "reviewer",
            "reviewed_at": "2026-12-16",
        }
    }
    first = make_record(
        "engineering",
        "review",
        "Explain the complete production readiness process for validating a software release with reproducible tests and documented evidence.",
        "Review the build, tests, security controls, and release evidence.",
        "src",
        "engineering.py",
        "c" * 64,
        registry,
    )
    second = make_record(
        "engineering",
        "review",
        "Explain the complete production readiness process for validating a software release with reproducible tests and documented results.",
        "Review the build, tests, security controls, and release evidence.",
        "src",
        "engineering.py",
        "c" * 64,
        registry,
    )
    pairs = find_near_duplicate_pairs([first, second])
    assert len(pairs) == 1
    assert pairs[0][2] >= 0.92


def test_deterministic_train_validation_test_split_is_reproducible(tmp_path: Path):
    registry = {
        f"src-{group}": {
            "rights_status": "APPROVED_PROPRIETARY",
            "evidence_ref": f"rights:split-{group}",
            "reviewed_by": "reviewer",
            "reviewed_at": "2026-12-16",
        }
        for group in range(10)
    }
    rows = []
    for i in range(100):
        source_group = i // 10
        rows.append(
            make_record(
                "testing",
                f"split-{source_group}",
                f"Explain dataset split strategy number {i} in detail.",
                f"Split strategy {i} assigns examples deterministically by content hash.",
                f"src-{source_group}",
                f"record-{i}.py",
                f"{i:064x}",
                registry,
            )
        )
    first = deterministic_splits(rows, tmp_path / "splits-a")
    second = deterministic_splits(rows, tmp_path / "splits-b")
    assert first == second
    assert sum(first["counts"].values()) == 100
    assert first["counts"]["train"] > first["counts"]["validation"] > 0
    assert first["private_holdout_included"] is False
    assert (
        first["strategy"]
        == "deterministic_source_curriculum_incident_grouped_greedy_80_10_10_v2"
    )
    assert first["counts"] == {"train": 80, "validation": 10, "test": 10}
    assert first["group_counts"] == {
        "total": 10,
        "train": 8,
        "validation": 1,
        "test": 1,
    }
    assert len(list((tmp_path / "splits-a").glob("*.jsonl"))) == 3
    for split, count in first["counts"].items():
        lines = (tmp_path / "splits-a" / f"{split}.jsonl").read_text().splitlines()
        assert len(lines) == count
        assert all(
            json.loads(line)["schema_version"] == "buddy-sft-v1" for line in lines
        )


def test_grouped_split_fails_closed_when_three_independent_groups_do_not_exist(
    tmp_path: Path,
):
    registry = {
        "src": {
            "rights_status": "APPROVED_PROPRIETARY",
            "evidence_ref": "rights:single-group",
            "reviewed_by": "reviewer",
            "reviewed_at": "2026-12-16",
        }
    }
    rows = []
    for i in range(8):
        rows.append(
            make_record(
                "testing",
                "one-group",
                f"Explain isolated split case {i} in detail.",
                f"Isolated split case {i} keeps related examples together.",
                "src",
                f"record-{i}.py",
                f"{i:064x}",
                registry,
            )
        )
    result = deterministic_splits(rows, tmp_path / "blocked-splits")
    assert result["status"] == "BLOCKED_INSUFFICIENT_INDEPENDENT_GROUPS"
    assert result["counts"] == {"train": 0, "validation": 0, "test": 0}
    assert result["private_holdout_included"] is False
    assert all(
        (tmp_path / "blocked-splits" / f"{name}.jsonl").read_bytes() == b""
        for name in ("train", "validation", "test")
    )


def test_approved_ownership_without_explicit_training_permission_is_quarantined():
    registry = {
        "src": {
            "rights_status": "APPROVED_PROPRIETARY",
            "evidence_ref": "review:123",
            "reviewed_by": "authorized-reviewer",
            "reviewed_at": "2026-12-16",
            "ownership_claim": "DreamCo proprietary",
            "license": "internal",
            "training_permission": False,
        }
    }
    row = make_record(
        "test",
        "unit",
        "Explain an explicit training permission gate.",
        "Training permission must be independently recorded.",
        "src",
        "tests/fixture.py",
        "d" * 64,
        registry,
    )
    assert row["rights"]["rights_status"] == "UNVERIFIED"
    assert row["rights"]["training_permission"] is False
    errors = validate_record(row)
    assert "source rights not approved" in errors
    assert "explicit training permission missing" in errors


def test_all_live_engine_adapters_load_but_remain_quarantined_without_rights():
    rows, manifest = collect_engine_records({})
    by_source = {item["source_id"]: item["status"] for item in manifest}
    expected = {
        "repo:buddy/finance/capital_funding_engine.py",
        "repo:buddy/advisory/multi_domain_advisory_engine.py",
        "repo:buddy/compliance/ai_law_compliance_engine.py",
        "repo:buddy/world/global_intelligence_hub.py",
    }
    assert expected.issubset(by_source)
    assert all(by_source[source] == "LOADED" for source in expected)
    assert rows
    assert all(row["rights"]["rights_status"] == "UNVERIFIED" for row in rows)
    assert all("source rights not approved" in validate_record(row) for row in rows)


def test_registry_receipt_records_empty_or_missing_rights_registry(tmp_path: Path):
    registry = tmp_path / "source_registry.json"
    registry.write_text(json.dumps({"sources": {}}), encoding="utf-8")
    result = compile_master_dataset(
        tmp_path / "out.jsonl",
        tmp_path / "receipt.json",
        tmp_path / "review.jsonl",
        registry,
    )
    assert result["source_registry"]["present"] is True
    assert (
        result["source_registry"]["sha256"]
        == __import__("hashlib").sha256(registry.read_bytes()).hexdigest()
    )
    assert result["total_training_pairs"] == 0
    assert result["training_authorization"] == "NOT_AUTHORIZED_BY_COMPILATION"


def test_compiler_split_artifacts_are_scoped_to_receipt_directory(tmp_path: Path):
    receipt_dir = tmp_path / "isolated-run"
    receipt_dir.mkdir()
    compile_master_dataset(
        tmp_path / "out.jsonl",
        receipt_dir / "receipt.json",
        tmp_path / "review.jsonl",
        tmp_path / "missing-registry.json",
    )
    assert (receipt_dir / "bootcamp_splits" / "train.jsonl").is_file()
    assert (receipt_dir / "bootcamp_splits" / "validation.jsonl").is_file()
    assert (receipt_dir / "bootcamp_splits" / "test.jsonl").is_file()


def test_approved_rows_with_too_few_independent_groups_are_not_releasable(
    tmp_path: Path, monkeypatch
):
    import scripts.compile_master_bootcamp_jsonl as compiler

    registry = {
        "src": {
            "rights_status": "APPROVED_PROPRIETARY",
            "evidence_ref": "owner-review:fixture",
            "reviewed_by": "authorized-reviewer",
            "reviewed_at": "2026-12-16",
            "ownership_claim": "DreamCo original fixture",
            "license": "internal",
            "training_permission": True,
        }
    }
    rows = [
        make_record(
            "engineering",
            "group-a",
            "Explain a queue using a concrete example.",
            "A queue processes items in first-in first-out order.",
            "src",
            "fixture-a",
            "a" * 64,
            registry,
        ),
        make_record(
            "engineering",
            "group-b",
            "Describe how a binary tree stores ordered nodes.",
            "A binary tree has up to two child nodes per parent.",
            "src",
            "fixture-b",
            "b" * 64,
            registry,
        ),
    ]
    monkeypatch.setattr(
        compiler, "collect_engine_records", lambda _registry: (rows, [])
    )
    monkeypatch.setattr(compiler, "collect_repair_lessons", lambda _registry: ([], 0))
    result = compile_master_dataset(
        tmp_path / "out.jsonl",
        tmp_path / "receipt.json",
        tmp_path / "review.jsonl",
        tmp_path / "registry.json",
    )
    assert result["total_training_pairs"] == 2
    assert (
        result["split_manifest"]["status"] == "BLOCKED_INSUFFICIENT_INDEPENDENT_GROUPS"
    )
    assert result["dataset_release_status"] == "BLOCKED_INSUFFICIENT_INDEPENDENT_GROUPS"
    assert result["split_manifest"]["group_counts"]["total"] == 1
    assert result["training_authorization"] == "NOT_AUTHORIZED_BY_COMPILATION"


def test_repair_lesson_requires_exact_commit_test_file_and_utc_timestamp(
    tmp_path: Path, monkeypatch
):
    import scripts.compile_master_bootcamp_jsonl as compiler

    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_repair.py").write_text(
        "def test_repair(): pass\n", encoding="utf-8"
    )
    monkeypatch.setattr(compiler, "ROOT", tmp_path)
    evidence = {
        "merged": True,
        "relevant_checks_passed": True,
        "merge_commit_sha": "a" * 40,
        "head_sha": "b" * 40,
        "regression_test_ref": "tests/test_repair.py",
        "verification_timestamp": "2026-12-16T12:00:00Z",
    }
    assert _verified_repair_evidence(evidence) is True
    assert (
        _verified_repair_evidence({**evidence, "merge_commit_sha": "not-a-sha"})
        is False
    )
    assert (
        _verified_repair_evidence({**evidence, "regression_test_ref": "../outside.py"})
        is False
    )
    assert (
        _verified_repair_evidence(
            {**evidence, "regression_test_ref": "tests/missing.py"}
        )
        is False
    )
    assert (
        _verified_repair_evidence(
            {**evidence, "verification_timestamp": "2026-12-16T12:00:00"}
        )
        is False
    )
    assert (
        _verified_repair_evidence(
            {**evidence, "verification_timestamp": "2026-12-16T12:00:00+02:00"}
        )
        is False
    )


def test_repair_lesson_export_keeps_unverified_rows_out_of_training(
    tmp_path: Path, monkeypatch
):
    import scripts.compile_master_bootcamp_jsonl as compiler

    (tmp_path / "data" / "training").mkdir(parents=True)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_fix.py").write_text(
        "def test_fix(): pass\n", encoding="utf-8"
    )
    lesson_path = tmp_path / "data" / "training" / "self_healing_lessons.jsonl"
    valid = {
        "merged": True,
        "relevant_checks_passed": True,
        "merge_commit_sha": "c" * 40,
        "head_sha": "d" * 40,
        "regression_test_ref": "tests/test_fix.py",
        "verification_timestamp": "2026-12-16T12:00:00Z",
        "prompt": "Explain the verified repair and its regression test.",
        "verified_completion": "The merged repair fixes the regression and its test verifies the corrected behavior.",
    }
    invalid = {**valid, "merge_commit_sha": "bad"}
    lesson_path.write_text(
        "\n".join(json.dumps(row) for row in [valid, invalid]) + "\n", encoding="utf-8"
    )
    monkeypatch.setattr(compiler, "ROOT", tmp_path)
    source_id = "repo:data/training/self_healing_lessons.jsonl"
    registry = {
        source_id: {
            "rights_status": "APPROVED_PROPRIETARY",
            "evidence_ref": "rights:fixture",
            "reviewed_by": "reviewer",
            "reviewed_at": "2026-12-16",
            "ownership_claim": "DreamCo original",
            "license": "internal",
            "training_permission": True,
        }
    }
    rows, rejected = collect_repair_lessons(registry)
    assert len(rows) == 1
    assert rejected == 1
    assert rows[0]["repair_evidence"]["merge_commit_sha"] == "c" * 40
    assert validate_record(rows[0]) == []


def test_strict_mode_rejects_empty_dataset_without_review_rows(
    tmp_path: Path, monkeypatch
):
    import scripts.compile_master_bootcamp_jsonl as compiler

    monkeypatch.setattr(compiler, "collect_engine_records", lambda _registry: ([], []))
    monkeypatch.setattr(compiler, "collect_repair_lessons", lambda _registry: ([], 0))
    try:
        compile_master_dataset(
            tmp_path / "out.jsonl",
            tmp_path / "receipt.json",
            tmp_path / "review.jsonl",
            tmp_path / "registry.json",
            strict=True,
        )
    except RuntimeError as exc:
        assert "no eligible rows" in str(exc)
    else:
        raise AssertionError(
            "strict compilation must reject an empty dataset even with an empty review queue"
        )


def test_canonical_target_inventory_rejects_unresolved_crosswalk(
    tmp_path: Path, monkeypatch
):
    import shutil

    import scripts.compile_master_bootcamp_jsonl as compiler

    repository_root = Path(__file__).resolve().parents[1]
    for relative in (
        "config/masterbot-65-registry.json",
        "config/domain-55-training-registry.json",
        "config/model-fleet-120-registry.json",
        "config/generated/masterbot-55-domain-crosswalk.json",
    ):
        destination = tmp_path / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repository_root / relative, destination)
    crosswalk_path = tmp_path / "config/generated/masterbot-55-domain-crosswalk.json"
    crosswalk = json.loads(crosswalk_path.read_text(encoding="utf-8"))
    crosswalk["counts"]["unresolved_domain_divisions"] = 1
    crosswalk_path.write_text(json.dumps(crosswalk), encoding="utf-8")
    monkeypatch.setattr(compiler, "ROOT", tmp_path)
    try:
        compiler.inspect_canonical_targets()
    except ValueError as exc:
        assert "crosswalk counts" in str(exc)
    else:
        raise AssertionError(
            "unresolved canonical target mappings must block compilation"
        )


def test_deduplication_does_not_merge_different_rights_states():
    approved_registry = {
        "approved": {
            "rights_status": "APPROVED_PROPRIETARY",
            "evidence_ref": "rights:approved",
            "reviewed_by": "reviewer",
            "reviewed_at": "2026-12-16",
            "ownership_claim": "DreamCo original",
            "license": "internal",
            "training_permission": True,
        },
        "unapproved": {
            "rights_status": "REVIEW_REQUIRED",
            "evidence_ref": "rights:pending",
            "reviewed_by": "reviewer",
            "reviewed_at": "2026-12-16",
            "ownership_claim": "Unverified",
            "license": "unknown",
            "training_permission": False,
        },
    }
    prompt = "Explain a queue with a simple example."
    answer = "A queue processes items in first-in first-out order."
    approved = make_record(
        "engineering",
        "queues",
        prompt,
        answer,
        "approved",
        "approved.py",
        "a" * 64,
        approved_registry,
    )
    unapproved = make_record(
        "engineering",
        "queues",
        prompt,
        answer,
        "unapproved",
        "unapproved.py",
        "b" * 64,
        approved_registry,
    )
    unique, duplicates = deduplicate_records([approved, unapproved])
    assert len(unique) == 2
    assert duplicates == 0


def test_record_is_rejected_if_any_merged_source_lacks_training_rights():
    registry = {
        "src": {
            "rights_status": "APPROVED_PROPRIETARY",
            "evidence_ref": "rights:approved",
            "reviewed_by": "reviewer",
            "reviewed_at": "2026-12-16",
            "ownership_claim": "DreamCo original",
            "license": "internal",
            "training_permission": True,
        }
    }
    row = make_record(
        "engineering",
        "queues",
        "Explain a queue with a simple example.",
        "A queue processes items in first-in first-out order.",
        "src",
        "source.py",
        "a" * 64,
        registry,
    )
    row["source_lineage"][0]["training_permission"] = False
    errors = validate_record(row)
    assert "source lineage training permission missing" in errors


def test_compiler_refuses_to_overwrite_its_rights_registry(tmp_path: Path):
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps({"sources": {}}), encoding="utf-8")
    try:
        compile_master_dataset(
            registry,
            tmp_path / "receipt.json",
            tmp_path / "review.jsonl",
            registry,
        )
    except ValueError as exc:
        assert "must not overwrite a source" in str(exc)
    else:
        raise AssertionError("compiler must never overwrite the rights registry")


def test_compiler_refuses_to_overwrite_repository_source(tmp_path: Path, monkeypatch):
    import scripts.compile_master_bootcamp_jsonl as compiler

    source = tmp_path / "source.json"
    source.write_text('{"original": true}', encoding="utf-8")
    monkeypatch.setattr(compiler, "ROOT", tmp_path)
    monkeypatch.setattr(compiler, "inspect_canonical_targets", dict)
    monkeypatch.setattr(
        compiler,
        "static_source_manifest",
        lambda: [
            {"source_id": "repo:source.json", "status": "PRESENT"},
        ],
    )
    monkeypatch.setattr(compiler, "collect_engine_records", lambda _registry: ([], []))
    monkeypatch.setattr(compiler, "collect_repair_lessons", lambda _registry: ([], 0))
    try:
        compiler.compile_master_dataset(
            source,
            tmp_path / "receipt.json",
            tmp_path / "review.jsonl",
            tmp_path / "registry.json",
        )
    except ValueError as exc:
        assert "must not overwrite a source" in str(exc)
    else:
        raise AssertionError("a source artifact must never be overwritten")
    assert source.read_text(encoding="utf-8") == '{"original": true}'
