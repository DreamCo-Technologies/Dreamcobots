"""Fail-closed, paper-only intraday risk engine. No broker or market-data connection."""
from __future__ import annotations
import hashlib, json, sqlite3
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from decimal import Decimal, ROUND_DOWN
from pathlib import Path
from typing import Any
D = Decimal
ZERO = D("0")

class TradingGuardError(ValueError):
    """A deterministic trading safety control rejected the request."""

@dataclass(frozen=True)
class RiskPolicy:
    max_risk_per_trade_pct: Decimal = D("0.01")
    max_daily_loss_pct: Decimal = D("0.02")
    max_position_notional_pct: Decimal = D("0.20")
    max_spread_bps: Decimal = D("25")
    max_quote_age_seconds: int = 30
    max_open_positions: int = 5
    live_execution_enabled: bool = False
    def __post_init__(self):
        for field in ("max_risk_per_trade_pct", "max_daily_loss_pct", "max_position_notional_pct"):
            value = getattr(self, field)
            if not value.is_finite() or value <= ZERO or value > D("1"):
                raise TradingGuardError("invalid_policy:" + field)
        if self.max_spread_bps <= ZERO or self.max_quote_age_seconds <= 0 or self.max_open_positions <= 0:
            raise TradingGuardError("invalid_policy:market_limits")
        if self.live_execution_enabled:
            raise TradingGuardError("live_execution_is_not_supported_by_paper_engine")

@dataclass(frozen=True)
class Quote:
    symbol: str
    bid: Decimal
    ask: Decimal
    observed_at: datetime
    source: str

@dataclass(frozen=True)
class OrderRequest:
    symbol: str
    side: str
    quantity: Decimal
    entry_price: Decimal
    stop_price: Decimal
    equity: Decimal
    daily_realized_pnl: Decimal
    open_positions: int
    quote: Quote
    idempotency_key: str

@dataclass(frozen=True)
class OrderDecision:
    approved: bool
    status: str
    approved_quantity: Decimal
    risk_amount: Decimal
    notional: Decimal
    reason: str

def dec(value: Any, field: str) -> Decimal:
    try: result = D(str(value))
    except Exception as exc: raise TradingGuardError("invalid_number:" + field) from exc
    if not result.is_finite(): raise TradingGuardError("non_finite_number:" + field)
    return result

def utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None: raise TradingGuardError("timestamp_must_be_timezone_aware")
    return value.astimezone(timezone.utc)

def evaluate_order(r: OrderRequest, p: RiskPolicy, now: datetime | None = None) -> OrderDecision:
    symbol = r.symbol.strip().upper()
    if not symbol or len(symbol) > 20 or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-" for c in symbol): raise TradingGuardError("invalid_symbol")
    if r.quote.symbol.strip().upper() != symbol: raise TradingGuardError("quote_symbol_mismatch")
    if r.side not in {"BUY", "SELL_SHORT"}: raise TradingGuardError("unsupported_side")
    if not r.idempotency_key or len(r.idempotency_key) < 16: raise TradingGuardError("idempotency_key_required")
    qty, entry, stop, equity = (dec(r.quantity,"quantity"), dec(r.entry_price,"entry_price"), dec(r.stop_price,"stop_price"), dec(r.equity,"equity"))
    bid, ask, pnl = dec(r.quote.bid,"bid"), dec(r.quote.ask,"ask"), dec(r.daily_realized_pnl,"daily_realized_pnl")
    if min(qty, entry, stop, equity, bid, ask) <= ZERO: raise TradingGuardError("positive_values_required")
    if r.open_positions < 0 or r.open_positions >= p.max_open_positions: return OrderDecision(False,"HALTED",ZERO,ZERO,ZERO,"open_position_limit")
    if pnl <= -(equity * p.max_daily_loss_pct): return OrderDecision(False,"HALTED",ZERO,ZERO,ZERO,"daily_loss_limit")
    if not r.quote.source.strip(): raise TradingGuardError("quote_source_required")
    age = (utc(now or datetime.now(timezone.utc)) - utc(r.quote.observed_at)).total_seconds()
    if age < 0 or age > p.max_quote_age_seconds: return OrderDecision(False,"REJECTED",ZERO,ZERO,ZERO,"stale_or_future_quote")
    if ask < bid: raise TradingGuardError("crossed_quote")
    spread = ((ask-bid)/((ask+bid)/D("2")))*D("10000")
    if spread > p.max_spread_bps: return OrderDecision(False,"REJECTED",ZERO,ZERO,ZERO,"spread_limit")
    if (r.side == "BUY" and stop >= entry) or (r.side == "SELL_SHORT" and stop <= entry): raise TradingGuardError("invalid_stop_direction")
    risk_qty = ((equity*p.max_risk_per_trade_pct)/abs(entry-stop)).to_integral_value(rounding=ROUND_DOWN)
    notional_qty = ((equity*p.max_position_notional_pct)/entry).to_integral_value(rounding=ROUND_DOWN)
    approved = min(qty,risk_qty,notional_qty)
    if approved < 1: return OrderDecision(False,"REJECTED",ZERO,ZERO,ZERO,"risk_or_notional_budget_too_small")
    return OrderDecision(True,"PAPER_APPROVED",approved,approved*abs(entry-stop),approved*entry,"within_paper_risk_limits")

class PaperTradingEngine:
    """SQLite paper-order ledger; risk state is calculated from its own records."""
    def __init__(self, database: str | Path = ":memory:", policy: RiskPolicy | None = None):
        self.policy = policy or RiskPolicy()
        self.db = sqlite3.connect(str(database), isolation_level=None, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS orders(order_id TEXT PRIMARY KEY,idempotency_key TEXT NOT NULL UNIQUE,symbol TEXT NOT NULL,side TEXT NOT NULL,quantity TEXT NOT NULL,entry_price TEXT NOT NULL,stop_price TEXT NOT NULL,status TEXT NOT NULL,fill_price TEXT,realized_pnl TEXT,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(sequence INTEGER PRIMARY KEY AUTOINCREMENT,event_type TEXT NOT NULL,payload TEXT NOT NULL,previous_hash TEXT NOT NULL,event_hash TEXT NOT NULL UNIQUE,created_at TEXT NOT NULL);
        """)
    def close(self): self.db.close()
    def _event(self, kind: str, payload: dict, at: datetime):
        row=self.db.execute("SELECT event_hash FROM events ORDER BY sequence DESC LIMIT 1").fetchone()
        prev=row[0] if row else "0"*64
        body=json.dumps(payload,sort_keys=True,separators=(",",":"),default=str)
        digest=hashlib.sha256((prev+kind+body).encode()).hexdigest()
        self.db.execute("INSERT INTO events(event_type,payload,previous_hash,event_hash,created_at) VALUES(?,?,?,?,?)",(kind,body,prev,digest,utc(at).isoformat()))
        return digest
    def realized_pnl(self, day: str) -> Decimal:
        rows=self.db.execute("SELECT realized_pnl FROM orders WHERE status='PAPER_CLOSED' AND substr(updated_at,1,10)=?",(day,)).fetchall()
        return sum((D(row[0]) for row in rows),ZERO)
    def submit_paper_order(self, r: OrderRequest, now: datetime | None = None) -> dict:
        at=utc(now or datetime.now(timezone.utc))
        # Serialize idempotency and risk-state reads with the write to prevent
        # concurrent requests from passing stale loss/position snapshots.
        self.db.execute("BEGIN IMMEDIATE")
        try:
            old=self.db.execute("SELECT * FROM orders WHERE idempotency_key=?",(r.idempotency_key,)).fetchone()
            if old:
                self.db.execute("COMMIT")
                return {"status":old["status"],"order_id":old["order_id"],"duplicate":True}
            open_count=int(self.db.execute("SELECT COUNT(*) FROM orders WHERE status IN ('PAPER_PENDING','PAPER_OPEN')").fetchone()[0])
            trusted=replace(r,daily_realized_pnl=self.realized_pnl(at.date().isoformat()),open_positions=open_count)
            decision=evaluate_order(trusted,self.policy,at)
            if not decision.approved:
                self._event("ORDER_REJECTED",{"symbol":r.symbol,"reason":decision.reason,"idempotency_key":r.idempotency_key},at)
                self.db.execute("COMMIT")
                return {"status":decision.status,"reason":decision.reason,"duplicate":False}
            order_id="PAPER-"+hashlib.sha256(r.idempotency_key.encode()).hexdigest()[:20].upper()
            self.db.execute("INSERT INTO orders(order_id,idempotency_key,symbol,side,quantity,entry_price,stop_price,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",(order_id,r.idempotency_key,r.symbol.upper(),r.side,str(decision.approved_quantity),str(r.entry_price),str(r.stop_price),"PAPER_PENDING",at.isoformat(),at.isoformat()))
            self._event("PAPER_ORDER_ACCEPTED",{"order_id":order_id,"symbol":r.symbol.upper(),"side":r.side,"quantity":str(decision.approved_quantity),"risk_amount":str(decision.risk_amount),"notional":str(decision.notional),"idempotency_key":r.idempotency_key},at)
            self.db.execute("COMMIT")
            return {"status":"PAPER_PENDING","order_id":order_id,"quantity":str(decision.approved_quantity),"risk_amount":str(decision.risk_amount),"notional":str(decision.notional),"duplicate":False}
        except Exception:
            self.db.execute("ROLLBACK"); raise
    def record_paper_fill(self, order_id: str, fill_price: Decimal, source: str, now: datetime | None = None) -> dict:
        at=utc(now or datetime.now(timezone.utc)); price=dec(fill_price,"fill_price")
        if price <= 0 or not source.strip(): raise TradingGuardError("fill_price_and_source_required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row=self.db.execute("SELECT * FROM orders WHERE order_id=?",(order_id,)).fetchone()
            if not row or row["status"] != "PAPER_PENDING": raise TradingGuardError("unknown_or_nonpending_order")
            self.db.execute("UPDATE orders SET status='PAPER_OPEN',fill_price=?,updated_at=? WHERE order_id=?",(str(price),at.isoformat(),order_id))
            self._event("PAPER_FILL_RECORDED",{"order_id":order_id,"fill_price":str(price),"source":source},at)
            self.db.execute("COMMIT")
            return {"status":"PAPER_OPEN","order_id":order_id,"fill_price":str(price)}
        except Exception:
            self.db.execute("ROLLBACK"); raise
    def close_paper_position(self, order_id: str, exit_price: Decimal, source: str, now: datetime | None = None) -> dict:
        at=utc(now or datetime.now(timezone.utc)); price=dec(exit_price,"exit_price")
        if price <= 0 or not source.strip(): raise TradingGuardError("exit_price_and_source_required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row=self.db.execute("SELECT * FROM orders WHERE order_id=?",(order_id,)).fetchone()
            if not row or row["status"] != "PAPER_OPEN": raise TradingGuardError("unknown_or_not_open_position")
            qty,fill=D(row["quantity"]),D(row["fill_price"])
            pnl=(price-fill)*qty if row["side"]=="BUY" else (fill-price)*qty
            self.db.execute("UPDATE orders SET status='PAPER_CLOSED',realized_pnl=?,updated_at=? WHERE order_id=?",(str(pnl),at.isoformat(),order_id))
            self._event("PAPER_POSITION_CLOSED",{"order_id":order_id,"exit_price":str(price),"realized_pnl":str(pnl),"source":source},at)
            self.db.execute("COMMIT")
            return {"status":"PAPER_CLOSED","order_id":order_id,"realized_pnl":str(pnl)}
        except Exception:
            self.db.execute("ROLLBACK"); raise
    def verify_event_chain(self) -> bool:
        prev="0"*64
        for row in self.db.execute("SELECT event_type,payload,previous_hash,event_hash FROM events ORDER BY sequence"):
            if row["previous_hash"] != prev or hashlib.sha256((prev+row["event_type"]+row["payload"]).encode()).hexdigest()!=row["event_hash"]: return False
            prev=row["event_hash"]
        return True
    def event_count(self) -> int: return int(self.db.execute("SELECT COUNT(*) FROM events").fetchone()[0])
    def live_execution(self,*args,**kwargs): raise PermissionError("LIVE_EXECUTION_DISABLED: paper engine cannot send broker orders")
