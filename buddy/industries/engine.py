"""Offline industry analyzer, signal normalizer, digest, and review workflow.

This module scores supplied, provenance-backed records. It does not scrape sites,
contact people, give licensed professional advice, or perform external writes.
"""

from __future__ import annotations

import ast
import json
import math
import operator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PACK_ROOT = ROOT / "config" / "industries"

_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _finite_number(value: Any, field: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be numeric") from exc
    if not math.isfinite(result):
        raise ValueError(f"{field} must be finite")
    return result


def _parse_time(value: str, field: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(str(value))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{field} must include a timezone")
    return parsed.astimezone(UTC)


def load_industry_pack(industry_id: str) -> dict[str, Any]:
    path = PACK_ROOT / industry_id / "pack.json"
    if not path.is_file():
        raise FileNotFoundError(f"industry pack missing: {path.relative_to(ROOT)}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("id") != industry_id:
        raise ValueError(f"{path}: id mismatch")
    for flag in ("production_ready", "claimable", "mastered"):
        if payload.get(flag) is not False:
            raise ValueError(
                f"{industry_id}: {flag} must remain false without evidence"
            )
    return payload


def _eval_expr(expr: str, values: dict[str, float]) -> float:
    tree = ast.parse(expr, mode="eval")

    def walk(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id not in values:
                raise ValueError(f"unknown calculator input: {node.id}")
            return values[node.id]
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
            return _UNARY[type(node.op)](walk(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
            right = walk(node.right)
            if isinstance(node.op, ast.Div) and right == 0:
                raise ValueError("division by zero")
            return _BINOPS[type(node.op)](walk(node.left), right)
        raise ValueError(
            "calculator expressions may only use numbers, names, and + - * /"
        )

    result = walk(tree)
    if not math.isfinite(result):
        raise ValueError("calculator result must be finite")
    return result


def analyze_record(industry_id: str, inputs: dict[str, Any]) -> dict[str, Any]:
    pack = load_industry_pack(industry_id)
    calculator = pack["calculator"]
    values: dict[str, float] = {}
    for field in calculator["inputs"]:
        key = field["id"]
        raw = inputs[key] if key in inputs else field.get("default")
        values[key] = _finite_number(raw, key)
    outputs = []
    for item in calculator["outputs"]:
        outputs.append(
            {
                "id": item["id"],
                "label": item["label"],
                "unit": item.get("unit", ""),
                "value": round(_eval_expr(item["expr"], values), 4),
            }
        )
    return {
        "industry_id": industry_id,
        "division": pack["name"],
        "calculator": calculator["title"],
        "inputs": values,
        "outputs": outputs,
        "production_ready": False,
        "claimable": False,
        "mastered": False,
        "side_effects": {
            "external_write": False,
            "outreach": False,
            "payment": False,
            "licensed_advice": False,
        },
        "truth": "Arithmetic on caller-supplied numbers. Not a forecast, appraisal, diagnosis, or live market quote.",
    }


def normalize_signal(
    industry_id: str, record: dict[str, Any], *, now: str | None = None
) -> dict[str, Any]:
    pack = load_industry_pack(industry_id)
    required = (
        "record_id",
        "signal",
        "source_name",
        "source_record_id",
        "source_url",
        "observed_at",
    )
    missing = [field for field in required if not str(record.get(field, "")).strip()]
    if missing:
        raise ValueError(f"missing required fields: {', '.join(missing)}")
    signal = str(record["signal"]).strip().casefold()
    prohibited = {item.casefold() for item in pack["prohibited_signals"]}
    allowed = {item.casefold() for item in pack["allowed_signals"]}
    observed = _parse_time(str(record["observed_at"]), "observed_at")
    current = _parse_time(now, "now") if now else datetime.now(UTC)
    age = current - observed
    status = "eligible"
    reasons: list[str] = []
    if signal in prohibited:
        status = "rejected"
        reasons.append("prohibited_personal_or_sensitive_signal")
    elif signal not in allowed:
        status = "held"
        reasons.append("signal_not_on_industry_allow_list")
    if age < timedelta(0):
        status = "held"
        reasons.append("future_dated_source")
    elif age > timedelta(days=int(pack.get("freshness_days", 7))):
        status = "held"
        reasons.append("stale_source")
    if not str(record.get("source_url", "")).startswith(
        ("https://", "http://", "user://", "local://")
    ):
        status = "held"
        reasons.append("source_url_must_be_http_or_user_owned")
    score = 0
    if status == "eligible":
        score = int(pack.get("signal_weights", {}).get(signal, 10))
    return {
        "industry_id": industry_id,
        "record_id": record["record_id"],
        "signal": signal,
        "status": status,
        "score": score,
        "reasons": reasons,
        "source_name": record["source_name"],
        "observed_at": observed.isoformat(),
        "production_ready": False,
        "side_effects": {"external_write": False, "outreach": False},
    }


def build_digest(
    industry_id: str,
    records: list[dict[str, Any]],
    *,
    generated_at: str | None = None,
    limit: int = 5,
) -> dict[str, Any]:
    if limit != 5:
        raise ValueError("the daily industry digest is capped at five")
    if not isinstance(records, list):
        raise TypeError("records must be a list")
    timestamp = generated_at or datetime.now(UTC).isoformat()
    _parse_time(timestamp, "generated_at")
    ranked = []
    held = []
    for record in records:
        normalized = normalize_signal(industry_id, record, now=timestamp)
        if normalized["status"] == "eligible":
            ranked.append(normalized)
        else:
            held.append(normalized)
    ranked.sort(key=lambda row: (-row["score"], row["record_id"]))
    return {
        "industry_id": industry_id,
        "generated_at": timestamp,
        "limit": 5,
        "items": ranked[:5],
        "held": held,
        "production_ready": False,
        "side_effects": {"external_write": False, "alerts_sent": False},
        "truth": "Offline ranking of supplied records. No live feed or outbound alert is claimed.",
    }


def run_review_workflow(
    industry_id: str,
    *,
    record: dict[str, Any],
    inputs: dict[str, Any],
    jurisdiction_reviewed: bool,
    human_approval: bool,
    generated_at: str | None = None,
) -> dict[str, Any]:
    timestamp = generated_at or datetime.now(UTC).isoformat()
    signal = normalize_signal(industry_id, record, now=timestamp)
    analysis = analyze_record(industry_id, inputs)
    blockers = []
    if signal["status"] != "eligible":
        blockers.append("signal_not_eligible")
    if not jurisdiction_reviewed:
        blockers.append("jurisdiction_review_required")
    if not human_approval:
        blockers.append("human_approval_required")
    decision = "human_review_candidate" if not blockers else "held"
    return {
        "industry_id": industry_id,
        "generated_at": timestamp,
        "signal": signal,
        "analysis": analysis,
        "decision": decision,
        "blockers": blockers,
        "production_ready": False,
        "claimable": False,
        "mastered": False,
        "side_effects": {
            "external_write": False,
            "outreach": False,
            "contract": False,
            "payment": False,
        },
        "truth": "A qualifying result is only a human-review candidate. It does not authorize an external action.",
    }
