"""Independent deterministic pre-trade Risk Guardian for paper-only execution.

This module performs no network access and never submits orders. Callers must
record the returned decision receipt and pass allowed intents to PaperBroker.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
from typing import Mapping


@dataclass(frozen=True)
class RiskPolicy:
    version: str = "dreamco.risk-policy.v1"
    max_daily_loss_fraction: float = 0.015
    max_total_drawdown_fraction: float = 0.03
    max_order_notional: float = 5_000.0
    max_position_notional: float = 5_000.0
    max_gross_exposure_fraction: float = 1.0
    max_single_position_fraction: float = 0.25
    max_orders_per_window: int = 5
    order_window_seconds: int = 60
    max_quote_age_seconds: int = 30
    max_future_quote_seconds: int = 2
    max_price_deviation_fraction: float = 0.05
    fee_bps: float = 1.0
    allow_short: bool = False

    def __post_init__(self) -> None:
        if type(self.allow_short) is not bool:
            raise ValueError("allow_short must be a boolean")
        if not isinstance(self.version, str) or not self.version.strip():
            raise ValueError("risk policy version is required")
        float_fields = (
            "max_daily_loss_fraction",
            "max_total_drawdown_fraction",
            "max_order_notional",
            "max_position_notional",
            "max_gross_exposure_fraction",
            "max_single_position_fraction",
            "max_price_deviation_fraction",
            "fee_bps",
        )
        for field in float_fields:
            try:
                value = float(getattr(self, field))
            except (TypeError, ValueError, OverflowError):
                raise ValueError(f"{field} must be a finite number") from None
            if not math.isfinite(value):
                raise ValueError(f"{field} must be a finite number")
            object.__setattr__(self, field, value)
        fractions = (
            self.max_daily_loss_fraction,
            self.max_total_drawdown_fraction,
            self.max_single_position_fraction,
            self.max_price_deviation_fraction,
        )
        if any(not 0 < value < 1 for value in fractions):
            raise ValueError("risk fractions must be finite and between zero and one")
        if self.max_gross_exposure_fraction <= 0:
            raise ValueError("max_gross_exposure_fraction must be finite and positive")
        if self.max_order_notional <= 0:
            raise ValueError("max_order_notional must be finite and positive")
        if self.max_position_notional <= 0:
            raise ValueError("max_position_notional must be finite and positive")
        if self.fee_bps < 0:
            raise ValueError("fee_bps must be finite and non-negative")
        for field in (
            "max_orders_per_window",
            "order_window_seconds",
            "max_quote_age_seconds",
            "max_future_quote_seconds",
        ):
            value = getattr(self, field)
            if type(value) is not int:
                raise ValueError(f"{field} must be an integer")
        if self.max_orders_per_window < 1 or self.order_window_seconds < 1:
            raise ValueError("order-rate limits must be positive")
        if self.max_quote_age_seconds < 0 or self.max_future_quote_seconds < 0:
            raise ValueError("quote-age limits cannot be negative")



@dataclass(frozen=True)
class OrderIntent:
    order_id: str
    symbol: str
    side: str
    quantity: float
    reference_price: float
    timestamp: str
    quote_timestamp: str


@dataclass(frozen=True)
class RiskContext:
    cash: float
    positions: Mapping[str, float]
    mark_prices: Mapping[str, float]
    session_start_equity: float
    high_watermark: float
    recent_order_timestamps: tuple[str, ...] = ()
    known_order_ids: tuple[str, ...] = ()
    market_open: bool = True
    account_reconciled: bool = True
    kill_switch: bool = False


@dataclass(frozen=True)
class RiskDecision:
    allowed: bool
    reason_code: str
    policy_version: str
    metrics: Mapping[str, float | int | str | bool]
    evidence_sha256: str

    def to_dict(self) -> dict:
        return asdict(self)


def _parse_timestamp(value: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("timestamp is required")
    parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamps must include an explicit timezone")
    return parsed.astimezone(timezone.utc)


class RiskGuardian:
    """Pure pre-trade policy evaluator; no model, network, or broker authority."""

    def __init__(self, policy: RiskPolicy | None = None) -> None:
        self.policy = policy or RiskPolicy()

    def evaluate_order(self, intent: OrderIntent, context: RiskContext) -> RiskDecision:
        policy = self.policy
        metrics: dict[str, float | int | str | bool] = {}

        def decide(allowed: bool, reason: str) -> RiskDecision:
            payload = {
                "intent": asdict(intent),
                "context": {
                    "cash": context.cash,
                    "positions": dict(context.positions) if isinstance(context.positions, Mapping) else repr(context.positions),
                    "mark_prices": dict(context.mark_prices) if isinstance(context.mark_prices, Mapping) else repr(context.mark_prices),
                    "session_start_equity": context.session_start_equity,
                    "high_watermark": context.high_watermark,
                    "recent_order_timestamps": list(context.recent_order_timestamps) if isinstance(context.recent_order_timestamps, (tuple, list)) else repr(context.recent_order_timestamps),
                    "known_order_ids": list(context.known_order_ids) if isinstance(context.known_order_ids, (tuple, list)) else repr(context.known_order_ids),
                    "market_open": context.market_open,
                    "account_reconciled": context.account_reconciled,
                    "kill_switch": context.kill_switch,
                },
                "policy": asdict(policy),
                "allowed": allowed,
                "reason_code": reason,
                "metrics": metrics,
            }
            digest = hashlib.sha256(
                json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
            ).hexdigest()
            return RiskDecision(allowed, reason, policy.version, dict(metrics), digest)

        if not isinstance(intent, OrderIntent) or not isinstance(context, RiskContext):
            raise TypeError("OrderIntent and RiskContext are required")
        if not all(type(value) is bool for value in (context.market_open, context.account_reconciled, context.kill_switch)):
            return decide(False, "invalid_context_flags")
        if not isinstance(context.positions, Mapping) or not isinstance(context.mark_prices, Mapping):
            return decide(False, "invalid_context_mappings")
        if not isinstance(intent.order_id, str) or not isinstance(intent.symbol, str) or not isinstance(intent.side, str):
            return decide(False, "invalid_order_identity")
        if not isinstance(context.recent_order_timestamps, (tuple, list)) or not isinstance(context.known_order_ids, (tuple, list)):
            return decide(False, "invalid_context_history")
        if context.kill_switch:
            return decide(False, "kill_switch_active")
        if not context.market_open:
            return decide(False, "market_closed_or_halted")
        if not context.account_reconciled:
            return decide(False, "account_state_unreconciled")
        if intent.order_id in context.known_order_ids:
            return decide(False, "duplicate_order_id")

        symbol = str(intent.symbol).strip().upper()
        side = str(intent.side).strip().lower()
        try:
            quantity = float(intent.quantity)
            price = float(intent.reference_price)
            cash = float(context.cash)
            session_start = float(context.session_start_equity)
            high_watermark = float(context.high_watermark)
        except (TypeError, ValueError, OverflowError):
            return decide(False, "invalid_numeric_input")
        if not intent.order_id.strip() or not symbol or side not in {"buy", "sell"}:
            return decide(False, "invalid_order_identity")
        if not all(math.isfinite(value) for value in (quantity, price, cash, session_start, high_watermark)):
            return decide(False, "non_finite_risk_input")
        if quantity <= 0 or price <= 0 or cash < 0 or session_start <= 0 or high_watermark <= 0:
            return decide(False, "non_positive_risk_input")

        try:
            now = _parse_timestamp(intent.timestamp)
            quote_time = _parse_timestamp(intent.quote_timestamp)
        except (TypeError, ValueError, OverflowError):
            return decide(False, "invalid_or_timezone_naive_timestamp")
        quote_age = (now - quote_time).total_seconds()
        metrics["quote_age_seconds"] = round(quote_age, 6)
        if quote_age < -policy.max_future_quote_seconds:
            return decide(False, "future_quote_timestamp")
        if quote_age > policy.max_quote_age_seconds:
            return decide(False, "stale_market_quote")

        positions: dict[str, float] = {}
        marks: dict[str, float] = {}
        for raw_symbol, raw_quantity in context.positions.items():
            key = str(raw_symbol).strip().upper()
            try:
                value = float(raw_quantity)
            except (TypeError, ValueError, OverflowError):
                return decide(False, "invalid_position_quantity")
            if not key or not math.isfinite(value):
                return decide(False, "invalid_position_quantity")
            positions[key] = value
        for raw_symbol, raw_price in context.mark_prices.items():
            key = str(raw_symbol).strip().upper()
            try:
                value = float(raw_price)
            except (TypeError, ValueError, OverflowError):
                return decide(False, "invalid_mark_price")
            if not key or not math.isfinite(value) or value <= 0:
                return decide(False, "invalid_mark_price")
            marks[key] = value
        if any(abs(value) > 1e-12 and key not in marks for key, value in positions.items()):
            return decide(False, "missing_position_mark")
        if symbol not in marks:
            return decide(False, "missing_order_symbol_mark")

        mark_price = marks[symbol]
        deviation = abs(price - mark_price) / mark_price
        metrics["price_deviation_fraction"] = round(deviation, 8)
        if deviation > policy.max_price_deviation_fraction:
            return decide(False, "price_outside_collar")

        current_position = positions.get(symbol, 0.0)
        projected_position = current_position + quantity if side == "buy" else current_position - quantity
        if not policy.allow_short and projected_position < -1e-9:
            return decide(False, "short_position_not_permitted")
        order_notional = quantity * price
        projected_position_notional = abs(projected_position) * mark_price
        metrics["order_notional"] = round(order_notional, 6)
        metrics["projected_position_notional"] = round(projected_position_notional, 6)
        if order_notional > policy.max_order_notional + 1e-9:
            return decide(False, "max_order_notional_exceeded")
        if projected_position_notional > policy.max_position_notional + 1e-9:
            return decide(False, "max_position_notional_exceeded")

        current_equity = cash
        current_gross = 0.0
        for key, held_quantity in positions.items():
            if abs(held_quantity) < 1e-12:
                continue
            current_equity += held_quantity * marks[key]
            current_gross += abs(held_quantity) * marks[key]
        if not math.isfinite(current_equity) or current_equity <= 0:
            return decide(False, "invalid_or_non_positive_equity")
        projected_positions = dict(positions)
        projected_positions[symbol] = projected_position
        projected_gross = sum(abs(held) * marks[key] for key, held in projected_positions.items() if abs(held) >= 1e-12)
        estimated_fee = order_notional * policy.fee_bps / 10_000.0
        projected_equity = current_equity - estimated_fee
        if projected_equity <= 0:
            return decide(False, "projected_equity_non_positive")

        daily_loss = max(0.0, (session_start - projected_equity) / session_start)
        total_drawdown = max(0.0, (high_watermark - projected_equity) / high_watermark)
        gross_exposure = projected_gross / projected_equity
        single_position_fraction = projected_position_notional / projected_equity
        risk_reducing = (
            abs(projected_position) < abs(current_position) - 1e-12
            and projected_gross <= current_gross + 1e-9
        )
        metrics.update({
            "current_equity": round(current_equity, 6),
            "projected_equity": round(projected_equity, 6),
            "daily_loss_fraction": round(daily_loss, 8),
            "total_drawdown_fraction": round(total_drawdown, 8),
            "gross_exposure_fraction": round(gross_exposure, 8),
            "single_position_fraction": round(single_position_fraction, 8),
            "risk_reducing_exit": risk_reducing,
        })
        if daily_loss >= policy.max_daily_loss_fraction and not risk_reducing:
            return decide(False, "daily_loss_limit_reached")
        if total_drawdown >= policy.max_total_drawdown_fraction and not risk_reducing:
            return decide(False, "total_drawdown_limit_reached")
        if gross_exposure > policy.max_gross_exposure_fraction + 1e-9 and not risk_reducing:
            return decide(False, "gross_exposure_limit_exceeded")
        if single_position_fraction > policy.max_single_position_fraction + 1e-9 and not risk_reducing:
            return decide(False, "single_position_concentration_exceeded")

        try:
            recent = [_parse_timestamp(value) for value in context.recent_order_timestamps]
        except (TypeError, ValueError, OverflowError):
            return decide(False, "invalid_order_rate_history")
        active_orders = sum(
            1 for timestamp in recent
            if 0 <= (now - timestamp).total_seconds() <= policy.order_window_seconds
        )
        metrics["orders_in_rate_window"] = active_orders
        if active_orders >= policy.max_orders_per_window and not risk_reducing:
            return decide(False, "order_rate_limit_exceeded")

        return decide(True, "allow_risk_reducing_exit" if risk_reducing else "allow")
