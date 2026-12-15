"""Fail-closed eight-stage Buddy platform ledger.

This module records evidence; it never fabricates training, approvals, signatures,
provider availability, or certification. Configure BUDDY_PLATFORM_HMAC_KEY from
a protected secret store before any stage can be marked PASSED.
"""
from __future__ import annotations

import ast
import hashlib
import hmac
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

STAGES = (
    "dataset_ingestion", "curriculum_compiler", "repo_quality_installer",
    "model_registration", "provider_runtime", "security_code_trust",
    "repo_test_matrix", "full_system_certification",
)
DEPENDENCIES = {
    "dataset_ingestion": (),
    "curriculum_compiler": ("dataset_ingestion",),
    "repo_quality_installer": ("curriculum_compiler",),
    "model_registration": ("dataset_ingestion", "curriculum_compiler", "repo_quality_installer"),
    "provider_runtime": ("model_registration", "security_code_trust"),
    "security_code_trust": ("repo_quality_installer",),
    "repo_test_matrix": ("dataset_ingestion", "curriculum_compiler", "repo_quality_installer", "model_registration", "provider_runtime", "security_code_trust"),
    "full_system_certification": tuple(STAGES[:-1]),
}
ALLOWED_LICENSES = {
    "MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause",
    "CC-BY-4.0", "CC0-1.0", "PUBLIC_DOMAIN", "PROPRIETARY_CLEAN_ROOM",
}
SECRET_PATTERNS = (
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"(?i)(?:api[_-]?key|secret|password)\s*[:=]\s*['\"][^'\"]{12,}['\"]"),
)

class GateBlocked(PermissionError):
    """An upstream proof or required configuration is missing."""

@dataclass(frozen=True)
class StageReceipt:
    receipt_id: int
    stage: str
    entity_id: str
    commit_sha: str
    status: str
    artifact_sha256: str
    metrics: dict[str, Any]
    created_at: float
    signature: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def _fivegrams(text: str) -> set[str]:
    words = re.findall(r"\w+", text.casefold())
    return {" ".join(words[i:i + 5]) for i in range(max(0, len(words) - 4))}

class BuddyPlatformEngine:
    """Append-only SQLite receipt ledger bound to one exact source commit."""

    def __init__(self, db_path: str | Path = "artifacts/telemetry/buddy_platform.db",
                 repo_root: str | Path = ".", *, commit_sha: str | None = None,
                 signing_key: bytes | None = None, receipt_ttl_seconds: int = 86400):
        self.repo_root = Path(repo_root).resolve()
        self.db_path = Path(db_path).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.commit_sha = commit_sha or os.getenv("GITHUB_SHA") or self._git_head()
        self.signing_key = signing_key or os.getenv("BUDDY_PLATFORM_HMAC_KEY", "").encode()
        self.receipt_ttl_seconds = receipt_ttl_seconds
        self._init_db()

    def _git_head(self) -> str:
        try:
            value = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.repo_root,
                                            text=True, stderr=subprocess.DEVNULL).strip()
            return value if re.fullmatch(r"[0-9a-f]{40}", value) else ""
        except (OSError, subprocess.SubprocessError):
            return ""

    def _require_identity(self) -> None:
        if not re.fullmatch(r"[0-9a-f]{40}", self.commit_sha or ""):
            raise GateBlocked("A real 40-character Git commit SHA is required; local-dev is not certifiable.")
        if len(self.signing_key) < 32:
            raise GateBlocked("BUDDY_PLATFORM_HMAC_KEY must contain at least 32 secret bytes.")

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30, isolation_level="IMMEDIATE")
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=30000")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=FULL")
            conn.executescript("""
              CREATE TABLE IF NOT EXISTS stage_receipts(
                id INTEGER PRIMARY KEY AUTOINCREMENT, stage TEXT NOT NULL,
                entity_id TEXT NOT NULL, commit_sha TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('PASSED','FAILED','BLOCKED')),
                artifact_sha256 TEXT NOT NULL, metrics_json TEXT NOT NULL,
                created_at REAL NOT NULL, signature TEXT NOT NULL
              );
              CREATE INDEX IF NOT EXISTS ix_receipts_lookup
                ON stage_receipts(stage,entity_id,commit_sha,created_at DESC);
              CREATE TABLE IF NOT EXISTS model_registry(
                model_id TEXT PRIMARY KEY, division_id TEXT NOT NULL UNIQUE,
                category TEXT NOT NULL, base_model TEXT NOT NULL,
                artifact_uri TEXT NOT NULL, artifact_sha256 TEXT NOT NULL,
                eval_pass_rate REAL NOT NULL, commit_sha TEXT NOT NULL,
                receipt_id INTEGER NOT NULL REFERENCES stage_receipts(id),
                created_at REAL NOT NULL
              );
            """)

    def _signature(self, payload: dict[str, Any]) -> str:
        self._require_identity()
        return hmac.new(self.signing_key, canonical_json(payload), hashlib.sha256).hexdigest()

    def record(self, stage: str, entity_id: str, status: str,
               artifact_sha256: str, metrics: dict[str, Any]) -> StageReceipt:
        self._require_identity()
        if stage not in STAGES or status not in {"PASSED", "FAILED", "BLOCKED"}:
            raise ValueError("Unknown stage or invalid receipt status.")
        if not re.fullmatch(r"[0-9a-f]{64}", artifact_sha256 or ""):
            raise ValueError("Receipts require a real SHA-256 artifact digest.")
        created = time.time()
        payload = {"stage":stage,"entity_id":entity_id,"commit_sha":self.commit_sha,
                   "status":status,"artifact_sha256":artifact_sha256,
                   "metrics":metrics,"created_at":created}
        signature = self._signature(payload)
        with self._connect() as conn:
            cur = conn.execute("""INSERT INTO stage_receipts
              (stage,entity_id,commit_sha,status,artifact_sha256,metrics_json,created_at,signature)
              VALUES(?,?,?,?,?,?,?,?)""",
              (stage,entity_id,self.commit_sha,status,artifact_sha256,
               canonical_json(metrics).decode(),created,signature))
            receipt_id = int(cur.lastrowid)
        return StageReceipt(receipt_id,stage,entity_id,self.commit_sha,status,
                            artifact_sha256,metrics,created,signature)

    def verify_receipt(self, row: sqlite3.Row, *, max_age: int | None = None) -> bool:
        payload = {"stage":row["stage"],"entity_id":row["entity_id"],
                   "commit_sha":row["commit_sha"],"status":row["status"],
                   "artifact_sha256":row["artifact_sha256"],
                   "metrics":json.loads(row["metrics_json"]),"created_at":row["created_at"]}
        try:
            expected = self._signature(payload)
        except GateBlocked:
            return False
        age_limit = self.receipt_ttl_seconds if max_age is None else max_age
        return (row["commit_sha"] == self.commit_sha and row["status"] == "PASSED"
                and 0 <= time.time() - row["created_at"] <= age_limit
                and hmac.compare_digest(expected,row["signature"]))

    def require(self, stages: Iterable[str], entity_id: str = "global") -> None:
        self._require_identity()
        with self._connect() as conn:
            for stage in stages:
                rows = conn.execute("""SELECT * FROM stage_receipts
                  WHERE stage=? AND entity_id IN (?, 'global') AND commit_sha=?
                  ORDER BY created_at DESC""",(stage,entity_id,self.commit_sha)).fetchall()
                if not rows or not self.verify_receipt(rows[0]):
                    raise GateBlocked(f"Blocked: latest {stage} receipt is missing, failed, expired, or invalid for {entity_id} at {self.commit_sha}.")

    def require_entity(self, stage: str, entity_id: str) -> None:
        """Require the latest PASSED receipt for this exact target; global receipts cannot substitute."""
        self._require_identity()
        with self._connect() as conn:
            row = conn.execute(
                """SELECT * FROM stage_receipts
                   WHERE stage=? AND entity_id=? AND commit_sha=?
                   ORDER BY created_at DESC, id DESC LIMIT 1""",
                (stage, entity_id, self.commit_sha),
            ).fetchone()
        if row is None or row["status"] != "PASSED" or not self.verify_receipt(row):
            raise GateBlocked(
                f"Blocked: exact-target {stage} receipt is missing, failed, expired, or invalid "
                f"for {entity_id} at {self.commit_sha}."
            )

    def require_all_entities(self, stage: str, entity_ids: Iterable[str]) -> None:
        entities = list(entity_ids)
        if len(entities) != 120 or len(set(entities)) != 120:
            raise GateBlocked(f"{stage} requires exactly 120 distinct target identities.")
        for entity_id in entities:
            self.require_entity(stage, entity_id)

    def expected_division_ids(self) -> list[str]:
        path = self.repo_root / "config" / "generated" / "canonical-120-division-catalog.json"
        if not path.is_file():
            return []
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            ids = [row.get("division_id") for row in payload.get("divisions", [])]
            return ids if len(ids) == 120 and len(set(ids)) == 120 and all(isinstance(x, str) and x for x in ids) else []
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            return []

    def _safe_path(self, value: str | Path) -> Path:
        candidate = (self.repo_root / value).resolve()
        if candidate != self.repo_root and self.repo_root not in candidate.parents:
            raise GateBlocked("Path escapes the repository root.")
        if not candidate.is_file():
            raise GateBlocked(f"Required file does not exist: {candidate.relative_to(self.repo_root)}")
        return candidate

    def ingest_dataset(self, division_id: str, train_file: str, holdout_file: str,
                       license_id: str, *, near_duplicate_threshold: float = 0.80) -> StageReceipt:
        if license_id not in ALLOWED_LICENSES:
            raise GateBlocked(f"License is not allowlisted: {license_id}")
        train, holdout = self._safe_path(train_file), self._safe_path(holdout_file)
        train_text = train.read_text(encoding="utf-8")
        holdout_text = holdout.read_text(encoding="utf-8")
        train_lines = [line.strip() for line in train_text.splitlines() if line.strip()]
        holdout_lines = [line.strip() for line in holdout_text.splitlines() if line.strip()]
        train_grams = set().union(*(_fivegrams(x) for x in train_lines)) if train_lines else set()
        overlap = []
        for index, item in enumerate(holdout_lines):
            grams = _fivegrams(item)
            if not grams:
                continue
            similarity = len(grams & train_grams) / len(grams)
            if similarity >= near_duplicate_threshold:
                overlap.append(index)
        if overlap:
            raise GateBlocked(f"Training/holdout leakage: {len(overlap)} holdout rows overlap training text.")
        digest = hashlib.sha256((sha256_file(train) + sha256_file(holdout)).encode()).hexdigest()
        return self.record("dataset_ingestion",division_id,"PASSED",digest,
                           {"license":license_id,"train_rows":len(train_lines),
                            "holdout_rows":len(holdout_lines),"near_duplicate_threshold":near_duplicate_threshold})

    def compile_curriculum(self, registry_file: str) -> StageReceipt:
        path = self._safe_path(registry_file)
        registry = json.loads(path.read_text(encoding="utf-8"))
        divisions = registry.get("divisions", [])
        ids = [item.get("division_id") or item.get("id") for item in divisions]
        if len(divisions) != 120 or len(set(ids)) != 120 or any(not x for x in ids):
            raise GateBlocked("Curriculum must contain 120 uniquely identified targets.")
        self.require_all_entities("dataset_ingestion", ids)
        kinds = [item.get("division_type") for item in divisions]
        if all(kinds) and (kinds.count("masterbot") != 65 or kinds.count("domain") != 55):
            raise GateBlocked("Catalog must preserve 65 independent MasterBots and 55 independent domain models.")
        # The canonical catalog is the source of identity; wave assignment is deterministic,
        # and never relies on a possibly stale or hand-edited wave field.
        assignments = [{"division_id": item.get("division_id") or item.get("id"),
                        "wave": (index % 8) + 1} for index, item in enumerate(divisions)]
        compiled = {"schema":"dreamco.compiled_curriculum.v1","source_sha256":sha256_file(path),
                    "commit_sha":self.commit_sha,"target_count":120,"wave_count":8,
                    "assignments":assignments}
        payload = canonical_json(compiled)
        output_dir = self.repo_root / "artifacts" / "curriculum"
        output_dir.mkdir(parents=True, exist_ok=True)
        output = output_dir / f"compiled-{self.commit_sha}.json"
        temporary = output.with_suffix(".json.tmp")
        temporary.write_bytes(payload)
        os.replace(temporary, output)
        digest = hashlib.sha256(payload).hexdigest()
        return self.record("curriculum_compiler","global","PASSED",digest,
                           {"targets":120,"waves":8,"output":str(output.relative_to(self.repo_root))})

    def inspect_repository(self, scan_dirs: Iterable[str] = ("buddy","scripts","stages","tests")) -> StageReceipt:
        self.require(("curriculum_compiler",))
        violations: list[str] = []
        install_receipt = self.repo_root / "artifacts" / "telemetry" / "buddy_platform_install_receipt.json"
        requirements = self.repo_root / "requirements-vibe-studio.txt"
        if not install_receipt.is_file() or not requirements.is_file():
            violations.append("installer_receipt_or_requirements_missing")
        else:
            try:
                install_data = json.loads(install_receipt.read_text(encoding="utf-8"))
                expected_requirements = sha256_file(requirements)
                if (install_data.get("schema") != "dreamco.platform_install_receipt.v1"
                        or install_data.get("pip_check") != "PASSED"
                        or install_data.get("requirements_sha256") != expected_requirements
                        or not re.fullmatch(r"[0-9a-f]{64}", str(install_data.get("pip_freeze_sha256", "")))):
                    violations.append("installer_receipt_invalid_or_stale")
            except (OSError, ValueError, json.JSONDecodeError):
                violations.append("installer_receipt_unreadable")
        for rel in scan_dirs:
            root = (self.repo_root / rel).resolve()
            if root != self.repo_root and self.repo_root not in root.parents:
                raise GateBlocked("Inspection directory escapes repository root.")
            if not root.exists():
                continue
            for file in root.rglob("*.py"):
                if any(part in {".git",".venv","venv","__pycache__"} for part in file.parts):
                    continue
                try:
                    tree = ast.parse(file.read_text(encoding="utf-8"), filename=str(file))
                except (SyntaxError, UnicodeDecodeError) as exc:
                    violations.append(f"{file.relative_to(self.repo_root)}:parse:{type(exc).__name__}")
                    continue
                for node in ast.walk(tree):
                    if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call):
                        if isinstance(node.exc.func, ast.Name) and node.exc.func.id == "NotImplementedError":
                            violations.append(f"{file.relative_to(self.repo_root)}:{node.lineno}:NotImplementedError")
        digest = hashlib.sha256(canonical_json(sorted(violations))).hexdigest()
        if violations:
            return self.record("repo_quality_installer","global","FAILED",digest,
                               {"violations":violations[:100],"count":len(violations)})
        return self.record("repo_quality_installer","global","PASSED",digest,
                           {"scanned_directories":list(scan_dirs),"placeholder_ast_check":"passed"})

    def scan_code_trust(self, source_file: str) -> StageReceipt:
        """Scan one confined file and scope its receipt to that file, never global trust."""
        self.require(("repo_quality_installer",))
        path = self._safe_path(source_file)
        content = path.read_text(encoding="utf-8")
        matches = [{"pattern": i, "line": line_no} for i, pattern in enumerate(SECRET_PATTERNS)
                   for line_no, line in enumerate(content.splitlines(), 1) if pattern.search(line)]
        digest = sha256_file(path)
        return self.record("security_code_trust", source_file, "BLOCKED" if matches else "PASSED",
                           digest, {"findings": matches[:100], "finding_count": len(matches)})

    def scan_repository_code_trust(self, scan_dirs: Iterable[str] = ("buddy", "buddy_os", "scripts", "stages", "tools")) -> StageReceipt:
        """Aggregate a repository-wide trust scan into one authoritative global receipt."""
        self.require(("repo_quality_installer",))
        findings: list[dict[str, Any]] = []
        digest = hashlib.sha256()
        scanned = 0
        for rel in scan_dirs:
            root = (self.repo_root / rel).resolve()
            if root != self.repo_root and self.repo_root not in root.parents:
                raise GateBlocked("Trust scan directory escapes repository root.")
            if not root.exists():
                continue
            for path in sorted(root.rglob("*")):
                if not path.is_file() or path.is_symlink() or any(part in {".git", ".venv", "venv", "__pycache__", "node_modules"} for part in path.parts):
                    continue
                if path.suffix.lower() not in {".py", ".js", ".ts", ".tsx", ".json", ".yaml", ".yml", ".toml", ".sh"}:
                    continue
                try:
                    content = path.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    findings.append({"path": str(path.relative_to(self.repo_root)), "reason": "unreadable_source"})
                    continue
                scanned += 1
                relative = path.relative_to(self.repo_root).as_posix()
                digest.update(relative.encode("utf-8") + b"\0" + hashlib.sha256(content.encode("utf-8")).digest())
                for pattern_id, pattern in enumerate(SECRET_PATTERNS):
                    for line_no, line in enumerate(content.splitlines(), 1):
                        if pattern.search(line):
                            findings.append({"path": relative, "pattern": pattern_id, "line": line_no})
        artifact_sha = digest.hexdigest()
        return self.record("security_code_trust", "global", "BLOCKED" if findings else "PASSED",
                           artifact_sha, {"scanned_files": scanned, "finding_count": len(findings),
                                          "findings": findings[:100], "repository_wide": True})

    def evaluate_training_readiness(self, division_id: str, readiness_config: str,
                                    estimated_cost_usd: float, estimated_gpu_hours: float) -> dict[str, Any]:
        """Re-run the canonical five-prerequisite verifier for this target and exact commit."""
        self._require_identity()
        from buddy.training.training_gate import TrainingReadinessGate, trusted_key_fingerprints_from_env
        gate = TrainingReadinessGate(self.repo_root, trusted_key_sha256=trusted_key_fingerprints_from_env())
        result = gate.evaluate(division_id, readiness_config, source_commit_sha=self.commit_sha,
                               estimated_cost_usd=estimated_cost_usd, estimated_gpu_hours=estimated_gpu_hours)
        return result.to_dict()

    def register_model(self, model_id: str, division_id: str, category: str,
                       base_model: str, artifact_file: str, artifact_uri: str,
                       eval_pass_rate: float, readiness_config: str, estimated_cost_usd: float,
                       estimated_gpu_hours: float, min_pass_rate: float = 0.85) -> StageReceipt:
        self.require_entity("dataset_ingestion", division_id)
        self.require(("curriculum_compiler","repo_quality_installer"), division_id)
        readiness = self.evaluate_training_readiness(division_id, readiness_config,
                                                     estimated_cost_usd, estimated_gpu_hours)
        if not readiness.get("unlocked"):
            raise GateBlocked("Five-prerequisite training readiness failed: " +
                              "; ".join(readiness.get("blocking_reasons", [])))
        if not (0 <= eval_pass_rate <= 1 and 0 <= min_pass_rate <= 1):
            raise ValueError("Evaluation rates must be between zero and one.")
        path = self._safe_path(artifact_file)
        digest = sha256_file(path)
        if eval_pass_rate < min_pass_rate:
            return self.record("model_registration",division_id,"FAILED",digest,
                               {"eval_pass_rate":eval_pass_rate,"required":min_pass_rate})
        receipt = self.record("model_registration",division_id,"PASSED",digest,
                              {"model_id":model_id,"eval_pass_rate":eval_pass_rate,"base_model":base_model})
        with self._connect() as conn:
            conn.execute("""INSERT INTO model_registry
              (model_id,division_id,category,base_model,artifact_uri,artifact_sha256,
               eval_pass_rate,commit_sha,receipt_id,created_at)
              VALUES(?,?,?,?,?,?,?,?,?,?)""",
              (model_id,division_id,category,base_model,artifact_uri,digest,
               eval_pass_rate,self.commit_sha,receipt.receipt_id,receipt.created_at))
        return receipt

    def run_test_matrix(self, timeout_seconds: int = 3600) -> StageReceipt:
        """Run the fixed repository test matrix; no caller-controlled shell arguments."""
        self.require(("security_code_trust",))
        command = [sys.executable, "-m", "pytest", "-q", "tests/"]
        try:
            result = subprocess.run(command, cwd=self.repo_root, capture_output=True,
                                    text=True, timeout=timeout_seconds, check=False)
            output = (result.stdout + "\\n" + result.stderr).encode("utf-8", errors="replace")
            digest = hashlib.sha256(output).hexdigest()
            return self.record("repo_test_matrix","global",
                               "PASSED" if result.returncode == 0 else "FAILED",digest,
                               {"returncode":result.returncode,"command":command,
                                "timeout_seconds":timeout_seconds,
                                "output_tail":output[-4000:].decode("utf-8",errors="replace")})
        except subprocess.TimeoutExpired as exc:
            output = (str(exc.stdout or "") + str(exc.stderr or "")).encode()
            return self.record("repo_test_matrix","global","FAILED",
                               hashlib.sha256(output).hexdigest(),
                               {"reason":"timeout","timeout_seconds":timeout_seconds})

    def probe_provider_runtime(self, model_id: str, division_id: str, principal_id: str,
                               prompt: str, approval_file: str) -> dict[str, Any]:
        """Verify a one-use Ed25519 approval, then run local-only Ollama inference."""
        self.require_entity("model_registration", division_id)
        self.require(("security_code_trust",), division_id)
        approval_path = self._safe_path(approval_file)
        approval = json.loads(approval_path.read_text(encoding="utf-8"))
        key_config = json.loads(os.getenv("BUDDY_PLATFORM_APPROVAL_KEYS_JSON","{}"))
        trusted = {}
        for key_id, value in key_config.items():
            key_path = self._safe_path(value["path"])
            trusted[key_id] = (key_path, value["sha256"])
        if not trusted:
            raise GateBlocked("No externally pinned approval public keys are configured.")
        from buddy.orchestrator.master_frontier_engine import ApprovalGate, SQLiteEvidenceLedger, ExecutionBlocked
        ledger = SQLiteEvidenceLedger(self.repo_root / "artifacts" / "telemetry" / "buddy_evidence.db")
        gate = ApprovalGate(ledger, trusted)
        inputs_hash = hashlib.sha256(canonical_json({"model_id":model_id,"division_id":division_id,
                                                       "prompt_sha256":hashlib.sha256(prompt.encode()).hexdigest()})).hexdigest()
        try:
            gate.verify_and_consume(approval, principal_id=principal_id,
                                    capability_id="buddy.model.inference", inputs_hash=inputs_hash,
                                    commit_sha=self.commit_sha, required_scope="model_inference")
        except ExecutionBlocked as exc:
            raise GateBlocked(f"Approval verification failed: {exc}") from exc
        with self._connect() as conn:
            row = conn.execute("SELECT base_model,artifact_sha256 FROM model_registry WHERE model_id=? AND division_id=? AND commit_sha=?",
                               (model_id,division_id,self.commit_sha)).fetchone()
        if not row:
            raise GateBlocked("Model is not registered for this exact commit.")
        from buddy.learning.ollama_runtime import OllamaLocalRuntime
        runtime = OllamaLocalRuntime(os.getenv("OLLAMA_HOST","http://127.0.0.1:11434"),timeout_seconds=30)
        inventory = runtime.list_models()
        names = {item.get("name") for item in inventory.get("models",[]) if isinstance(item,dict)}
        if row["base_model"] not in names:
            raise GateBlocked("Registered local runtime model is not loaded in Ollama.")
        result = runtime.chat(row["base_model"],[{"role":"user","content":prompt}])
        response = str(result.get("response",""))
        response_digest = hashlib.sha256(response.encode("utf-8")).hexdigest()
        receipt = self.record("provider_runtime",division_id,"PASSED",row["artifact_sha256"],
                              {"model_id":model_id,"response_sha256":response_digest,
                               "runtime":"ollama_local","remote_fallback":False,
                               "prompt_sha256":hashlib.sha256(prompt.encode()).hexdigest()})
        return {"status":"PASSED","response":response,"receipt":receipt.to_dict(),
                "runtime":"ollama_local","remote_fallback":False}

    def certify(self) -> StageReceipt:
        self.require(("curriculum_compiler","repo_quality_installer","security_code_trust","repo_test_matrix"))
        with self._connect() as conn:
            models = conn.execute("SELECT model_id,division_id FROM model_registry WHERE commit_sha=?",
                                  (self.commit_sha,)).fetchall()
        if len(models) != 120 or len({row["division_id"] for row in models}) != 120:
            raise GateBlocked(f"Full certification requires 120 distinct registered targets; found {len(models)}.")
        for row in models:
            self.require_entity("dataset_ingestion", row["division_id"])
            self.require_entity("model_registration", row["division_id"])
            self.require_entity("provider_runtime", row["division_id"])
        digest = hashlib.sha256(canonical_json({"commit":self.commit_sha,"models":120,
            "stages":list(STAGES[:-1])})).hexdigest()
        return self.record("full_system_certification","global","PASSED",digest,
                           {"models":120,"required_stages":list(STAGES[:-1]),"commit_sha":self.commit_sha})

    def status(self) -> dict[str, Any]:
        self._require_identity()
        expected_ids = self.expected_division_ids()
        with self._connect() as conn:
            receipts = conn.execute(
                "SELECT * FROM stage_receipts WHERE commit_sha=? ORDER BY created_at DESC, id DESC LIMIT 1000",
                (self.commit_sha,),
            ).fetchall()
            models = conn.execute(
                "SELECT COUNT(*) total FROM model_registry WHERE commit_sha=?", (self.commit_sha,)
            ).fetchone()["total"]
        latest: dict[tuple[str, str], sqlite3.Row] = {}
        for row in receipts:
            latest.setdefault((row["stage"], row["entity_id"]), row)
        per_target_stages = {"dataset_ingestion", "model_registration", "provider_runtime"}
        stages: dict[str, Any] = {}
        for stage in STAGES:
            if stage in per_target_stages:
                rows = [latest.get((stage, entity_id)) for entity_id in expected_ids]
                passed_ids = [
                    entity_id for entity_id, row in zip(expected_ids, rows)
                    if row is not None and row["status"] == "PASSED" and self.verify_receipt(row)
                ]
                failed_ids = [entity_id for entity_id in expected_ids if entity_id not in set(passed_ids)]
                stages[stage] = {
                    "status": "PASSED" if len(expected_ids) == 120 and len(passed_ids) == 120 else "BLOCKED",
                    "completed_entities": len(passed_ids),
                    "expected_entities": 120,
                    "failed_or_missing_entities": failed_ids,
                    "receipt_fresh": len(expected_ids) == 120 and len(passed_ids) == 120,
                }
            else:
                row = latest.get((stage, "global"))
                valid = bool(row is not None and row["status"] == "PASSED" and self.verify_receipt(row))
                stages[stage] = {
                    "status": "PASSED" if valid else "BLOCKED",
                    "latest_receipt": row["id"] if row is not None else None,
                    "latest_attempt_status": row["status"] if row is not None else None,
                    "receipt_fresh": valid,
                }
        return {
            "commit_sha": self.commit_sha,
            "models_registered": models,
            "expected_model_targets": 120,
            "stages": stages,
            "receipts": [
                {"id": row["id"], "stage": row["stage"], "entity_id": row["entity_id"],
                 "status": row["status"], "created_at": row["created_at"]}
                for row in receipts
            ],
            "truth_boundary": (
                "Dataset ingestion, model registration, and provider runtime pass only when "
                "all 120 exact-target receipts are current, signed, and PASSED."
            ),
        }
