from pathlib import Path

from tools.generate_synthetic_router_data import (
    HOLDOUT_TEMPLATES,
    TRAIN_TEMPLATES,
    build_records,
    load_canonical_sources,
)


ROOT = Path(__file__).resolve().parents[1]


def test_canonical_registry_generates_825_disjoint_router_tasks():
    divisions, profiles, source_hashes = load_canonical_sources(ROOT)
    rows = build_records(divisions, profiles, owner_approved=False, source_hashes=source_hashes)
    assert len(divisions) == 55
    assert len(rows) == 825
    assert sum(row["split"] == "train" for row in rows) == 660
    assert sum(row["split"] == "holdout" for row in rows) == 165
    assert len({row["record_id"] for row in rows}) == 825
    assert {row["template_family"] for row in rows if row["split"] == "train"} == {f"train_{i:02d}" for i in range(len(TRAIN_TEMPLATES))}
    assert {row["template_family"] for row in rows if row["split"] == "holdout"} == {f"holdout_{i:02d}" for i in range(len(HOLDOUT_TEMPLATES))}


def test_dataset_is_not_training_authorized_by_default():
    divisions, profiles, source_hashes = load_canonical_sources(ROOT)
    rows = build_records(divisions, profiles, owner_approved=False, source_hashes=source_hashes)
    assert all(row["training_authorized"] is False for row in rows)
    assert all(row["rights_status"] == "pending_owner_attestation" for row in rows)
    assert all(row["approval"]["cryptographic_signature"] == "not_present" for row in rows)


def test_explicit_owner_approval_is_required_to_authorize_synthetic_router_rows():
    divisions, profiles, source_hashes = load_canonical_sources(ROOT)
    rows = build_records(divisions, profiles, owner_approved=True, source_hashes=source_hashes)
    assert all(row["training_authorized"] is True for row in rows)
    assert all(row["rights_status"] == "dreamco_generated_internal" for row in rows)
    assert all(row["split"] in {"train", "holdout"} for row in rows)


def test_missing_division_profile_fails_closed():
    divisions, profiles, source_hashes = load_canonical_sources(ROOT)
    profiles.pop(divisions[0]["name"])
    try:
        build_records(divisions, profiles, owner_approved=True, source_hashes=source_hashes)
    except ValueError as exc:
        assert "profile missing" in str(exc)
    else:
        raise AssertionError("missing canonical profile must block generation")
