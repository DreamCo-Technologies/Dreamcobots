"""Governed enterprise division capabilities for Buddy.

This module contains deterministic, sandbox-safe domain handlers. It deliberately
does not create a second orchestrator, approval ledger, or external integration
client. Callers must route prepared invocations through MasterFrontierEngine;
external actions are not implemented here.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sqlite3
import tempfile
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DIVISION_ACTIONS = {
    "marketing_and_advertising": {"create_campaign"},
    "sales": {"qualify_and_draft_outreach"},
    "recruiting_and_hr": {"screen_candidate"},
    "business_operations": {"build_sop"},
    "databases_and_datasets": {"install_sqlite_schema", "export_jsonl"},
    "legal_information": {"build_review_checklist"},
}
EXTERNAL_ACTIONS = {
    ("marketing_and_advertising", "create_campaign"),
    ("sales", "qualify_and_draft_outreach"),
}
MAX_TEXT = 20_000
MAX_ROWS = 10_000
MAX_COLUMNS = 100
IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,62}$")
SQL_TYPES = {"TEXT", "INTEGER", "REAL", "BLOB", "NUMERIC"}


class DivisionRequestError(ValueError):
    """Invalid or unsafe division request."""


@dataclass(frozen=True)
class DivisionRequest:
    division: str
    action: str
    params: Mapping[str, Any]

    def validate(self) -> None:
        if self.division not in DIVISION_ACTIONS:
            raise DivisionRequestError("unknown_division")
        if self.action not in DIVISION_ACTIONS[self.division]:
            raise DivisionRequestError("unsupported_division_action")
        if not isinstance(self.params, Mapping):
            raise DivisionRequestError("params_must_be_object")
        _validate_json_value(dict(self.params))


@dataclass(frozen=True)
class DivisionResult:
    schema: str
    division: str
    action: str
    status: str
    result: Mapping[str, Any]
    requires_approval: bool = False
    approval_reason: str | None = None
    disclaimer: str | None = None


def _validate_json_value(value: Any, depth: int = 0) -> None:
    if depth > 12:
        raise DivisionRequestError("input_nesting_too_deep")
    if value is None or type(value) in (str, bool, int):
        if isinstance(value, str) and len(value) > MAX_TEXT:
            raise DivisionRequestError("text_input_too_large")
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise DivisionRequestError("non_finite_number")
        return
    if isinstance(value, list):
        if len(value) > MAX_ROWS:
            raise DivisionRequestError("list_too_large")
        for item in value:
            _validate_json_value(item, depth + 1)
        return
    if isinstance(value, Mapping):
        if len(value) > MAX_COLUMNS:
            raise DivisionRequestError("object_too_large")
        for key, item in value.items():
            if not isinstance(key, str) or len(key) > 128:
                raise DivisionRequestError("invalid_object_key")
            _validate_json_value(item, depth + 1)
        return
    raise DivisionRequestError("input_must_be_json_compatible")


def _required_text(params: Mapping[str, Any], key: str) -> str:
    value = params.get(key)
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_TEXT:
        raise DivisionRequestError(f"{key}_must_be_nonempty_text")
    return value.strip()


def _money(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DivisionRequestError("budget_usd_must_be_nonnegative_number")
    amount = float(value)
    if not math.isfinite(amount) or amount < 0 or amount > 100_000_000:
        raise DivisionRequestError("budget_usd_out_of_range")
    return round(amount, 2)


def _identifier(value: Any, field: str) -> str:
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise DivisionRequestError(f"invalid_{field}")
    return value


class EnterpriseDivisionHandlers:
    """Pure business drafting plus explicitly sandboxed local data operations."""

    LEGAL_NOTICE = (
        "General legal information only; Buddy is not a lawyer or law firm. "
        "This checklist is not legal advice and must be reviewed by licensed counsel "
        "qualified in the relevant jurisdiction."
    )

    def __init__(self, *, data_root: str | Path) -> None:
        self.data_root = Path(data_root).expanduser().resolve()
        self.data_root.mkdir(parents=True, exist_ok=True)

    def run(self, request: DivisionRequest) -> DivisionResult:
        request.validate()
        p = request.params
        key = (request.division, request.action)
        if key == ("marketing_and_advertising", "create_campaign"):
            result = self._campaign(p)
        elif key == ("sales", "qualify_and_draft_outreach"):
            result = self._sales(p)
        elif key == ("recruiting_and_hr", "screen_candidate"):
            result = self._candidate(p)
        elif key == ("business_operations", "build_sop"):
            result = self._sop(p)
        elif key == ("databases_and_datasets", "install_sqlite_schema"):
            result = self._install_sqlite(p)
        elif key == ("databases_and_datasets", "export_jsonl"):
            result = self._export_jsonl(p)
        elif key == ("legal_information", "build_review_checklist"):
            result = self._legal(p)
        else:  # Defensive even though request.validate checks the registry.
            raise DivisionRequestError("unsupported_division_action")

        needs_approval = key == ("sales", "qualify_and_draft_outreach") or (
            key == ("marketing_and_advertising", "create_campaign")
            and result["proposed_budget_usd"] > 0
        )
        reason = None
        if key == ("marketing_and_advertising", "create_campaign") and needs_approval:
            reason = "Ad spend requires a separately verified, scoped human approval."
        elif key == ("sales", "qualify_and_draft_outreach"):
            reason = "Outbound contact requires consent/compliance review and a verified dispatch approval."
        return DivisionResult(
            schema="dreamco.enterprise_division_result.v1",
            division=request.division,
            action=request.action,
            status="PENDING_APPROVAL" if needs_approval else "PREPARED",
            result=result,
            requires_approval=needs_approval,
            approval_reason=reason,
            disclaimer=(
                self.LEGAL_NOTICE if request.division == "legal_information" else None
            ),
        )

    @staticmethod
    def _campaign(p: Mapping[str, Any]) -> dict[str, Any]:
        product = _required_text(p, "product_name")
        audience = _required_text(p, "target_audience")
        budget = _money(p.get("budget_usd", 0))
        claims = p.get("substantiated_claims", [])
        if not isinstance(claims, list) or any(
            not isinstance(x, str) or not x.strip() for x in claims
        ):
            raise DivisionRequestError("substantiated_claims_must_be_text_list")
        return {
            "product": product,
            "target_audience": audience,
            "proposed_budget_usd": budget,
            "ad_variants": [
                {
                    "channel": "B2B social",
                    "headline": f"Make work simpler with {product}",
                    "body": f"Explore practical workflows designed for {audience}.",
                    "cta": "Request a demo",
                },
                {
                    "channel": "Search",
                    "headline": f"{product} for {audience}",
                    "body": f"See how {product} can support {audience}.",
                    "cta": "Learn more",
                },
            ],
            "substantiation_required": True,
            "approved_claims_supplied": claims,
            "dispatch_performed": False,
        }

    @staticmethod
    def _sales(p: Mapping[str, Any]) -> dict[str, Any]:
        company = _required_text(p, "company_name")
        email = _required_text(p, "contact_email")
        industry = _required_text(p, "industry")
        pain = _required_text(p, "pain_point")
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            raise DivisionRequestError("contact_email_invalid")
        score_factors = {
            "pain_point_specificity": 15 if len(pain) >= 16 else 0,
            "industry_context": (
                15
                if industry.casefold()
                in {"software", "logistics", "healthcare", "finance", "manufacturing"}
                else 0
            ),
            "business_domain_email": (
                10
                if email.rsplit("@", 1)[1].casefold()
                not in {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com"}
                else 0
            ),
        }
        score = 60 + sum(score_factors.values())
        draft = (
            f"Subject: Exploring {pain} at {company}\n\n"
            f"Hello {company} team,\n\n"
            f"I’m reaching out because teams in {industry} may encounter challenges with {pain}. "
            "If this is relevant, would you be open to a short conversation about your current workflow?\n\n"
            "Best,\nDreamCo"
        )
        return {
            "lead_id": f"LEAD-{uuid.uuid4().hex[:12].upper()}",
            "qualification_score": score,
            "score_factors": score_factors,
            "score_is_heuristic_not_a_validated_prediction": True,
            "company_name": company,
            "contact_email": email,
            "drafted_outreach": draft,
            "contact_source_and_lawful_basis_required": True,
            "opt_out_check_required": True,
            "dispatch_performed": False,
        }

    @staticmethod
    def _candidate(p: Mapping[str, Any]) -> dict[str, Any]:
        role = _required_text(p, "role_title")
        name = _required_text(p, "candidate_name")
        required = p.get("required_skills")
        candidate = p.get("candidate_skills")
        if not isinstance(required, list) or not isinstance(candidate, list):
            raise DivisionRequestError("skills_must_be_lists")
        if any(not isinstance(x, str) or not x.strip() for x in required + candidate):
            raise DivisionRequestError("skills_must_be_nonempty_strings")
        required_set = {x.strip().casefold() for x in required}
        candidate_set = {x.strip().casefold() for x in candidate}
        matched = sorted(required_set & candidate_set)
        missing = sorted(required_set - candidate_set)
        score = round(100 * len(matched) / len(required_set)) if required_set else 0
        return {
            "candidate_id": f"CAND-{uuid.uuid4().hex[:12].upper()}",
            "role_title": role,
            "candidate_name": name,
            "matched_job_related_skills": matched,
            "skills_not_demonstrated": missing,
            "rubric_coverage_percent": score,
            "decision": "HUMAN_REVIEW_REQUIRED",
            "warning": "This is a limited rubric summary, not a validated hiring assessment or automated employment decision.",
        }

    @staticmethod
    def _sop(p: Mapping[str, Any]) -> dict[str, Any]:
        workflow = _required_text(p, "workflow_name")
        owner = _required_text(p, "owner_role")
        steps = p.get("steps")
        if not isinstance(steps, list) or not steps or len(steps) > 200:
            raise DivisionRequestError("steps_must_be_nonempty_list_max_200")
        if any(not isinstance(step, str) or not step.strip() for step in steps):
            raise DivisionRequestError("each_step_must_be_nonempty_text")
        return {
            "sop_id": f"SOP-{uuid.uuid4().hex[:12].upper()}",
            "workflow_name": workflow,
            "owner_role": owner,
            "checklist": [
                {
                    "step_number": i,
                    "action": step.strip(),
                    "verification_required": True,
                }
                for i, step in enumerate(steps, 1)
            ],
            "suggested_metrics": ["cycle_time", "error_rate", "sla_adherence"],
            "execution_performed": False,
        }

    def _safe_path(self, raw: Any) -> Path:
        if not isinstance(raw, str) or not raw.strip():
            raise DivisionRequestError("relative_output_path_required")
        candidate = Path(raw)
        if candidate.is_absolute() or any(
            part in {"..", ""} for part in candidate.parts
        ):
            raise DivisionRequestError("path_must_be_relative_and_contained")
        lexical = self.data_root / candidate
        current = self.data_root
        for part in candidate.parts:
            current = current / part
            if current.is_symlink():
                raise DivisionRequestError("symlink_path_component_not_allowed")
        resolved = lexical.resolve()
        if resolved == self.data_root or self.data_root not in resolved.parents:
            raise DivisionRequestError("path_outside_data_root")
        return resolved

    def _install_sqlite(self, p: Mapping[str, Any]) -> dict[str, Any]:
        path = self._safe_path(p.get("database_path"))
        table = _identifier(p.get("table_name"), "table_name")
        columns = p.get("columns")
        if (
            not isinstance(columns, Mapping)
            or not columns
            or len(columns) > MAX_COLUMNS
        ):
            raise DivisionRequestError("columns_must_be_nonempty_object")
        definitions: list[str] = []
        clean_names: list[str] = []
        for name, kind in columns.items():
            clean = _identifier(name, "column_name")
            if clean.casefold() == "id":
                raise DivisionRequestError("id_column_reserved")
            if not isinstance(kind, str) or kind.upper().strip() not in SQL_TYPES:
                raise DivisionRequestError("unsupported_sql_type")
            definitions.append(f'"{clean}" {kind.upper().strip()}')
            clean_names.append(clean)
        rows = p.get("seed_rows", [])
        if not isinstance(rows, list) or len(rows) > MAX_ROWS:
            raise DivisionRequestError("seed_rows_must_be_list_max_10000")
        for row in rows:
            if not isinstance(row, Mapping) or set(row) - set(clean_names):
                raise DivisionRequestError("seed_row_invalid_or_has_unknown_columns")
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            raise DivisionRequestError("database_file_already_exists")
        # Create exclusively to avoid silently modifying an existing database.
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        try:
            with sqlite3.connect(path) as conn:
                conn.execute("PRAGMA foreign_keys=ON")
                conn.execute(
                    f'CREATE TABLE "{table}" (id INTEGER PRIMARY KEY AUTOINCREMENT, {", ".join(definitions)})'
                )
                if rows:
                    names = ", ".join(f'"{name}"' for name in clean_names)
                    marks = ", ".join("?" for _ in clean_names)
                    conn.executemany(
                        f'INSERT INTO "{table}" ({names}) VALUES ({marks})',
                        [tuple(row.get(name) for name in clean_names) for row in rows],
                    )
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return {
            "database_path": str(path.relative_to(self.data_root)),
            "table_name": table,
            "columns": clean_names,
            "seed_rows_inserted": len(rows),
            "sandbox_local_only": True,
        }

    def _export_jsonl(self, p: Mapping[str, Any]) -> dict[str, Any]:
        path = self._safe_path(p.get("output_path"))
        records = p.get("records")
        if not isinstance(records, list) or len(records) > MAX_ROWS:
            raise DivisionRequestError("records_must_be_list_max_10000")
        if any(not isinstance(record, Mapping) for record in records):
            raise DivisionRequestError("each_record_must_be_object")
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            raise DivisionRequestError("output_file_already_exists")
        content = "".join(
            json.dumps(dict(record), ensure_ascii=False, allow_nan=False) + "\n"
            for record in records
        )
        fd, temp_name = tempfile.mkstemp(prefix=".buddy-", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.link(
                temp_name, path
            )  # Atomic no-overwrite publication on the same filesystem.
        finally:
            Path(temp_name).unlink(missing_ok=True)
        return {
            "output_path": str(path.relative_to(self.data_root)),
            "record_count": len(records),
            "format": "JSONL",
            "sandbox_local_only": True,
        }

    def _legal(self, p: Mapping[str, Any]) -> dict[str, Any]:
        jurisdiction = _required_text(p, "jurisdiction")
        topic = _required_text(p, "topic")
        questions = p.get("key_questions", [])
        if not isinstance(questions, list) or any(
            not isinstance(x, str) or not x.strip() for x in questions
        ):
            raise DivisionRequestError("key_questions_must_be_text_list")
        return {
            "jurisdiction": jurisdiction,
            "topic": topic,
            "research_status": "NOT_RESEARCHED",
            "checklist": [
                "Identify the controlling statutes, regulations, and current effective dates.",
                "Confirm applicable federal, state, local, and industry-specific requirements.",
                "Review privacy, security, retention, consent, and data-processing obligations.",
                "Review IP ownership, confidentiality, warranties, liability, termination, and dispute terms.",
                "Record authoritative sources, retrieval dates, and unresolved legal questions.",
            ],
            "questions_for_licensed_counsel": [x.strip() for x in questions],
            "disclaimer": self.LEGAL_NOTICE,
            "legal_conclusion_provided": False,
        }


def prepare_governed_invocation(request: DivisionRequest) -> dict[str, Any]:
    """Return a stable input envelope for MasterFrontierEngine.run.

    The caller must configure the existing engine's capability resolver and
    sandbox adapter to dispatch this envelope to EnterpriseDivisionHandlers.
    """
    request.validate()
    payload = {
        "schema": "dreamco.enterprise_division_invocation.v1",
        "division": request.division,
        "action": request.action,
        "params": dict(request.params),
    }
    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return {
        "objective": f"Prepare {request.division}:{request.action}",
        "inputs": {
            "division_invocation": payload,
            "division_invocation_sha256": hashlib.sha256(canonical).hexdigest(),
        },
    }


def execute_through_master_frontier(
    engine: Any,
    request: DivisionRequest,
    *,
    approval_record: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Delegate execution and evidence to an existing MasterFrontierEngine instance."""
    if not callable(getattr(engine, "run", None)):
        raise TypeError("engine must be a configured MasterFrontierEngine")
    invocation = prepare_governed_invocation(request)
    return engine.run(
        invocation["objective"], invocation["inputs"], approval_record=approval_record
    )


def build_enterprise_master_frontier_engine(
    *,
    handlers: EnterpriseDivisionHandlers,
    commit_sha: str,
    principal_id: str,
    policy_check: Callable[[str, Mapping[str, Any]], bool],
    ledger: Any,
    receipt_key: bytes,
    approval_gate: Any = None,
) -> Any:
    """Build the real governed engine adapter for enterprise *preparation* actions.

    The returned MasterFrontierEngine persists signed execution receipts and
    deterministic verification through the existing ledger. It deliberately
    registers no network or external-dispatch capability. Any future dispatch
    must be a separately registered capability with its own signed approval.
    """
    from buddy.orchestrator.master_frontier_engine import (
        ExecutionBlocked,
        MasterFrontierEngine,
    )

    if not callable(policy_check):
        raise TypeError("policy_check must be supplied by the authenticated host")

    def resolve_capability(
        objective: str, inputs: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        envelope = inputs.get("division_invocation")
        supplied_hash = inputs.get("division_invocation_sha256")
        if (
            not isinstance(envelope, Mapping)
            or envelope.get("schema") != "dreamco.enterprise_division_invocation.v1"
        ):
            raise DivisionRequestError("enterprise_invocation_schema_invalid")
        request = DivisionRequest(
            division=envelope.get("division"),
            action=envelope.get("action"),
            params=envelope.get("params"),
        )
        request.validate()
        canonical = json.dumps(
            dict(envelope),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
        expected_hash = hashlib.sha256(canonical).hexdigest()
        if not isinstance(supplied_hash, str) or not __import__("hmac").compare_digest(
            supplied_hash, expected_hash
        ):
            raise DivisionRequestError("enterprise_invocation_hash_mismatch")
        expected_objective = f"Prepare {request.division}:{request.action}"
        if objective != expected_objective:
            raise DivisionRequestError("enterprise_objective_invocation_mismatch")
        return {
            "capability_id": "dreamco.enterprise_division",
            "enabled": True,
            "execution_mode": "sandbox",
            "network_access": "disabled",
            "requires_approval": False,
            "external_side_effects": False,
            "invocation": dict(envelope),
        }

    def resolve_or_block(
        objective: str, inputs: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        # An invalid or tampered request is a policy decision, not a runtime
        # failure, so the signed receipt must record it as BLOCKED with its reason.
        try:
            return resolve_capability(objective, inputs)
        except DivisionRequestError as exc:
            raise ExecutionBlocked(str(exc)) from exc

    def execute_sandbox(
        capability: Mapping[str, Any], objective: str, inputs: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        envelope = capability.get("invocation")
        if not isinstance(envelope, Mapping):
            raise DivisionRequestError("enterprise_capability_invocation_missing")
        request = DivisionRequest(
            envelope["division"], envelope["action"], envelope["params"]
        )
        result = handlers.run(request)
        from dataclasses import asdict

        return {"division_result": asdict(result), "dispatch_performed": False}

    def verify_output(
        capability: Mapping[str, Any],
        outputs: Mapping[str, Any],
        inputs: Mapping[str, Any],
    ) -> Mapping[str, Any]:
        result = outputs.get("division_result")
        checks = {
            "registered_enterprise_capability": capability.get("capability_id")
            == "dreamco.enterprise_division",
            "network_disabled": capability.get("network_access") == "disabled",
            "result_schema_valid": isinstance(result, Mapping)
            and result.get("schema") == "dreamco.enterprise_division_result.v1",
            "result_division_matches_invocation": isinstance(result, Mapping)
            and result.get("division")
            == inputs.get("division_invocation", {}).get("division"),
            "result_action_matches_invocation": isinstance(result, Mapping)
            and result.get("action")
            == inputs.get("division_invocation", {}).get("action"),
            "no_external_dispatch": outputs.get("dispatch_performed") is False
            and isinstance(result, Mapping)
            and result.get("result", {}).get("dispatch_performed", False) is False,
        }
        return {"passed": all(checks.values()), "checks": checks}

    return MasterFrontierEngine(
        commit_sha=commit_sha,
        principal_id=principal_id,
        policy_check=policy_check,
        capability_resolver=resolve_or_block,
        sandbox_executor=execute_sandbox,
        deterministic_verifier=verify_output,
        ledger=ledger,
        approval_gate=approval_gate,
        receipt_key=receipt_key,
    )
