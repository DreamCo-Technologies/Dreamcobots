"""Tenant-scoped, privacy-minimized investor buy-box registry.

Stores opaque buyer IDs and verified investment criteria only. It deliberately
stores no natural-person names, phone numbers, emails, or skip-trace results.
A match is a review candidate, not a commitment or proof of available funds.
"""
from __future__ import annotations

import json
import math
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROPERTY_TYPES = {"single_family", "small_multifamily", "condo", "land", "commercial"}
BUYER_ID = re.compile(r"^buyer-[A-Za-z0-9][A-Za-z0-9._-]{2,74}$")


def _timestamp(value: str, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{field} must include a timezone")
    return parsed.astimezone(timezone.utc)


def _amount(value: Any, field: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be numeric") from exc
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{field} must be finite and non-negative")
    return result


class BuyerRegistry:
    def __init__(self, db_path: str | Path = "data/buddy_buyer_registry.sqlite") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _initialize(self) -> None:
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS buyer_buyboxes (
                    tenant_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    buyer_id TEXT NOT NULL,
                    states_json TEXT NOT NULL,
                    zip_prefixes_json TEXT NOT NULL,
                    property_types_json TEXT NOT NULL,
                    min_purchase_price REAL NOT NULL,
                    max_purchase_price REAL NOT NULL,
                    max_repair_budget REAL NOT NULL,
                    max_ltv_ratio REAL NOT NULL,
                    cash_proof_reviewed INTEGER NOT NULL,
                    proof_reference TEXT NOT NULL,
                    proof_verified_at TEXT NOT NULL,
                    proof_expires_at TEXT NOT NULL,
                    terms_reviewed INTEGER NOT NULL,
                    consent_to_receive_deal_summaries INTEGER NOT NULL,
                    active INTEGER NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (tenant_id, user_id, buyer_id)
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_buyer_buyboxes_scope_active
                ON buyer_buyboxes (tenant_id, user_id, active)
            """)

    @staticmethod
    def _scope(tenant_id: str, user_id: str) -> None:
        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise ValueError("tenant_id is required")
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("user_id is required")

    def register_buyer(
        self,
        *,
        tenant_id: str,
        user_id: str,
        buyer_id: str,
        states: list[str],
        zip_prefixes: list[str],
        property_types: list[str],
        min_purchase_price: float,
        max_purchase_price: float,
        max_repair_budget: float,
        max_ltv_ratio: float,
        cash_capacity_proof_reviewed: bool,
        proof_reference: str,
        proof_verified_at: str,
        proof_expires_at: str,
        terms_reviewed: bool,
        consent_to_receive_deal_summaries: bool,
        active: bool = True,
    ) -> dict[str, Any]:
        self._scope(tenant_id, user_id)
        if not isinstance(buyer_id, str) or not BUYER_ID.fullmatch(buyer_id):
            raise ValueError("buyer_id must be an opaque identifier")
        if not isinstance(proof_reference, str) or not proof_reference.strip() or len(proof_reference) > 240:
            raise ValueError("proof_reference is required")
        verified = _timestamp(proof_verified_at, "proof_verified_at")
        expires = _timestamp(proof_expires_at, "proof_expires_at")
        if expires <= verified:
            raise ValueError("proof_expires_at must be after proof_verified_at")
        states_clean = sorted({str(item).strip().upper() for item in states})
        if not states_clean or any(not re.fullmatch(r"[A-Z]{2}", item) for item in states_clean):
            raise ValueError("states must contain valid two-letter state codes")
        zips_clean = sorted({str(item).strip() for item in zip_prefixes})
        if any(not re.fullmatch(r"\d{2,5}", item) for item in zips_clean):
            raise ValueError("zip_prefixes must contain 2-5 digit prefixes")
        types_clean = sorted({str(item).strip().lower() for item in property_types})
        if not types_clean or not set(types_clean).issubset(PROPERTY_TYPES):
            raise ValueError("property_types contains an unsupported value")
        minimum = _amount(min_purchase_price, "min_purchase_price")
        maximum = _amount(max_purchase_price, "max_purchase_price")
        repairs = _amount(max_repair_budget, "max_repair_budget")
        ltv = _amount(max_ltv_ratio, "max_ltv_ratio")
        if maximum < minimum or ltv > 1:
            raise ValueError("purchase range or max_ltv_ratio is invalid")
        if not all(isinstance(flag, bool) for flag in (cash_capacity_proof_reviewed, terms_reviewed, consent_to_receive_deal_summaries, active)):
            raise ValueError("verification, consent and active flags must be booleans")

        updated = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute("""
                INSERT INTO buyer_buyboxes (
                    tenant_id, user_id, buyer_id, states_json, zip_prefixes_json,
                    property_types_json, min_purchase_price, max_purchase_price,
                    max_repair_budget, max_ltv_ratio, cash_proof_reviewed, proof_reference,
                    proof_verified_at, proof_expires_at, terms_reviewed,
                    consent_to_receive_deal_summaries, active, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (tenant_id, user_id, buyer_id) DO UPDATE SET
                    states_json=excluded.states_json,
                    zip_prefixes_json=excluded.zip_prefixes_json,
                    property_types_json=excluded.property_types_json,
                    min_purchase_price=excluded.min_purchase_price,
                    max_purchase_price=excluded.max_purchase_price,
                    max_repair_budget=excluded.max_repair_budget,
                    max_ltv_ratio=excluded.max_ltv_ratio,
                    cash_proof_reviewed=excluded.cash_proof_reviewed,
                    proof_reference=excluded.proof_reference,
                    proof_verified_at=excluded.proof_verified_at,
                    proof_expires_at=excluded.proof_expires_at,
                    terms_reviewed=excluded.terms_reviewed,
                    consent_to_receive_deal_summaries=excluded.consent_to_receive_deal_summaries,
                    active=excluded.active,
                    updated_at=excluded.updated_at
            """, (
                tenant_id, user_id, buyer_id, json.dumps(states_clean),
                json.dumps(zips_clean), json.dumps(types_clean), minimum, maximum,
                repairs, ltv, int(cash_capacity_proof_reviewed), proof_reference.strip(),
                verified.isoformat(), expires.isoformat(), int(terms_reviewed),
                int(consent_to_receive_deal_summaries), int(active), updated,
            ))
        return {"buyer_id": buyer_id, "tenant_id": tenant_id, "user_id": user_id, "saved": True}

    def match_buyers(
        self,
        *,
        tenant_id: str,
        user_id: str,
        state: str,
        zip_code: str,
        property_type: str,
        purchase_price: float,
        repair_estimate: float,
        after_repair_value: float,
        now: str | None = None,
    ) -> dict[str, Any]:
        self._scope(tenant_id, user_id)
        state_clean = str(state).strip().upper()
        zip_clean = str(zip_code).strip()
        type_clean = str(property_type).strip().lower()
        if not re.fullmatch(r"[A-Z]{2}", state_clean) or not re.fullmatch(r"\d{5}", zip_clean):
            raise ValueError("valid state and five-digit ZIP are required")
        if type_clean not in PROPERTY_TYPES:
            raise ValueError("unsupported property_type")
        price = _amount(purchase_price, "purchase_price")
        repairs = _amount(repair_estimate, "repair_estimate")
        arv = _amount(after_repair_value, "after_repair_value")
        if arv <= 0:
            raise ValueError("after_repair_value must be greater than zero")
        current = _timestamp(now, "now") if now else datetime.now(timezone.utc)
        combined_ltv = (price + repairs) / arv

        with self._connect() as conn:
            rows = conn.execute("""
                SELECT * FROM buyer_buyboxes
                WHERE tenant_id = ? AND user_id = ? AND active = 1
                ORDER BY buyer_id
            """, (tenant_id, user_id)).fetchall()

        matches = []
        held = 0
        reviewed_buyer_count = 0
        for row in rows:
            proof_verified = _timestamp(row["proof_verified_at"], "proof_verified_at")
            proof_expires = _timestamp(row["proof_expires_at"], "proof_expires_at")
            if (
                not row["cash_proof_reviewed"]
                or not row["terms_reviewed"]
                or not row["consent_to_receive_deal_summaries"]
                or proof_verified > current
                or proof_expires <= current
            ):
                held += 1
                continue
            reviewed_buyer_count += 1
            states = json.loads(row["states_json"])
            prefixes = json.loads(row["zip_prefixes_json"])
            types = json.loads(row["property_types_json"])
            zip_fit = not prefixes or any(zip_clean.startswith(prefix) for prefix in prefixes)
            price_fit = row["min_purchase_price"] <= price <= row["max_purchase_price"]
            repair_fit = repairs <= row["max_repair_budget"]
            ltv_fit = combined_ltv <= row["max_ltv_ratio"]
            if state_clean in states and zip_fit and type_clean in types and price_fit and repair_fit and ltv_fit:
                matches.append({
                    "buyer_id": row["buyer_id"],
                    "evidence": {
                        "market_fit": True,
                        "property_type_fit": True,
                        "purchase_price_fit": True,
                        "repair_budget_fit": True,
                        "ltv_fit": True,
                        "cash_capacity_proof_reviewed": True,
                        "proof_reference": row["proof_reference"],
                        "proof_expires_at": row["proof_expires_at"],
                        "terms_reviewed": True,
                        "deal_summary_consent": True,
                    },
                })
        return {
            "tenant_id": tenant_id,
            "user_id": user_id,
            "match_count": len(matches),
            "reviewed_buyer_count": reviewed_buyer_count,
            "held_unverified_or_expired_count": held,
            "matches": matches,
            "no_contact_details_returned": True,
            "human_approval_required": True,
            "external_actions_enabled": False,
        }



def apply_verified_buyer_matches(lead: dict[str, Any], match_result: dict[str, Any], *, tenant_id: str, user_id: str) -> dict[str, Any]:
    """Bind only this registry's verified match result into underwriting evidence."""
    if not isinstance(lead, dict) or not isinstance(match_result, dict):
        raise ValueError("lead and match_result must be objects")
    if match_result.get("tenant_id") != tenant_id or match_result.get("user_id") != user_id:
        raise ValueError("buyer match result scope does not match the underwriting owner")
    if match_result.get("no_contact_details_returned") is not True:
        raise ValueError("buyer match result is not privacy-minimized")
    if match_result.get("human_approval_required") is not True or match_result.get("external_actions_enabled") is not False:
        raise ValueError("buyer match result must remain human-gated with external actions disabled")
    matches = match_result.get("matches")
    if not isinstance(matches, list):
        raise ValueError("buyer match result must include a matches list")
    if any(
        not isinstance(item, dict)
        or not isinstance(item.get("buyer_id"), str)
        or not isinstance(item.get("evidence"), dict)
        or item["evidence"].get("cash_capacity_proof_reviewed") is not True
        or item["evidence"].get("deal_summary_consent") is not True
        or item["evidence"].get("terms_reviewed") is not True
        for item in matches
    ):
        raise ValueError("buyer match evidence is incomplete")
    result = dict(lead)
    result["identified_vetted_buyers"] = int(match_result.get("reviewed_buyer_count", 0))
    result["verified_buyer_matches"] = len(matches)
    result["buyer_match_evidence_verified"] = bool(matches)
    result["verified_buyer_match_ids"] = [item["buyer_id"] for item in matches]
    return result
