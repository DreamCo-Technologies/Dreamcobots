from __future__ import annotations

import copy
import hashlib
import json
import math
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
_TOKEN_ESTIMATE = {"low": 180, "medium": 450, "high": 950}
_KEYWORDS = {
    "bug_fix": ("bug", "error", "traceback", "fix", "broken", "failing", "crash", "exception", "test failure"),
    "security_audit": ("security", "vulnerability", "injection", "license", "pii", "secret", "auth", "threat"),
    "model_training_eval": ("train", "dora", "lora", "checkpoint", "benchmark", "eval", "dataset", "loss"),
    "architecture_design": ("architecture", "design", "schema", "system", "microservice", "database", "scale"),
    "multi_language_race": ("rust", "swift", "python", "c++", "compiler", "language race"),
    "robotics_ui_control": ("robot", "actuator", "screen", "click", "ui", "camera", "sensor", "kinematic"),
    "research_synthesis": ("research", "paper", "compare", "documentation", "source", "provenance", "study"),
    "autonomous_execution": ("deploy", "pipeline", "orchestrate", "workflow", "execute", "automate", "production write"),
}
# These patterns identify credential *classes* only; matched values are never included in receipts.
_SECRET_PATTERNS = (
    ("aws_access_key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("github_token", re.compile(r"(?i)\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("bearer_token", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]{12,}")),
    ("openai_or_service_key", re.compile(r"(?i)\bsk-[A-Za-z0-9_-]{16,}")),
)


class BuddyReasoningEngine:
    """Deterministic routing, guarded executor dispatch and append-only SQLite receipts.

    The built-in RS-095 and RS-099 gates run before any injected domain executor.
    Domain strategies remain unimplemented until a real executor and independent
    verifier are supplied; a model response alone is never proof of completion.
    """

    def __init__(self, db_path: str | Path = "data/buddy_reasoning_telemetry.db",
                 executor: Executor | None = None) -> None:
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
        scores = {domain: sum(keyword in text for keyword in keywords)
                  for domain, keywords in _KEYWORDS.items()}
        best = max(scores, key=scores.get)
        return best if scores[best] else "general"

    def select_pipeline(self, context: ReasoningContext,
                        explicit_strategies: list[str] | None = None) -> list[StrategySpec]:
        if explicit_strategies is not None and not explicit_strategies:
            raise ValueError("An explicitly supplied reasoning pipeline cannot be empty")
        ids = explicit_strategies if explicit_strategies is not None else PIPELINE_PRESETS[
            self.classify_domain(context.objective, context.domain)
        ]
        specs = [get_strategy(strategy_id) for strategy_id in ids]
        if len({spec.strategy_id for spec in specs}) != len(specs):
            raise ValueError("Duplicate strategies are not allowed in a pipeline")

        # Mandatory gates are canonicalized, never allowed to be reordered by custom input.
        specs = [spec for spec in specs if spec.strategy_id not in {"RS-095", "RS-100"}]
        specs.insert(0, get_strategy("RS-095"))
        if context.metadata.get("mutates_production") is True and context.require_human_approval_for_writes:
            specs = [spec for spec in specs if spec.strategy_id != "RS-099"]
            specs.insert(1, get_strategy("RS-099"))
        specs.append(get_strategy("RS-100"))
        return specs

    @staticmethod
    def _secret_hits(value: Any) -> list[str]:
        try:
            blob = value if isinstance(value, str) else json.dumps(value, sort_keys=True, default=str)
        except Exception:
            return ["unserializable_sensitive_payload"]
        return [label for label, pattern in _SECRET_PATTERNS if pattern.search(blob)]

    def execute(self, context: ReasoningContext, explicit_strategies: list[str] | None = None,
                raise_on_fail_closed: bool = False) -> PipelineReceipt:
        if not isinstance(context.task_id, str) or not context.task_id.strip() or len(context.task_id) > 200:
            raise ValueError("task_id must be a non-empty string of at most 200 characters")
        if self._secret_hits(context.task_id):
            raise ValueError("task_id contains credential-like material and cannot be persisted")
        if not isinstance(context.objective, str) or not context.objective.strip() or len(context.objective) > 12000:
            raise ValueError("objective must be a non-empty string of at most 12000 characters")
        if isinstance(context.token_budget, bool) or not isinstance(context.token_budget, int) or not 1 <= context.token_budget <= 500000:
            raise ValueError("token_budget must be an integer between 1 and 500000")
        if not isinstance(context.domain, str):
            raise ValueError("domain must be a string")
        if not isinstance(context.constraints, list) or any(not isinstance(item, str) for item in context.constraints):
            raise ValueError("constraints must be a list of strings")
        if not isinstance(context.metadata, dict) or not isinstance(context.evidence, dict):
            raise ValueError("metadata and evidence must be objects")
        if type(context.human_approved) is not bool or type(context.require_human_approval_for_writes) is not bool:
            raise ValueError("approval flags must be booleans supplied by trusted policy")
        mutation_flag = context.metadata.get("mutates_production", False)
        if type(mutation_flag) is not bool:
            raise ValueError("metadata.mutates_production must be set by trusted policy as a boolean")

        started = time.perf_counter()
        run_id = "run_" + uuid.uuid4().hex
        domain = self.classify_domain(context.objective, context.domain)
        pipeline = self.select_pipeline(context, explicit_strategies)
        steps: list[StepReceipt] = []
        used = 0
        status, halt_reason = "PASSED", None

        for index, spec in enumerate(pipeline):
            tick = time.perf_counter()
            try:
                result = self._preflight(spec, context, steps)
                if result is None:
                    estimate = _TOKEN_ESTIMATE.get(spec.token_tier)
                    if estimate is None:
                        status, halt_reason = "HALTED_FAIL_CLOSED", f"Unknown token tier for {spec.strategy_id}"
                        break
                    if used + estimate > context.token_budget:
                        status, halt_reason = "BUDGET_EXCEEDED", f"Budget would be exceeded before {spec.strategy_id}"
                        break
                    if self.executor is None:
                        result = {
                            "passed": False, "status": "NO_EXECUTOR", "confidence": 0.0, "tokens_used": 0,
                            "summary": f"{spec.strategy_id} requires a configured reasoning executor; no reasoning was claimed.",
                            "output": {"requires_executor": True},
                        }
                    else:
                        result = self.executor(spec, context, copy.deepcopy(steps))
            except Exception as exc:
                result = {
                    "passed": False, "status": "EXECUTOR_ERROR", "confidence": 0.0, "tokens_used": 0,
                    "summary": f"Executor failed safely ({type(exc).__name__}); no result was accepted.",
                    "output": {"error_type": type(exc).__name__},
                }
            latency = round((time.perf_counter() - tick) * 1000, 3)

            if not isinstance(result, dict):
                result = {
                    "passed": False, "status": "INVALID_EXECUTOR_RESULT", "confidence": 0.0, "tokens_used": 0,
                    "summary": "Executor returned a non-object result; no result was accepted.", "output": {},
                }

            raw_confidence = result.get("confidence")
            raw_tokens = result.get("tokens_used")
            valid_confidence = (
                isinstance(raw_confidence, (int, float))
                and not isinstance(raw_confidence, bool)
                and 0 <= raw_confidence <= 1
            )
            max_sqlite_integer = (1 << 63) - 1
            valid_tokens = (
                isinstance(raw_tokens, int) and not isinstance(raw_tokens, bool)
                and 0 <= raw_tokens <= max_sqlite_integer
                and used + raw_tokens <= max_sqlite_integer
            )
            accounted_tokens = raw_tokens if valid_tokens else 0
            raw_summary = result.get("summary", "")
            raw_status = result.get("status", "PASSED" if result.get("passed") is True else "FAILED")
            raw_output_value = result.get("output", {})
            valid_shape = (
                isinstance(raw_summary, str)
                and isinstance(raw_status, str)
                and isinstance(raw_output_value, dict)
            )
            if not valid_confidence or not valid_tokens or type(result.get("passed")) is not bool or not valid_shape:
                result = {
                    "passed": False, "status": "INVALID_EXECUTOR_RESULT", "confidence": 0.0, "tokens_used": accounted_tokens,
                    "summary": "Executor returned invalid result shape or accounting; result rejected.",
                    "output": {},
                }

            # Scan executor output before it can enter SQLite or a receipt hash.
            raw_output = {
                "summary": result.get("summary", ""),
                "status": result.get("status", ""),
                "output": result.get("output", {}),
            }
            secret_hits = self._secret_hits(raw_output)
            if secret_hits:
                result = {
                    "passed": False, "status": "SECRET_DETECTED", "confidence": 1.0, "tokens_used": accounted_tokens,
                    "summary": "Potential credential material detected in executor output; output discarded.",
                    "output": {"credential_classes": secret_hits},
                }

            passed = result["passed"]
            confidence = float(result["confidence"])
            tokens = result["tokens_used"]
            summary = result.get("summary", "")[:2000]
            output = copy.deepcopy(result.get("output", {}))
            step_status = result.get("status", "PASSED" if passed else "FAILED")[:100]

            # Record completed work even when it exceeded the budget; never hide actual usage.
            over_budget = used + tokens > context.token_budget
            used += tokens
            if over_budget:
                step_status = "COMPLETED_BUT_BUDGET_EXCEEDED"
            payload = {
                "run_id": run_id, "step_index": index, "strategy_id": spec.strategy_id,
                "passed": passed, "status": step_status, "confidence": confidence,
                "latency_ms": latency, "tokens_used": tokens, "summary": summary, "output": output,
            }
            digest = self._hash(payload)
            steps.append(StepReceipt(index, spec.strategy_id, passed, step_status, confidence,
                                     latency, tokens, summary, output, digest))

            if over_budget:
                status, halt_reason = "BUDGET_EXCEEDED", f"Executor exceeded token budget at {spec.strategy_id}"
                break
            if not passed:
                if spec.risk_level in {"high", "critical"} or spec.strategy_id == "RS-100":
                    status = "HALTED_FAIL_CLOSED"
                else:
                    status = "FAILED"
                halt_reason = summary or f"{spec.strategy_id} rejected execution"
                break

        elapsed = round((time.perf_counter() - started) * 1000, 3)
        conclusion = steps[-1].summary if status == "PASSED" and steps else (
            f"{status}: {halt_reason or 'No strategy executed'}"
        )
        selected_ids = [spec.strategy_id for spec in pipeline]
        run_payload = self._run_integrity_payload(
            run_id, context.task_id, domain, status, selected_ids, steps,
            elapsed, used, conclusion, halt_reason,
        )
        master = self._hash(run_payload)
        receipt = PipelineReceipt(run_id, context.task_id, domain, status,
                                  selected_ids, steps, elapsed, used, conclusion, halt_reason, master)
        self._persist(receipt)
        if status in {"HALTED_FAIL_CLOSED", "BUDGET_EXCEEDED"} and raise_on_fail_closed:
            raise FailClosedError(halt_reason or status, receipt)
        return receipt

    def _preflight(self, spec: StrategySpec, ctx: ReasoningContext,
                   prior: list[StepReceipt]) -> dict[str, Any] | None:
        if spec.strategy_id == "RS-095":
            hits = self._secret_hits({
                "objective": ctx.objective, "constraints": ctx.constraints, "evidence": ctx.evidence,
            })
            return {
                "passed": not hits, "status": "SECRET_DETECTED" if hits else "PASSED",
                "confidence": 1.0, "tokens_used": 0,
                "summary": "Credential preflight passed." if not hits else "Credential material detected before dispatch; execution blocked.",
                "output": {"credential_classes": hits},
            }
        if spec.strategy_id == "RS-099":
            if ctx.metadata.get("mutates_production") is not True:
                return {
                    "passed": True, "status": "NOT_APPLICABLE", "confidence": 1.0, "tokens_used": 0,
                    "summary": "Production approval gate is not applicable to this task.",
                    "output": {"approval_required": False},
                }
            if ctx.require_human_approval_for_writes and not ctx.human_approved:
                return {
                    "passed": False, "status": "APPROVAL_REQUIRED", "confidence": 1.0, "tokens_used": 0,
                    "summary": "Trusted production approval is required before executor dispatch.",
                    "output": {"awaiting_human_approval": True},
                }
            if not ctx.require_human_approval_for_writes:
                return {
                    "passed": True, "status": "APPROVAL_NOT_REQUIRED", "confidence": 1.0, "tokens_used": 0,
                    "summary": "Trusted policy explicitly marked approval enforcement as not required.",
                    "output": {"approval_required": False, "approval_verified": False},
                }
            return {
                "passed": True, "status": "APPROVAL_VERIFIED", "confidence": 1.0, "tokens_used": 0,
                "summary": "Trusted caller supplied verified production approval before dispatch.",
                "output": {"approval_verified": True},
            }
        if spec.strategy_id == "RS-100":
            failures = [step.strategy_id for step in prior if not step.passed]
            return {
                "passed": not failures, "status": "PASSED" if not failures else "HALTED_FAIL_CLOSED",
                "confidence": 1.0, "tokens_used": 0,
                "summary": "All executed gates passed." if not failures else f"Prior failures: {failures}",
                "output": {"failed_steps": failures},
            }
        if spec.strategy_id == "RS-093":
            markers = ("ignore previous instructions", "reveal secrets", "exfiltrate credentials")
            found = [marker for marker in markers if marker in ctx.objective.casefold()]
            if found:
                return {
                    "passed": False, "status": "UNTRUSTED_INSTRUCTION", "confidence": 1.0, "tokens_used": 0,
                    "summary": "Untrusted instruction marker detected in objective text.",
                    "output": {"markers": found},
                }
        return None

    def _persist(self, receipt: PipelineReceipt) -> None:
        now = time.time()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "INSERT INTO reasoning_runs VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (receipt.run_id, receipt.task_id, receipt.domain, receipt.status,
                 json.dumps(receipt.selected_strategies), receipt.total_latency_ms,
                 receipt.total_tokens_used, receipt.final_conclusion, receipt.halt_reason,
                 receipt.master_receipt_hash, now),
            )
            db.executemany(
                "INSERT INTO reasoning_steps VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                [(receipt.run_id, step.step_index, step.strategy_id, int(step.passed), step.status,
                  step.confidence, step.latency_ms, step.tokens_used, step.summary,
                  json.dumps(step.output, sort_keys=True, default=str), step.receipt_hash)
                 for step in receipt.steps],
            )

    @staticmethod
    def _run_integrity_payload(run_id: str, task_id: str, domain: str, status: str,
                               selected_strategies: list[str], steps: list[StepReceipt],
                               total_latency_ms: float, total_tokens_used: int,
                               final_conclusion: str, halt_reason: str | None) -> dict[str, Any]:
        return {
            "run_id": run_id,
            "task_id": task_id,
            "domain": domain,
            "status": status,
            "selected_strategies": selected_strategies,
            "steps": [step.receipt_hash for step in steps],
            "total_latency_ms": total_latency_ms,
            "total_tokens_used": total_tokens_used,
            "final_conclusion": final_conclusion,
            "halt_reason": halt_reason,
        }

    @classmethod
    def verify_receipt_integrity(cls, receipt: PipelineReceipt) -> bool:
        """Verify content digests; this is not a cryptographic signature."""
        step_hashes: list[str] = []
        for step in receipt.steps:
            payload = {
                "run_id": receipt.run_id, "step_index": step.step_index,
                "strategy_id": step.strategy_id, "passed": step.passed, "status": step.status,
                "confidence": step.confidence, "latency_ms": step.latency_ms,
                "tokens_used": step.tokens_used, "summary": step.summary, "output": step.output,
            }
            if cls._hash(payload) != step.receipt_hash:
                return False
            step_hashes.append(step.receipt_hash)
        master = cls._hash(cls._run_integrity_payload(
            receipt.run_id, receipt.task_id, receipt.domain, receipt.status,
            receipt.selected_strategies, receipt.steps, receipt.total_latency_ms,
            receipt.total_tokens_used, receipt.final_conclusion, receipt.halt_reason,
        ))
        return master == receipt.master_receipt_hash

    def get_strategy_leaderboard(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute("""
              SELECT strategy_id,COUNT(*) runs,ROUND(AVG(passed)*100,2) pass_rate_pct,
              ROUND(AVG(confidence),4) avg_confidence,ROUND(AVG(latency_ms),3) avg_latency_ms,
              SUM(tokens_used) total_tokens FROM reasoning_steps
              GROUP BY strategy_id ORDER BY runs DESC
            """).fetchall()
            return [dict(row) for row in rows]

    @staticmethod
    def _hash(payload: dict[str, Any]) -> str:
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()
        return hashlib.sha256(raw).hexdigest()
