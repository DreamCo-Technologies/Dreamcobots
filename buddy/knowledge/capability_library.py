"""Evidence-backed software capability profiles and project stack matching.

This is a technical-profile layer, not a replacement for DreamCo's capability
taxonomy, 38-ecosystem discovery registry, 531-candidate queue, or Bootcamp
study-guide registry. Candidate metadata never implies package identity,
license approval, execution permission, or mastery.
"""
from __future__ import annotations
from contextlib import closing
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
import threading
from typing import Any, Literal
from urllib.parse import urlparse

TechCategory = Literal["language", "framework", "package", "database", "runtime", "tool"]
VerificationStage = Literal["researched", "documented", "installed", "tested", "benchmarked", "verified"]
STAGE_ORDER = {name: index for index, name in enumerate(
    ("researched", "documented", "installed", "tested", "benchmarked", "verified"), start=1
)}
RECEIPT_SCHEMA = "dreamco.capability_evidence.v1"
ROOT = Path(__file__).resolve().parents[2]


@dataclass
class TechnologyProfile:
    """Structured technical profile. Metadata is descriptive until evidence promotes it."""
    tech_id: str
    name: str
    category: TechCategory
    description: str
    human_use_cases: list[str]
    buildable_software: list[str]
    compatible_with: list[str]
    strengths: list[str]
    weaknesses: list[str]
    performance_notes: str
    security_notes: str
    dependencies: list[str]
    license_spdx: str
    learning_difficulty: Literal["beginner", "intermediate", "advanced"]
    install_command: str
    hardware_requirements: str
    cost_model: str
    alternatives: list[str]
    official_docs_url: str
    examples: list[str]
    tested_capabilities: list[str] = field(default_factory=list)
    verification_stage: VerificationStage = "researched"
    evidence_ref: str | None = None
    verified_at: str | None = None
    offline_capable: bool = False
    tags: list[str] = field(default_factory=list)
    supported_platforms: list[str] = field(default_factory=list)
    min_ram_gb: float | None = None
    required_accelerators: list[str] = field(default_factory=list)


class CapabilityEvidenceError(ValueError):
    """Evidence is absent, malformed, mismatched, or not a passing receipt."""


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _validate_profile(profile: TechnologyProfile) -> None:
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,119}", profile.tech_id):
        raise ValueError("tech_id must be a stable lowercase identifier")
    if not profile.name.strip() or not profile.description.strip():
        raise ValueError("name and description are required")
    if profile.category not in {"language", "framework", "package", "database", "runtime", "tool"}:
        raise ValueError("unsupported technology category")
    if profile.learning_difficulty not in {"beginner", "intermediate", "advanced"}:
        raise ValueError("invalid learning_difficulty")
    if not profile.license_spdx.strip():
        raise ValueError("license_spdx must be explicit; use 'NOASSERTION' when unknown")
    if not profile.official_docs_url.startswith("https://") or not urlparse(profile.official_docs_url).netloc:
        raise ValueError("official_docs_url must be a valid HTTPS URL")
    if profile.min_ram_gb is not None and profile.min_ram_gb < 0:
        raise ValueError("min_ram_gb cannot be negative")
    if profile.verification_stage != "researched":
        raise ValueError("register_technology accepts only researched profiles; use record_verification with a receipt to advance")


class CapabilityLibrary:
    """Local SQLite profile index with append-only, evidence-backed promotions."""
    def __init__(self, db_path: str | Path | None = None, *, evidence_root: str | Path | None = None) -> None:
        resolved = Path(db_path or os.getenv("BUDDY_CAPABILITY_LIBRARY_DB_PATH")
                        or ROOT / ".dreamco" / "capability-library.sqlite3").expanduser()
        resolved.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db_path = str(resolved)
        self.evidence_root = Path(evidence_root or ROOT).resolve()
        self._lock = threading.RLock()
        self._init_schema()
        if self.db_path != ":memory:":
            os.chmod(self.db_path, 0o600)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=15, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=15000")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _init_schema(self) -> None:
        with self._lock, closing(self._connect()) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS technology_profiles (
                    tech_id TEXT PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
                    license_spdx TEXT NOT NULL, learning_difficulty TEXT NOT NULL,
                    verification_stage TEXT NOT NULL CHECK (verification_stage IN
                      ('researched','documented','installed','tested','benchmarked','verified')),
                    evidence_ref TEXT, verified_at TEXT,
                    offline_capable INTEGER NOT NULL CHECK (offline_capable IN (0,1)),
                    profile_json TEXT NOT NULL, updated_at TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS capability_evidence (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tech_id TEXT NOT NULL REFERENCES technology_profiles(tech_id),
                    stage TEXT NOT NULL, evidence_ref TEXT NOT NULL,
                    receipt_sha256 TEXT NOT NULL, recorded_at TEXT NOT NULL,
                    UNIQUE (tech_id, stage, receipt_sha256)
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tech_category_stage ON technology_profiles(category, verification_stage)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tech_offline ON technology_profiles(offline_capable, category)")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS technology_candidates (
                    candidate_id TEXT PRIMARY KEY, name TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status='seed_candidate_unverified'),
                    candidate_json TEXT NOT NULL, imported_at TEXT NOT NULL
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_candidate_name ON technology_candidates(name)")

    def _load_receipt(self, evidence_ref: str, tech_id: str, stage: str) -> tuple[dict[str, Any], str]:
        if not isinstance(evidence_ref, str) or not evidence_ref.strip():
            raise CapabilityEvidenceError("evidence_ref is required")
        candidate = (self.evidence_root / evidence_ref).resolve()
        if self.evidence_root not in candidate.parents or not candidate.is_file():
            raise CapabilityEvidenceError("evidence_ref must resolve to an existing file inside the evidence root")
        try:
            raw = candidate.read_bytes()
            receipt = json.loads(raw)
        except (OSError, json.JSONDecodeError) as exc:
            raise CapabilityEvidenceError("evidence_ref must contain a valid JSON evidence receipt") from exc
        required = {"schema", "tech_id", "stage", "result", "run_id", "commit_sha", "artifact_ref", "artifact_sha256"}
        if not isinstance(receipt, dict) or not required.issubset(receipt):
            raise CapabilityEvidenceError("evidence receipt is missing required fields")
        if receipt["schema"] != RECEIPT_SCHEMA or receipt["tech_id"] != tech_id or receipt["stage"] != stage:
            raise CapabilityEvidenceError("evidence receipt schema, technology ID, or stage does not match")
        if receipt["result"] != "passed":
            raise CapabilityEvidenceError("only passing evidence receipts can promote a profile")
        if not isinstance(receipt["run_id"], str) or not receipt["run_id"].strip():
            raise CapabilityEvidenceError("evidence receipt run_id is required")
        if not re.fullmatch(r"[0-9a-f]{40}", str(receipt["commit_sha"])):
            raise CapabilityEvidenceError("evidence receipt commit_sha must be a 40-character Git SHA")
        if not re.fullmatch(r"[0-9a-f]{64}", str(receipt["artifact_sha256"])):
            raise CapabilityEvidenceError("evidence receipt artifact_sha256 must be a SHA-256 digest")
        artifact_path = (self.evidence_root / str(receipt["artifact_ref"])).resolve()
        if self.evidence_root not in artifact_path.parents or not artifact_path.is_file():
            raise CapabilityEvidenceError("evidence artifact must exist inside the evidence root")
        import hashlib
        actual_artifact_digest = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
        if actual_artifact_digest != receipt["artifact_sha256"]:
            raise CapabilityEvidenceError("evidence artifact digest does not match the receipt")
        return receipt, hashlib.sha256(raw).hexdigest()

    def register_technology(self, profile: TechnologyProfile) -> dict[str, Any]:
        """Insert/update descriptive metadata without permitting a verified-stage shortcut."""
        _validate_profile(profile)
        now = _utcnow()
        payload = asdict(profile)
        payload["verified_at"] = None
        payload["evidence_ref"] = None
        with self._lock, self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                existing = conn.execute("SELECT verification_stage,profile_json FROM technology_profiles WHERE tech_id=?", (profile.tech_id,)).fetchone()
                if existing:
                    prior = json.loads(existing["profile_json"])
                    payload.update(
                        verification_stage=existing["verification_stage"],
                        evidence_ref=prior.get("evidence_ref"),
                        verified_at=prior.get("verified_at"),
                        tested_capabilities=prior.get("tested_capabilities", []),
                    )
                persisted_stage = payload["verification_stage"]
                conn.execute("""
                    INSERT INTO technology_profiles (
                      tech_id,name,category,license_spdx,learning_difficulty,verification_stage,
                      evidence_ref,verified_at,offline_capable,profile_json,updated_at
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(tech_id) DO UPDATE SET
                      name=excluded.name, category=excluded.category, license_spdx=excluded.license_spdx,
                      learning_difficulty=excluded.learning_difficulty,
                      verification_stage=excluded.verification_stage,
                      evidence_ref=excluded.evidence_ref, verified_at=excluded.verified_at,
                      offline_capable=excluded.offline_capable,
                      profile_json=excluded.profile_json, updated_at=excluded.updated_at
                """, (profile.tech_id, profile.name, profile.category, profile.license_spdx,
                      profile.learning_difficulty, persisted_stage, payload.get("evidence_ref"),
                      payload.get("verified_at"), int(profile.offline_capable),
                      json.dumps(payload, sort_keys=True), now))
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return payload

    def record_verification(self, *, tech_id: str, new_stage: VerificationStage,
                            evidence_ref: str, tested_capabilities: list[str] | None = None) -> dict[str, Any]:
        """Advance exactly one lifecycle step using a matching, passing, immutable receipt."""
        if new_stage not in STAGE_ORDER:
            raise ValueError(f"Unknown verification stage '{new_stage}'")
        with self._lock, self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute("SELECT profile_json,verification_stage FROM technology_profiles WHERE tech_id=?", (tech_id,)).fetchone()
                if row is None:
                    raise KeyError(f"Technology '{tech_id}' not found")
                current = row["verification_stage"]
                if STAGE_ORDER[new_stage] != STAGE_ORDER[current] + 1:
                    raise ValueError(f"Promotion must advance exactly one stage from '{current}'")
                _, digest = self._load_receipt(evidence_ref, tech_id, new_stage)
                profile = json.loads(row["profile_json"])
                caps = sorted(set(profile.get("tested_capabilities", [])) | set(tested_capabilities or []))
                now = _utcnow()
                profile.update(verification_stage=new_stage, evidence_ref=evidence_ref,
                               verified_at=now if new_stage == "verified" else None,
                               tested_capabilities=caps)
                conn.execute("""
                    UPDATE technology_profiles SET verification_stage=?, evidence_ref=?,
                      verified_at=?, profile_json=?, updated_at=? WHERE tech_id=?
                """, (new_stage, evidence_ref, profile["verified_at"], json.dumps(profile, sort_keys=True), now, tech_id))
                conn.execute("""
                    INSERT INTO capability_evidence(tech_id,stage,evidence_ref,receipt_sha256,recorded_at)
                    VALUES(?,?,?,?,?)
                """, (tech_id, new_stage, evidence_ref, digest, now))
                conn.execute("COMMIT")
                return profile
            except Exception:
                conn.execute("ROLLBACK")
                raise

    def import_seed_candidates(self, catalog_path: str | Path | None = None) -> int:
        """Import metadata-only discovery candidates without promoting or executing them."""
        path = Path(catalog_path or ROOT / "data" / "buddy-library-seed-catalog.json").resolve()
        if not path.is_file():
            raise FileNotFoundError("Buddy library seed catalog was not found")
        catalog = json.loads(path.read_text(encoding="utf-8"))
        if catalog.get("schema") != "dreamco.buddy_library_seed_catalog.v1":
            raise ValueError("unsupported library seed catalog schema")
        candidates = catalog.get("candidates")
        if not isinstance(candidates, list) or catalog.get("unique_candidate_count") != len(candidates):
            raise ValueError("seed candidate inventory count is missing or inconsistent")
        seen: set[str] = set()
        rows: list[tuple[str, str, str, str, str]] = []
        now = _utcnow()
        for item in candidates:
            if not isinstance(item, dict):
                raise ValueError("seed candidate rows must be objects")
            candidate_id = str(item.get("id", "")).strip()
            name = str(item.get("name", "")).strip()
            rights = item.get("rights") if isinstance(item.get("rights"), dict) else {}
            if not candidate_id or not name or candidate_id in seen:
                raise ValueError("seed candidates require unique IDs and non-empty names")
            if item.get("status") != "seed_candidate_unverified":
                raise ValueError(f"{candidate_id}: candidate status must remain unverified")
            if rights.get("execution") != "prohibited_by_seed_catalog":
                raise ValueError(f"{candidate_id}: execution must remain prohibited")
            if rights.get("download") not in {"pending", "prohibited"}:
                raise ValueError(f"{candidate_id}: download permission must remain pending or prohibited")
            if rights.get("evaluation") not in {"pending", "prohibited"}:
                raise ValueError(f"{candidate_id}: evaluation permission must remain pending or prohibited")
            if rights.get("training") not in {"pending", "prohibited"}:
                raise ValueError(f"{candidate_id}: training permission must remain pending or prohibited")
            seen.add(candidate_id)
            rows.append((candidate_id, name, "seed_candidate_unverified",
                         json.dumps(item, sort_keys=True), now))
        with self._lock, closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                conn.executemany("""
                    INSERT INTO technology_candidates(candidate_id,name,status,candidate_json,imported_at)
                    VALUES(?,?,?,?,?)
                    ON CONFLICT(candidate_id) DO UPDATE SET
                      name=excluded.name, status=excluded.status,
                      candidate_json=excluded.candidate_json, imported_at=excluded.imported_at
                """, rows)
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return len(rows)

    def candidate_count(self) -> int:
        with self._lock, closing(self._connect()) as conn:
            row = conn.execute("SELECT COUNT(*) AS count FROM technology_candidates").fetchone()
        return int(row["count"])

    def search_candidates(self, query: str) -> list[dict[str, Any]]:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("candidate query is required")
        pattern = f"%{query.strip()}%"
        with self._lock, closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT candidate_json FROM technology_candidates WHERE name LIKE ? COLLATE NOCASE OR candidate_json LIKE ? COLLATE NOCASE ORDER BY name LIMIT 50",
                (pattern, pattern),
            ).fetchall()
        return [json.loads(row["candidate_json"]) for row in rows]

    def get_technology(self, tech_id: str) -> dict[str, Any] | None:
        with self._lock, closing(self._connect()) as conn:
            row = conn.execute("SELECT profile_json FROM technology_profiles WHERE tech_id=?", (tech_id,)).fetchone()
        return json.loads(row["profile_json"]) if row else None

    def search(self, *, query: str | None = None, category: str | None = None,
               min_stage: VerificationStage | None = None, offline_only: bool = False) -> list[dict[str, Any]]:
        if min_stage is not None and min_stage not in STAGE_ORDER:
            raise ValueError("invalid min_stage")
        sql = "SELECT profile_json FROM technology_profiles WHERE 1=1"
        params: list[Any] = []
        if category:
            sql += " AND category=?"
            params.append(category)
        if offline_only:
            sql += " AND offline_capable=1"
        if query and query.strip():
            sql += " AND (name LIKE ? COLLATE NOCASE OR profile_json LIKE ? COLLATE NOCASE)"
            pattern = f"%{query.strip()}%"
            params.extend((pattern, pattern))
        with self._lock, self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        results = [json.loads(row["profile_json"]) for row in rows]
        if min_stage:
            threshold = STAGE_ORDER[min_stage]
            results = [item for item in results if STAGE_ORDER[item["verification_stage"]] >= threshold]
        return results

    def match_project_stack(self, *, project_brief: str, require_verified: bool = False,
                            offline_only: bool = False, allowed_licenses: set[str] | None = None,
                            platform: str | None = None, available_ram_gb: float | None = None,
                            available_accelerators: set[str] | None = None) -> dict[str, Any]:
        """Return an explainable stack; never imply completeness when a core layer is absent."""
        if not isinstance(project_brief, str) or not project_brief.strip():
            raise ValueError("project_brief is required")
        tokens = {t for t in re.findall(r"[a-z0-9+#.-]+", project_brief.lower()) if len(t) >= 2}
        candidates = self.search(min_stage="verified" if require_verified else None, offline_only=offline_only)
        licenses = {x.casefold().strip() for x in allowed_licenses} if allowed_licenses is not None else None
        accelerators = {x.casefold() for x in (available_accelerators or set())}
        buckets: dict[str, list[tuple[float, dict[str, Any], list[str]]]] = {
            key: [] for key in ("language", "framework", "database", "package", "runtime", "tool")
        }
        excluded = {"license": 0, "platform": 0, "hardware": 0}
        for item in candidates:
            if licenses is not None and item["license_spdx"].casefold().strip() not in licenses:
                excluded["license"] += 1
                continue
            platforms = {x.casefold() for x in item.get("supported_platforms", [])}
            if platform and platforms and platform.casefold() not in platforms:
                excluded["platform"] += 1
                continue
            if available_ram_gb is not None and item.get("min_ram_gb") is not None and item["min_ram_gb"] > available_ram_gb:
                excluded["hardware"] += 1
                continue
            required = {x.casefold() for x in item.get("required_accelerators", [])}
            if required and not required.issubset(accelerators):
                excluded["hardware"] += 1
                continue
            searchable = " ".join([item["name"], item["description"], *item.get("human_use_cases", []),
                *item.get("buildable_software", []), *item.get("tested_capabilities", []), *item.get("tags", [])]).casefold()
            hits = sorted(token for token in tokens if token in searchable)
            if not hits or item["category"] not in buckets:
                continue
            score = round(len(hits) * 2 + STAGE_ORDER[item["verification_stage"]] * 0.75
                          + min(len(item.get("tested_capabilities", [])), 5) * 0.3, 3)
            buckets[item["category"]].append((score, item, hits))
        for rows in buckets.values():
            rows.sort(key=lambda row: (-row[0], row[1]["tech_id"]))
        excluded["incompatible"] = 0
        if buckets["language"]:
            language = buckets["language"][0][1]
            language_names = {language["name"].casefold(), language["tech_id"].casefold()}
            language_compat = {x.casefold() for x in language.get("compatible_with", [])}
            for category in ("framework", "database", "package", "runtime", "tool"):
                compatible_rows = []
                for row in buckets[category]:
                    candidate = row[1]
                    candidate_compat = {x.casefold() for x in candidate.get("compatible_with", [])}
                    reciprocal = candidate["name"].casefold() in language_compat or candidate["tech_id"].casefold() in language_compat
                    direct = bool(language_names & candidate_compat)
                    if direct or reciprocal:
                        compatible_rows.append(row)
                    else:
                        excluded["incompatible"] += 1
                buckets[category] = compatible_rows

        def explain(key: str, index: int = 0) -> dict[str, Any] | None:
            rows = buckets[key]
            if index >= len(rows):
                return None
            score, item, hits = rows[index]
            return {"profile": item, "score": score, "matched_terms": hits,
                    "verification_stage": item["verification_stage"], "evidence_ref": item.get("evidence_ref")}
        missing = [key for key in ("language", "framework", "database") if not buckets[key]]
        return {
            "project_brief": project_brief,
            "constraints": {"require_verified": require_verified, "offline_only": offline_only,
                "allowed_licenses": sorted(licenses) if licenses is not None else None,
                "platform": platform, "available_ram_gb": available_ram_gb,
                "available_accelerators": sorted(accelerators)},
            "recommended_stack": {"language": explain("language"), "framework": explain("framework"),
                "database": explain("database"), "packages": [explain("package", i) for i in range(min(4, len(buckets["package"])))],
                "runtime": explain("runtime"), "tools": [explain("tool", i) for i in range(min(4, len(buckets["tool"]))) ]},
            "stack_complete": not missing, "missing_core_layers": missing,
            "matched_total": sum(len(rows) for rows in buckets.values()),
            "excluded_by_constraints": excluded,
            "catalog_scope": "registered_profiles_only_not_worldwide_complete",
        }


    def recommend_arena_language(
        self, *, challenge_id: str, environment: str,
        arena_db_path: str | Path | None = None,
        min_games: int = 6, min_distinct_inputs: int = 2,
    ) -> dict[str, Any]:
        """Recommend only from complete, passing, same-challenge/same-environment arena evidence.

        This does not promote a technology profile or claim a universal language
        winner. Missing or weak evidence returns an explicit non-recommendation.
        """
        if not isinstance(challenge_id, str) or not challenge_id.strip():
            raise ValueError("challenge_id is required")
        if not isinstance(environment, str) or not environment.strip():
            raise ValueError("environment is required; cross-platform results cannot be mixed")
        if min_games < 1 or min_distinct_inputs < 1:
            raise ValueError("minimum evidence thresholds must be positive")
        evidence_path = Path(
            arena_db_path or os.getenv("BUDDY_ARENA_EVIDENCE_DB_PATH")
            or ROOT / "artifacts" / "telemetry" / "buddy_evidence.db"
        ).expanduser()
        if not evidence_path.is_file():
            return {
                "status": "evidence_unavailable",
                "challenge_id": challenge_id,
                "environment": environment,
                "recommended_language": None,
                "reason": "Arena evidence database is not available.",
            }
        required_languages = {"python", "c", "rust", "swift"}
        try:
            with closing(sqlite3.connect(str(evidence_path))) as conn:
                conn.row_factory = sqlite3.Row
                tables = {row["name"] for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )}
                if not {"language_arena_runs", "language_arena_elo"}.issubset(tables):
                    return {
                        "status": "evidence_unavailable",
                        "challenge_id": challenge_id,
                        "environment": environment,
                        "recommended_language": None,
                        "reason": "Arena run or Elo evidence table is missing.",
                    }
                latest = conn.execute("""
                    SELECT * FROM (
                        SELECT r.*,
                               ROW_NUMBER() OVER (
                                 PARTITION BY r.language
                                 ORDER BY r.recorded_at DESC, r.id DESC
                               ) AS row_rank
                        FROM language_arena_runs AS r
                        WHERE r.challenge_id=? AND r.environment=?
                          AND r.toolchain_available=1 AND r.passed_tests=1
                          AND length(r.source_sha256)=64
                          AND r.source_sha256 NOT GLOB '*[^0-9a-f]*'
                          AND length(r.source_commit)=40
                          AND r.source_commit NOT GLOB '*[^0-9a-f]*'
                          AND length(r.test_input_sha256)=64
                          AND r.test_input_sha256 NOT GLOB '*[^0-9a-f]*'
                    ) WHERE row_rank=1
                """, (challenge_id, environment)).fetchall()
                ratings = conn.execute("""
                    SELECT language, rating, games
                    FROM language_arena_elo
                    WHERE challenge_id=? AND environment=?
                """, (challenge_id, environment)).fetchall()
                input_counts = conn.execute("""
                    SELECT language, COUNT(DISTINCT test_input_sha256) AS input_count
                    FROM language_arena_runs
                    WHERE challenge_id=? AND environment=?
                      AND toolchain_available=1 AND passed_tests=1
                      AND length(source_sha256)=64
                      AND source_sha256 NOT GLOB '*[^0-9a-f]*'
                      AND length(test_input_sha256)=64
                      AND test_input_sha256 NOT GLOB '*[^0-9a-f]*'
                    GROUP BY language
                """, (challenge_id, environment)).fetchall()
        except sqlite3.Error as exc:
            raise CapabilityEvidenceError("Could not read arena evidence database") from exc

        latest_by_language = {row["language"]: row for row in latest}
        rating_by_language = {row["language"]: row for row in ratings}
        inputs_by_language = {row["language"]: int(row["input_count"]) for row in input_counts}
        missing = sorted(required_languages - set(latest_by_language))
        if missing:
            return {
                "status": "insufficient_evidence",
                "challenge_id": challenge_id,
                "environment": environment,
                "recommended_language": None,
                "missing_languages": missing,
                "reason": "All four languages need passing receipts in the same challenge and environment.",
            }

        candidates: list[dict[str, Any]] = []
        below_threshold: list[str] = []
        for language in sorted(required_languages):
            row = latest_by_language[language]
            rating = rating_by_language.get(language)
            games = int(rating["games"]) if rating else 0
            distinct_inputs = inputs_by_language.get(language, 0)
            if games < min_games or distinct_inputs < min_distinct_inputs:
                below_threshold.append(language)
                continue
            candidates.append({
                "language": language,
                "owner_repo": row["owner_repo"],
                "elo_rating": float(rating["rating"]),
                "elo_games": games,
                "distinct_input_count": distinct_inputs,
                "exec_ms": float(row["exec_ms"]),
                "peak_rss_bytes": int(row["peak_rss_bytes"]) or None,
                "artifact_bytes": int(row["artifact_bytes"]),
                "source_sha256": row["source_sha256"],
                "source_commit": row["source_commit"],
                "test_input_sha256": row["test_input_sha256"],
            })
        if below_threshold:
            return {
                "status": "insufficient_evidence",
                "challenge_id": challenge_id,
                "environment": environment,
                "recommended_language": None,
                "below_threshold_languages": sorted(below_threshold),
                "minimum_games": min_games,
                "minimum_distinct_inputs": min_distinct_inputs,
                "reason": "The benchmark has not accumulated enough independent evidence for routing.",
            }
        candidates.sort(key=lambda item: (
            -item["elo_rating"], item["exec_ms"],
            item["peak_rss_bytes"] if item["peak_rss_bytes"] is not None else float("inf"),
            item["artifact_bytes"], item["language"],
        ))
        return {
            "status": "recommended",
            "challenge_id": challenge_id,
            "environment": environment,
            "scope": "same challenge and same environment only",
            "recommended_language": candidates[0]["language"],
            "reason": "Highest challenge-scoped Elo; execution time, RSS, and artifact size break ties.",
            "candidates": candidates,
        }


def seed_core_capability_library(library: CapabilityLibrary) -> int:
    """Seed only conservative, unverified profile drafts; no seed is auto-promoted."""
    profiles = [
        TechnologyProfile("lang-python", "Python", "language",
            "General-purpose language used for automation, backend services, data and AI workloads.",
            ["automation", "backend APIs", "data engineering", "AI research"],
            ["CLI tools", "REST APIs", "data pipelines", "model training"],
            ["FastAPI", "PyTorch", "PostgreSQL", "SQLite"], ["broad ecosystem", "readable syntax"],
            ["CPU-heavy Python code may need native extensions"], "Performance depends on workload and implementation.",
            "Pin dependencies and avoid unsafe dynamic execution.", ["CPython"], "PSF-2.0", "beginner",
            "python --version", "Runtime-specific; measure target workload.", "Free / open source",
            ["TypeScript", "Go", "Rust"], "https://docs.python.org/3/", ["Original CLI and API exercises"],
            verification_stage="researched", offline_capable=True, tags=["python", "backend", "automation", "ai"],
            supported_platforms=["linux", "macos", "windows"], min_ram_gb=0.5),
        TechnologyProfile("lang-typescript", "TypeScript", "language",
            "Typed JavaScript language for web, server and tooling projects.",
            ["web interfaces", "backend services", "developer tooling"], ["web applications", "Node.js services"],
            ["Node.js", "React", "Express"], ["static type checking", "large ecosystem"],
            ["Requires a build or type-check workflow"], "Runtime behavior is inherited from JavaScript engines.",
            "Do not expose secrets in browser bundles.", ["Node.js"], "Apache-2.0", "intermediate",
            "npm install --save-dev typescript", "Node.js and browser runtime requirements vary.", "Free / open source",
            ["JavaScript", "Dart"], "https://www.typescriptlang.org/docs/", ["Typed REST client exercise"],
            verification_stage="researched", offline_capable=True, tags=["typescript", "javascript", "web", "dashboard"],
            supported_platforms=["linux", "macos", "windows"], min_ram_gb=1.0),
        TechnologyProfile("db-sqlite", "SQLite", "database",
            "Embedded relational database suitable for local-first and single-node workloads.",
            ["local persistence", "embedded applications", "offline tools"], ["desktop apps", "local registries"],
            ["Python", "Rust", "Node.js"], ["zero-server setup", "transactional SQL"],
            ["Single-writer constraints make it unsuitable for some high-write multi-node workloads"],
            "Benchmark the actual workload and durability settings.", "Restrict file permissions and parameterize SQL.",
            ["SQLite library"], "Public-Domain", "beginner", "sqlite3", "Minimal embedded footprint.", "Free",
            ["PostgreSQL", "DuckDB"], "https://www.sqlite.org/docs.html", ["Transactional local registry exercise"],
            verification_stage="researched", offline_capable=True, tags=["sqlite", "database", "offline", "local"],
            supported_platforms=["linux", "macos", "windows"], min_ram_gb=0.02),
        TechnologyProfile("fw-fastapi", "FastAPI", "framework",
            "Python web framework for typed HTTP APIs and OpenAPI-described services.",
            ["REST APIs", "webhooks", "AI service gateways"], ["JSON APIs", "webhook receivers", "service backends"],
            ["Python", "Pydantic", "Uvicorn", "PostgreSQL", "SQLite"], ["request validation", "generated OpenAPI"],
            ["Requires an ASGI server for deployment"], "Measure latency and concurrency on the target workload.",
            "Use authenticated dependencies, strict input validation and explicit CORS policy.",
            ["Starlette", "Pydantic", "Uvicorn"], "MIT", "beginner",
            "python -m pip install fastapi uvicorn", "Python runtime; deployment resources vary.",
            "Free / open source", ["Django", "Flask", "Express"],
            "https://fastapi.tiangolo.com/", ["Typed API and request-validation exercise"],
            verification_stage="researched", offline_capable=True,
            tags=["python", "api", "backend", "rest", "web"],
            supported_platforms=["linux", "macos", "windows"], min_ram_gb=0.5),
        TechnologyProfile("pkg-pytorch", "PyTorch", "package",
            "Tensor and neural-network framework for CPU and supported accelerator training and inference.",
            ["deep learning", "model training", "tensor computation"], ["neural networks", "training loops", "inference pipelines"],
            ["Python", "NumPy", "Safetensors"], ["eager autograd", "broad model ecosystem"],
            ["Accelerator performance and wheel size vary by platform"], "Benchmark CPU, CUDA or MPS on the actual hardware.",
            "Prefer safetensors for untrusted checkpoints and pin compatible builds.",
            ["Python", "NumPy"], "BSD-3-Clause", "intermediate",
            "python -m pip install torch", "CPU works; accelerator support is platform and driver dependent.",
            "Free / open source", ["JAX", "MLX", "ONNX Runtime"],
            "https://pytorch.org/docs/stable/index.html", ["Small CPU-only training exercise"],
            verification_stage="researched", offline_capable=True,
            tags=["ai", "ml", "training", "neural", "tensor", "python"],
            supported_platforms=["linux", "macos", "windows"], min_ram_gb=4.0),
        TechnologyProfile("pkg-playwright", "Playwright", "package",
            "Browser automation and end-to-end testing framework for Chromium, Firefox and WebKit.",
            ["browser automation", "UI regression testing", "end-to-end testing"],
            ["browser smoke tests", "form workflows", "cross-browser test suites"],
            ["Python", "TypeScript", "Node.js"], ["auto-waiting locators", "browser-context isolation"],
            ["Browser binaries require separate installation and version management"],
            "Browser automation is I/O-bound; parallelism is constrained by browser memory and CPU.",
            "Use isolated contexts and avoid exposing stored credentials to untrusted pages.",
            ["Playwright browser binaries"], "Apache-2.0", "beginner",
            "python -m pip install playwright", "A modern CPU; browser binaries and memory requirements vary.",
            "Free / open source", ["Selenium", "Cypress"],
            "https://playwright.dev/docs/intro", ["Headless browser smoke-test exercise"],
            verification_stage="researched", offline_capable=True,
            tags=["testing", "e2e", "browser", "automation", "dashboard"],
            supported_platforms=["linux", "macos", "windows"], min_ram_gb=2.0),
    ]
    for profile in profiles:
        library.register_technology(profile)
    return len(profiles)
