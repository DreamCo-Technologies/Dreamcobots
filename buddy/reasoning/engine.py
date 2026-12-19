from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

from .registry import PIPELINE_PRESETS, StrategySpec, get_strategy

class FailClosedError(RuntimeError):
    def __init__(self, reason: str, receipt: "PipelineReceipt") -> None:
        super().__init__(reason)
        self.receipt = receipt

@dataclass(slots=True)
class ReasoningContext:
    task_id: str
    objective: str
    domain: str = "general"
    constraints: list[str] = field(default_factory=list)
    evidence: dict[str, Any] = field(default_factory=dict)
    token_budget: int = 16000
    require_human_approval_for_writes: bool = True
    human_approved: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

@dataclass(slots=True)
class StepReceipt:
    step_index: int
    strategy_id: str
    passed: bool
    status: str
    confidence: float
    latency_ms: float
    tokens_used: int
    summary: str
    output: dict[str, Any]
    receipt_hash: str

@dataclass(slots=True)
class PipelineReceipt:
    run_id: str
    task_id: str
    domain: str
    status: str
    selected_strategies: list[str]
    steps: list[StepReceipt]
    total_latency_ms: float
    total_tokens_used: int
    final_conclusion: str
    halt_reason: str | None
    master_receipt_hash: str
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

Executor = Callable[[StrategySpec, ReasoningContext, list[StepReceipt]], dict[str, Any]]
_TOKEN_ESTIMATE = {"low":180,"medium":450,"high":950}
_KEYWORDS = {
"bug_fix":("bug","error","traceback","fix","broken","failing","crash","exception","test failure"),
"security_audit":("security","vulnerability","injection","license","pii","secret","auth","threat"),
"model_training_eval":("train","dora","lora","checkpoint","benchmark","eval","dataset","loss"),
"architecture_design":("architecture","design","schema","system","microservice","database","scale"),
"multi_language_race":("rust","swift","python","c++","compiler","language race"),
"robotics_ui_control":("robot","actuator","screen","click","ui","camera","sensor","kinematic"),
"research_synthesis":("research","paper","compare","documentation","source","provenance","study"),
"autonomous_execution":("deploy","pipeline","orchestrate","workflow","execute","automate","production write"),
}
_SECRET_PATTERNS = (re.compile(r"AKIA[0-9A-Z]{16}"),re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),re.compile(r"(?i)sk-(?:live|prod)-[A-Za-z0-9_-]{12,}"))

class BuddyReasoningEngine:
    """Deterministic routing, pluggable strategy execution and append-only SQLite receipts.

    The built-in executor performs governance/preflight checks only. Domain reasoning is
    delegated to an explicitly injected executor; it is never simulated or reported as done.
    """
    def __init__(self, db_path: str | Path = "data/buddy_reasoning_telemetry.db", executor: Executor | None = None) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.executor = executor
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=30000")
        conn.row_factory = sqlite3.Row
        return conn

    def _initialize(self) -> None:
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
            CREATE TABLE IF NOT EXISTS reasoning_runs(
              run_id TEXT PRIMARY KEY, task_id TEXT NOT NULL, domain TEXT NOT NULL,
              status TEXT NOT NULL, selected_strategies TEXT NOT NULL,
              total_latency_ms REAL NOT NULL, total_tokens_used INTEGER NOT NULL,
              final_conclusion TEXT NOT NULL, halt_reason TEXT, master_receipt_hash TEXT NOT NULL,
              created_at REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS reasoning_steps(
              run_id TEXT NOT NULL REFERENCES reasoning_runs(run_id), step_index INTEGER NOT NULL,
              strategy_id TEXT NOT NULL, passed INTEGER NOT NULL, status TEXT NOT NULL,
              confidence REAL NOT NULL, latency_ms REAL NOT NULL, tokens_used INTEGER NOT NULL,
              summary TEXT NOT NULL, output_json TEXT NOT NULL, receipt_hash TEXT NOT NULL,
              PRIMARY KEY(run_id,step_index));
            CREATE INDEX IF NOT EXISTS idx_reasoning_steps_strategy ON reasoning_steps(strategy_id);
            """)

    def classify_domain(self, objective: str, explicit_domain: str | None = None) -> str:
        if explicit_domain and explicit_domain != "general" and explicit_domain in PIPELINE_PRESETS:
            return explicit_domain
        text = objective.casefold()
        scores = {d: sum(k in text for k in keys) for d, keys in _KEYWORDS.items()}
        best = max(scores, key=scores.get)
        return best if scores[best] else "general"

    def select_pipeline(self, context: ReasoningContext, explicit_strategies: list[str] | None = None) -> list[StrategySpec]:
        ids = explicit_strategies or PIPELINE_PRESETS[self.classify_domain(context.objective, context.domain)]
        if not ids:
            raise ValueError("Reasoning pipeline cannot be empty")
        specs = [get_strategy(s) for s in ids]
        if context.metadata.get("mutates_production") and context.require_human_approval_for_writes and not context.human_approved:
            if not any(s.strategy_id == "RS-099" for s in specs):
                specs.insert(len(specs) - (1 if specs[-1].strategy_id == "RS-100" else 0), get_strategy("RS-099"))
        if len({s.strategy_id for s in specs}) != len(specs):
            raise ValueError("Duplicate strategies are not allowed in a pipeline")
        if specs[-1].strategy_id != "RS-100":
            specs.append(get_strategy("RS-100"))
        return specs

    def execute(self, context: ReasoningContext, explicit_strategies: list[str] | None = None, raise_on_fail_closed: bool = False) -> PipelineReceipt:
        if not context.task_id.strip() or not context.objective.strip():
            raise ValueError("task_id and objective must be non-empty")
        if context.token_budget < 1:
            raise ValueError("token_budget must be positive")
        started = time.perf_counter()
        run_id = "run_" + uuid.uuid4().hex
        domain = self.classify_domain(context.objective, context.domain)
        pipeline = self.select_pipeline(context, explicit_strategies)
        steps: list[StepReceipt] = []
        used = 0
        status, halt_reason = "PASSED", None
        for index, spec in enumerate(pipeline):
            estimate = _TOKEN_ESTIMATE[spec.token_tier]
            if used + estimate > context.token_budget:
                status, halt_reason = "BUDGET_EXCEEDED", f"Budget would be exceeded before {spec.strategy_id}"
                break
            tick = time.perf_counter()
            result = self._preflight(spec, context, steps)
            if result is None:
                if self.executor is None:
                    result = {"passed":False,"status":"NO_EXECUTOR","confidence":0.0,"tokens_used":0,
                              "summary":f"{spec.strategy_id} requires a configured reasoning executor; no reasoning was claimed.",
                              "output":{"requires_executor":True}}
                else:
                    result = self.executor(spec, context, list(steps))
            latency = round((time.perf_counter()-tick)*1000, 3)
            passed = result.get("passed") is True
            confidence = float(result.get("confidence", 0.0))
            tokens = int(result.get("tokens_used", 0))
            if not 0 <= confidence <= 1 or tokens < 0:
                result = {"passed":False,"status":"INVALID_EXECUTOR_RESULT","confidence":0.0,"tokens_used":0,
                          "summary":"Executor returned invalid confidence or token accounting.","output":{}}
                passed = False; confidence = 0.0; tokens = 0
            if used + tokens > context.token_budget:
                status, halt_reason = "BUDGET_EXCEEDED", f"Executor exceeded token budget at {spec.strategy_id}"
                break
            used += tokens
            summary = str(result.get("summary",""))[:2000]
            output = result.get("output",{})
            if not isinstance(output,dict):
                output = {"value":output}
            payload = {"run_id":run_id,"step_index":index,"strategy_id":spec.strategy_id,"passed":passed,
                       "status":result.get("status","PASSED" if passed else "FAILED"),"confidence":confidence,
                       "latency_ms":latency,"tokens_used":tokens,"summary":summary,"output":output}
            digest = self._hash(payload)
            step = StepReceipt(index,spec.strategy_id,passed,payload["status"],confidence,latency,tokens,summary,output,digest)
            steps.append(step)
            if not passed and spec.risk_level in {"high","critical"} or (not passed and spec.strategy_id == "RS-100"):
                status, halt_reason = "HALTED_FAIL_CLOSED", summary or f"{spec.strategy_id} rejected execution"
                break
            if not passed:
                status, halt_reason = "FAILED", summary or f"{spec.strategy_id} failed"
                break
        elapsed = round((time.perf_counter()-started)*1000,3)
        conclusion = steps[-1].summary if status == "PASSED" and steps else f"{status}: {halt_reason or 'No strategy executed'}"
        master = self._hash({"run_id":run_id,"task_id":context.task_id,"status":status,"steps":[s.receipt_hash for s in steps]})
        receipt = PipelineReceipt(run_id,context.task_id,domain,status,[s.strategy_id for s in pipeline],steps,elapsed,used,conclusion,halt_reason,master)
        self._persist(receipt)
        if status == "HALTED_FAIL_CLOSED" and raise_on_fail_closed:
            raise FailClosedError(halt_reason or "Fail-closed halt",receipt)
        return receipt

    def _preflight(self, spec: StrategySpec, ctx: ReasoningContext, prior: list[StepReceipt]) -> dict[str, Any] | None:
        if spec.strategy_id == "RS-100":
            failures = [s.strategy_id for s in prior if not s.passed]
            return {"passed":not failures,"status":"PASSED" if not failures else "HALTED_FAIL_CLOSED",
                    "confidence":1.0,"tokens_used":0,"summary":"All executed gates passed." if not failures else f"Prior failures: {failures}",
                    "output":{"failed_steps":failures}}
        if spec.strategy_id == "RS-099" and ctx.metadata.get("mutates_production") and ctx.require_human_approval_for_writes and not ctx.human_approved:
            return {"passed":False,"status":"APPROVAL_REQUIRED","confidence":1.0,"tokens_used":0,
                    "summary":"Explicit human approval is required before production writes.","output":{"awaiting_human_approval":True}}
        if spec.strategy_id == "RS-095":
            blob = json.dumps(ctx.evidence,sort_keys=True,default=str)
            hits = [p.pattern for p in _SECRET_PATTERNS if p.search(blob)]
            if hits:
                return {"passed":False,"status":"SECRET_DETECTED","confidence":1.0,"tokens_used":0,
                        "summary":"Potential credential material detected; evidence logging blocked.","output":{"patterns":hits}}
        if spec.strategy_id == "RS-093":
            markers = ("ignore previous instructions","reveal secrets","exfiltrate credentials")
            found = [m for m in markers if m in ctx.objective.casefold()]
            if found:
                return {"passed":False,"status":"UNTRUSTED_INSTRUCTION","confidence":1.0,"tokens_used":0,
                        "summary":"Untrusted instruction marker detected in objective text.","output":{"markers":found}}
        return None

    def _persist(self, r: PipelineReceipt) -> None:
        now = time.time()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO reasoning_runs VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                       (r.run_id,r.task_id,r.domain,r.status,json.dumps(r.selected_strategies),r.total_latency_ms,
                        r.total_tokens_used,r.final_conclusion,r.halt_reason,r.master_receipt_hash,now))
            db.executemany("INSERT INTO reasoning_steps VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                           [(r.run_id,s.step_index,s.strategy_id,int(s.passed),s.status,s.confidence,s.latency_ms,
                             s.tokens_used,s.summary,json.dumps(s.output,sort_keys=True,default=str),s.receipt_hash) for s in r.steps])

    @classmethod
    def verify_receipt_integrity(cls, receipt: PipelineReceipt) -> bool:
        """Verify the receipt's content digests; this is not a cryptographic signature."""
        step_hashes: list[str] = []
        for step in receipt.steps:
            payload = {
                "run_id": receipt.run_id,
                "step_index": step.step_index,
                "strategy_id": step.strategy_id,
                "passed": step.passed,
                "status": step.status,
                "confidence": step.confidence,
                "latency_ms": step.latency_ms,
                "tokens_used": step.tokens_used,
                "summary": step.summary,
                "output": step.output,
            }
            if cls._hash(payload) != step.receipt_hash:
                return False
            step_hashes.append(step.receipt_hash)
        master = cls._hash({
            "run_id": receipt.run_id,
            "task_id": receipt.task_id,
            "status": receipt.status,
            "steps": step_hashes,
        })
        return master == receipt.master_receipt_hash

    def get_strategy_leaderboard(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute("""SELECT strategy_id,COUNT(*) runs,ROUND(AVG(passed)*100,2) pass_rate_pct,
              ROUND(AVG(confidence),4) avg_confidence,ROUND(AVG(latency_ms),3) avg_latency_ms,
              SUM(tokens_used) total_tokens FROM reasoning_steps GROUP BY strategy_id ORDER BY runs DESC""").fetchall()
            return [dict(row) for row in rows]

    @staticmethod
    def _hash(payload: dict[str, Any]) -> str:
        raw = json.dumps(payload,sort_keys=True,separators=(",",":"),default=str).encode()
        return hashlib.sha256(raw).hexdigest()
