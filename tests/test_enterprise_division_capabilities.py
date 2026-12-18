from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from buddy.enterprise.division_capabilities import (
    DivisionRequest,
    DivisionRequestError,
    EnterpriseDivisionHandlers,
    execute_through_master_frontier,
    prepare_governed_invocation,
)


def test_campaign_is_draft_and_requires_approval(tmp_path: Path):
    handlers = EnterpriseDivisionHandlers(data_root=tmp_path)
    result = handlers.run(DivisionRequest("marketing_and_advertising", "create_campaign", {
        "product_name": "Buddy", "target_audience": "operations teams", "budget_usd": 500,
    }))
    assert result.status == "PENDING_APPROVAL"
    assert result.requires_approval is True
    assert result.result["dispatch_performed"] is False
    assert result.result["proposed_budget_usd"] == 500.0


def test_sales_draft_does_not_claim_sent(tmp_path: Path):
    result = EnterpriseDivisionHandlers(data_root=tmp_path).run(DivisionRequest(
        "sales", "qualify_and_draft_outreach", {
            "company_name": "Acme", "contact_email": "buyer@acme.example",
            "industry": "manufacturing", "pain_point": "manual inventory reconciliation",
        }))
    assert result.status == "PENDING_APPROVAL"
    assert result.result["dispatch_performed"] is False
    assert result.result["score_is_heuristic_not_a_validated_prediction"] is True
    assert result.result["opt_out_check_required"] is True


def test_rejects_invalid_email(tmp_path: Path):
    with pytest.raises(DivisionRequestError, match="contact_email_invalid"):
        EnterpriseDivisionHandlers(data_root=tmp_path).run(DivisionRequest(
            "sales", "qualify_and_draft_outreach", {
                "company_name": "Acme", "contact_email": "not-an-email",
                "industry": "manufacturing", "pain_point": "manual reconciliation",
            }))


def test_hr_is_advisory_and_not_a_hiring_decision(tmp_path: Path):
    result = EnterpriseDivisionHandlers(data_root=tmp_path).run(DivisionRequest(
        "recruiting_and_hr", "screen_candidate", {
            "role_title": "Engineer", "candidate_name": "Taylor",
            "required_skills": ["Python", "SQL"], "candidate_skills": ["Python"],
        }))
    assert result.result["rubric_coverage_percent"] == 50
    assert result.result["decision"] == "HUMAN_REVIEW_REQUIRED"


def test_sop_requires_steps(tmp_path: Path):
    with pytest.raises(DivisionRequestError):
        EnterpriseDivisionHandlers(data_root=tmp_path).run(DivisionRequest(
            "business_operations", "build_sop",
            {"workflow_name": "Onboarding", "owner_role": "Ops", "steps": []}))


def test_sqlite_provisioning_is_local_and_seeded(tmp_path: Path):
    handlers = EnterpriseDivisionHandlers(data_root=tmp_path)
    result = handlers.run(DivisionRequest("databases_and_datasets", "install_sqlite_schema", {
        "database_path": "tenant/inventory.db", "table_name": "products",
        "columns": {"sku": "TEXT", "quantity": "INTEGER"},
        "seed_rows": [{"sku": "A-1", "quantity": 7}],
    }))
    db = tmp_path / "tenant" / "inventory.db"
    assert result.result["sandbox_local_only"] is True
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT sku, quantity FROM products").fetchone() == ("A-1", 7)


@pytest.mark.parametrize("bad_path", ["../escape.db", "/tmp/escape.db", "tenant/../../escape.db"])
def test_sqlite_rejects_path_escape(tmp_path: Path, bad_path: str):
    with pytest.raises(DivisionRequestError):
        EnterpriseDivisionHandlers(data_root=tmp_path).run(DivisionRequest(
            "databases_and_datasets", "install_sqlite_schema", {
                "database_path": bad_path, "table_name": "products", "columns": {"sku": "TEXT"},
            }))


def test_sqlite_rejects_identifier_injection(tmp_path: Path):
    with pytest.raises(DivisionRequestError):
        EnterpriseDivisionHandlers(data_root=tmp_path).run(DivisionRequest(
            "databases_and_datasets", "install_sqlite_schema", {
                "database_path": "safe.db", "table_name": 'x; DROP TABLE users;--',
                "columns": {"sku": "TEXT"},
            }))


def test_sqlite_refuses_overwrite(tmp_path: Path):
    handlers = EnterpriseDivisionHandlers(data_root=tmp_path)
    args = {"database_path": "same.db", "table_name": "items", "columns": {"name": "TEXT"}}
    handlers.run(DivisionRequest("databases_and_datasets", "install_sqlite_schema", args))
    with pytest.raises(DivisionRequestError, match="already_exists"):
        handlers.run(DivisionRequest("databases_and_datasets", "install_sqlite_schema", args))


def test_jsonl_export_is_valid_and_refuses_overwrite(tmp_path: Path):
    handlers = EnterpriseDivisionHandlers(data_root=tmp_path)
    args = {"output_path": "datasets/sample.jsonl", "records": [{"prompt": "hi", "completion": "hello"}]}
    result = handlers.run(DivisionRequest("databases_and_datasets", "export_jsonl", args))
    rows = [json.loads(line) for line in (tmp_path / "datasets/sample.jsonl").read_text().splitlines()]
    assert rows == [{"prompt": "hi", "completion": "hello"}]
    assert result.result["record_count"] == 1
    with pytest.raises(DivisionRequestError, match="already_exists"):
        handlers.run(DivisionRequest("databases_and_datasets", "export_jsonl", args))


def test_legal_checklist_does_not_claim_research_or_legal_conclusion(tmp_path: Path):
    result = EnterpriseDivisionHandlers(data_root=tmp_path).run(DivisionRequest(
        "legal_information", "build_review_checklist", {
            "jurisdiction": "Wisconsin, USA", "topic": "SaaS agreement",
            "key_questions": ["Who owns custom data?"],
        }))
    assert result.result["research_status"] == "NOT_RESEARCHED"
    assert result.result["legal_conclusion_provided"] is False
    assert "not a lawyer" in result.disclaimer


def test_unknown_division_action_fails_closed():
    with pytest.raises(DivisionRequestError):
        prepare_governed_invocation(DivisionRequest("marketing", "send_campaign", {}))


def test_invocation_envelope_is_hashed_and_engine_owns_execution():
    request = DivisionRequest("business_operations", "build_sop", {
        "workflow_name": "Intake", "owner_role": "Operations", "steps": ["Review request"],
    })
    invocation = prepare_governed_invocation(request)
    assert len(invocation["inputs"]["division_invocation_sha256"]) == 64
    observed = {}

    class Engine:
        def run(self, objective, inputs, *, approval_record=None):
            observed.update(objective=objective, inputs=inputs, approval_record=approval_record)
            return {"status": "VERIFIED_SANDBOX"}

    approval = {"approval_id": "test"}
    response = execute_through_master_frontier(Engine(), request, approval_record=approval)
    assert response["status"] == "VERIFIED_SANDBOX"
    assert observed["approval_record"] is approval
    assert observed["inputs"]["division_invocation"] == invocation["inputs"]["division_invocation"]

def test_zero_budget_campaign_is_prepared_without_spend_approval(tmp_path: Path):
    result = EnterpriseDivisionHandlers(data_root=tmp_path).run(DivisionRequest(
        "marketing_and_advertising", "create_campaign", {
            "product_name": "Buddy", "target_audience": "operations teams", "budget_usd": 0,
        }))
    assert result.status == "PREPARED"
    assert result.requires_approval is False
    assert result.result["dispatch_performed"] is False


def test_sqlite_rejects_symlinked_output_path(tmp_path: Path):
    handlers = EnterpriseDivisionHandlers(data_root=tmp_path)
    outside = tmp_path.parent / (tmp_path.name + "-outside")
    outside.mkdir()
    link = tmp_path / "linked"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not supported in this environment")
    with pytest.raises(DivisionRequestError, match="symlink"):
        handlers.run(DivisionRequest("databases_and_datasets", "install_sqlite_schema", {
            "database_path": "linked/escape.db", "table_name": "items", "columns": {"name": "TEXT"},
        }))
