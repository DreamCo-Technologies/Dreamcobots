"""Shared, fail-closed evidence and price-history primitives for Watchtower lanes."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
import hashlib, json, math, sqlite3, statistics
from pathlib import Path
from typing import Any

SUPPORTED_LANES = frozenset({"shopping", "sports_ev", "hustles", "free_resources", "public_benefits", "community_support", "workforce", "government_contracts", "grants_and_funding", "credit", "inventor_support"})

def parse_utc(value: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("A timestamp with an explicit UTC offset is required.")
    try: parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc: raise ValueError("Timestamp must be valid ISO-8601.") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Naive timestamps are not accepted.")
    return parsed.astimezone(timezone.utc)

def canonical_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)

class OpportunityLedger:
    """Lane-tagged SQLite evidence and retail price history; no transaction execution."""
    def __init__(self, db_path: str | Path = "artifacts/telemetry/watchtower_opportunities.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()
    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn
    def _initialize(self):
        with self._connect() as conn:
            table = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='opportunity_receipts'").fetchone()
            if table and "'hustles'" not in (table[0] or ""):
                # Migrate legacy two-lane constraint without discarding existing receipts.
                conn.execute("ALTER TABLE opportunity_receipts RENAME TO opportunity_receipts_legacy")
                conn.execute("""CREATE TABLE opportunity_receipts (
                    receipt_id TEXT PRIMARY KEY, lane TEXT NOT NULL CHECK(lane IN
                    ('shopping','sports_ev','hustles','free_resources','public_benefits','community_support',
                     'workforce','government_contracts','grants_and_funding','credit','inventor_support')),
                    created_at TEXT NOT NULL, payload_json TEXT NOT NULL, sha256_hash TEXT NOT NULL)""")
                conn.execute("""INSERT INTO opportunity_receipts
                    (receipt_id,lane,created_at,payload_json,sha256_hash)
                    SELECT receipt_id,lane,created_at,payload_json,sha256_hash
                    FROM opportunity_receipts_legacy""")
                conn.execute("DROP TABLE opportunity_receipts_legacy")
            else:
                conn.execute("""CREATE TABLE IF NOT EXISTS opportunity_receipts (
                    receipt_id TEXT PRIMARY KEY, lane TEXT NOT NULL CHECK(lane IN
                    ('shopping','sports_ev','hustles','free_resources','public_benefits','community_support',
                     'workforce','government_contracts','grants_and_funding','credit','inventor_support')),
                    created_at TEXT NOT NULL, payload_json TEXT NOT NULL, sha256_hash TEXT NOT NULL)""")
            conn.execute("""CREATE TABLE IF NOT EXISTS shopping_price_history (
                observation_id TEXT PRIMARY KEY, retailer TEXT NOT NULL, item_key TEXT NOT NULL,
                currency TEXT NOT NULL, base_unit TEXT NOT NULL, unit_price REAL NOT NULL CHECK(unit_price > 0),
                observed_at TEXT NOT NULL, source_id TEXT NOT NULL)""")
            conn.execute("""CREATE INDEX IF NOT EXISTS idx_shopping_price_history_lookup
                ON shopping_price_history(retailer,item_key,currency,base_unit,observed_at)""")
    def record_receipt(self, lane: str, payload: dict[str, Any], created_at: str | None = None) -> str:
        if lane not in SUPPORTED_LANES: raise ValueError("Unknown opportunity lane.")
        timestamp = parse_utc(created_at).isoformat() if created_at else datetime.now(timezone.utc).isoformat()
        serialized = canonical_json({"schema":"dreamco.opportunity_receipt.v1","lane":lane,"created_at":timestamp,"payload":payload})
        digest = hashlib.sha256(serialized.encode()).hexdigest()
        receipt_id = f"{lane}_{digest}"
        with self._connect() as conn:
            conn.execute("INSERT OR IGNORE INTO opportunity_receipts VALUES (?,?,?,?,?)",
                         (receipt_id,lane,timestamp,serialized,digest))
        return receipt_id
    def record_price(self, *, retailer, item_key, currency, base_unit, unit_price, observed_at, source_id) -> str:
        timestamp = parse_utc(observed_at).isoformat()
        if not all(isinstance(v,str) and v.strip() for v in (retailer,item_key,currency,base_unit,source_id)):
            raise ValueError("Retailer, item key, currency, base unit and source ID are required.")
        if isinstance(unit_price,bool) or not isinstance(unit_price,(int,float)) or not math.isfinite(unit_price) or unit_price <= 0:
            raise ValueError("Unit price must be positive.")
        payload={"retailer":retailer,"item_key":item_key,"currency":currency.upper(),"base_unit":base_unit,
                 "unit_price":float(unit_price),"observed_at":timestamp,"source_id":source_id}
        oid=hashlib.sha256(canonical_json(payload).encode()).hexdigest()
        with self._connect() as conn:
            conn.execute("INSERT OR IGNORE INTO shopping_price_history VALUES (?,?,?,?,?,?,?,?)",
                         (oid,retailer,item_key,currency.upper(),base_unit,float(unit_price),timestamp,source_id))
        return oid
    def rolling_price_stats(self, *, retailer,item_key,currency,base_unit,as_of,window_days=90):
        if isinstance(window_days,bool) or not isinstance(window_days,int) or not 1 <= window_days <= 365:
            raise ValueError("window_days must be between 1 and 365.")
        end=parse_utc(as_of); start=end-timedelta(days=window_days)
        with self._connect() as conn:
            rows=conn.execute("""SELECT unit_price,substr(observed_at,1,10) FROM shopping_price_history
                WHERE retailer=? AND item_key=? AND currency=? AND base_unit=?
                AND observed_at>=? AND observed_at<=?""",
                (retailer,item_key,currency.upper(),base_unit,start.isoformat(),end.isoformat())).fetchall()
        prices=[float(row[0]) for row in rows]
        days={row[1] for row in rows}
        return {"observations":len(prices),"distinct_days":len(days),
                "average_unit_price":sum(prices)/len(prices) if prices else 0.0,
                "median_unit_price":statistics.median(prices) if prices else 0.0,
                "minimum_unit_price":min(prices) if prices else 0.0,
                "maximum_unit_price":max(prices) if prices else 0.0}
    def list_receipts(self,lane,limit=100):
        if lane not in {"shopping","sports_ev"}: raise ValueError("Unknown opportunity lane.")
        if isinstance(limit,bool) or not isinstance(limit,int) or not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000.")
        with self._connect() as conn:
            rows=conn.execute("SELECT receipt_id,created_at,payload_json,sha256_hash FROM opportunity_receipts WHERE lane=? ORDER BY created_at DESC LIMIT ?",(lane,limit)).fetchall()
        return [{"receipt_id":r[0],"created_at":r[1],"payload":json.loads(r[2]),"sha256_hash":r[3]} for r in rows]
