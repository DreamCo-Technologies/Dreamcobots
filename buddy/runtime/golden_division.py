"""Shared, fail-closed runtime primitives for generated Golden Division adapters."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import threading
import uuid
from typing import Any


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256_json(value: Any) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def validate_json_schema(value: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    """Validate the bounded JSON Schema subset used by division I/O contracts."""
    errors: list[str] = []
    expected = schema.get("type")
    type_map = {
        "object": dict, "array": list, "string": str, "integer": int,
        "number": (int, float), "boolean": bool,
    }
    if expected in type_map:
        actual = type_map[expected]
        if expected == "integer" and isinstance(value, bool):
            errors.append(f"{path}: expected integer")
            return errors
        if expected == "number" and isinstance(value, bool):
            errors.append(f"{path}: expected number")
            return errors
        if not isinstance(value, actual) or (expected == "number" and not isinstance(value, (int, float))):
            errors.append(f"{path}: expected {expected}")
            return errors
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: value is not in enum")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}.{key}: required property missing")
        properties = schema.get("properties", {})
        for key, item in value.items():
            if key in properties:
                errors.extend(validate_json_schema(item, properties[key], f"{path}.{key}"))
            elif schema.get("additionalProperties") is False:
                errors.append(f"{path}.{key}: additional property is not allowed")
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        for index, item in enumerate(value):
            errors.extend(validate_json_schema(item, schema["items"], f"{path}[{index}]"))
    return errors


def verify_receipt(receipt: dict[str, Any], signing_key: str | bytes | None = None) -> bool:
    """Verify receipt integrity and, when available, its HMAC authenticity."""
    body = dict(receipt)
    digest = body.pop("receipt_sha256", None)
    signature = body.get("signature")
    # The signature field is canonicalized as null before hashing; the actual
    # signature authenticates the resulting digest.
    body["signature"] = None
    if not isinstance(digest, str) or not hmac.compare_digest(hashlib.sha256(canonical_json(body)).hexdigest(), digest):
        return False
    if receipt.get("signature_status") == "SIGNED":
        key = signing_key or os.environ.get("DREAMCO_RECEIPT_HMAC_KEY")
        if not key:
            return False
        key_bytes = key.encode("utf-8") if isinstance(key, str) else key
        expected = hmac.new(key_bytes, digest.encode("ascii"), hashlib.sha256).hexdigest()
        return isinstance(signature, str) and hmac.compare_digest(signature, expected)
    return receipt.get("signature_status") == "UNSIGNED" and signature is None


class GoldenDivisionEngine:
    """Baseline runtime: health checks work; domain work remains explicitly unimplemented."""

    def __init__(self, division_dir: Path):
        self.division_dir = Path(division_dir).resolve()
        self.manifest = self._load_json(self.division_dir / ".dreamco" / "capability.json")
        self.contract = self._load_json(self.division_dir / "schemas" / "io_contract.json")
        if self.manifest.get("owner_repo") != "DreamCo-Technologies/Dreamcobots":
            raise ValueError("division manifest owner_repo is invalid")
        if self.manifest.get("lifecycle_stage") not in {
            "DISCOVERED", "CONFIGURED", "IMPLEMENTED", "REPOSITORY_TESTED",
            "SANDBOX_VERIFIED", "INTEGRATION_VERIFIED", "LIVE_VERIFIED", "PRODUCTION_READY",
        }:
            raise ValueError("division manifest lifecycle_stage is invalid")
        self._receipts: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _load_json(path: Path) -> dict[str, Any]:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"{path} must contain a JSON object")
        return data

    @property
    def division_id(self) -> str:
        return str(self.manifest["division_id"])

    def execute_domain_logic(self, payload: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError("Domain implementation has not been registered for this division")

    def run(self, payload: dict[str, Any], *, commit_sha: str = "UNPINNED", dry_run: bool = True) -> dict[str, Any]:
        input_schema = self.contract.get("input_schema", {})
        errors = validate_json_schema(payload, input_schema)
        if errors:
            raise ValueError("input contract failed: " + "; ".join(errors))
        if not isinstance(dry_run, bool):
            raise ValueError("dry_run must be a boolean")
        idempotency_key = hashlib.sha256(
            self.division_id.encode("utf-8") + b":" + canonical_json({"payload": payload, "commit_sha": commit_sha, "dry_run": dry_run})
        ).hexdigest()
        with self._lock:
            cached = self._receipts.get(idempotency_key)
            if cached is not None:
                return dict(cached)

        action = payload.get("action")
        error_code = None
        if not dry_run:
            status = "BLOCKED"
            output = {"status": status, "division_id": self.division_id, "domain_capabilities_verified": False,
                      "error_code": "LIVE_EXECUTION_NOT_ENABLED"}
        elif action == "health_check":
            status = "BASELINE_ONLY"
            output = {"status": status, "division_id": self.division_id, "domain_capabilities_verified": False,
                      "artifacts": [], "evidence_scope": "baseline_health_check_only"}
        else:
            try:
                output = self.execute_domain_logic(payload)
                if not isinstance(output, dict):
                    raise TypeError("domain output must be a JSON object")
                status = str(output.get("status", "UNVERIFIED"))
                output.setdefault("division_id", self.division_id)
                output.setdefault("domain_capabilities_verified", False)
            except NotImplementedError:
                status = "NOT_IMPLEMENTED"
                error_code = "DOMAIN_HANDLER_NOT_REGISTERED"
                output = {"status": status, "division_id": self.division_id,
                          "domain_capabilities_verified": False, "error_code": error_code}
            except Exception as exc:
                status = "FAILED"
                error_code = type(exc).__name__
                output = {"status": status, "division_id": self.division_id,
                          "domain_capabilities_verified": False, "error_code": error_code}

        output_errors = validate_json_schema(output, self.contract.get("output_schema", {}))
        if output_errors:
            status = "FAILED"
            error_code = "OUTPUT_CONTRACT_VALIDATION_FAILED"
            output = {"status": status, "division_id": self.division_id,
                      "domain_capabilities_verified": False, "error_code": error_code}

        safe_summary = {
            "status": status,
            "division_id": self.division_id,
            "domain_capabilities_verified": bool(output.get("domain_capabilities_verified", False)),
            "artifact_count": len(output.get("artifacts", [])) if isinstance(output.get("artifacts"), list) else 0,
            "error_code": error_code or output.get("error_code"),
            "evidence_scope": output.get("evidence_scope", "domain_execution_not_verified"),
        }
        body = {
            "schema": "dreamco.golden_division_receipt.v1",
            "receipt_id": str(uuid.uuid5(uuid.NAMESPACE_URL, idempotency_key)),
            "idempotency_key": idempotency_key,
            "division_id": self.division_id,
            "division_number": self.manifest["division_number"],
            "commit_sha": commit_sha,
            "status": status,
            "dry_run": dry_run,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "input_sha256": sha256_json(payload),
            "output_sha256": sha256_json(output),
            "output_summary": safe_summary,
            "signature_status": "SIGNED" if os.environ.get("DREAMCO_RECEIPT_HMAC_KEY") else "UNSIGNED",
            "signature": None,
        }
        digest = hashlib.sha256(canonical_json(body)).hexdigest()
        body["receipt_sha256"] = digest
        key = os.environ.get("DREAMCO_RECEIPT_HMAC_KEY")
        if key:
            body["signature"] = hmac.new(key.encode("utf-8"), digest.encode("ascii"), hashlib.sha256).hexdigest()
        with self._lock:
            self._receipts[idempotency_key] = dict(body)
        return body


def generate_synthetic_examples(
    templates: list[dict[str, Any]], *, division_id: str, seed: str,
    generator_version: str = "1.0.0", holdout_fraction: float = 0.2,
) -> list[dict[str, Any]]:
    """Generate metadata-wrapped examples from division-authored templates only."""
    if not 0.0 < holdout_fraction < 1.0:
        raise ValueError("holdout_fraction must be between 0 and 1")
    if not division_id or not seed:
        raise ValueError("division_id and seed are required")
    results = []
    for template in templates:
        if not isinstance(template, dict) or not isinstance(template.get("template_id"), str) or not isinstance(template.get("task_prompt"), str):
            raise ValueError("each template requires string template_id and task_prompt fields")
        group_id = str(template.get("group_id") or template["template_id"])
        split_digest = hashlib.sha256(f"{seed}:{group_id}".encode("utf-8")).digest()
        split = "holdout" if int.from_bytes(split_digest[:8], "big") / (2**64) < holdout_fraction else "train"
        record = {
            "example_id": hashlib.sha256(f"{division_id}:{seed}:{template['template_id']}".encode("utf-8")).hexdigest()[:24],
            "group_id": group_id,
            "division_id": division_id,
            "task_prompt": template["task_prompt"],
            "generator": "dreamco-authored-template-synthesizer",
            "generator_version": generator_version,
            "source_refs": list(template.get("source_refs", [])),
            "rights_review_ref": template.get("rights_review_ref"),
            "rights_status": "PENDING_REVIEW",
            "privacy_review": "PENDING_REVIEW",
            "training_use_status": "NOT_APPROVED_FOR_TRAINING",
            "split": split,
        }
        record["content_sha256"] = sha256_json(record)
        results.append(record)
    return results


def evaluate_cases(cases: list[dict[str, Any]], *, evaluation_id: str) -> dict[str, Any]:
    """Score exact expected/actual fixtures; this is not a domain certification."""
    if not evaluation_id:
        raise ValueError("evaluation_id is required")
    if not cases:
        return {"evaluation_id": evaluation_id, "status": "NO_EVIDENCE", "sample_count": 0, "passed": 0, "pass_rate": None}
    passed = 0
    for case in cases:
        if not isinstance(case, dict) or "expected" not in case or "actual" not in case:
            raise ValueError("each evaluation case requires expected and actual")
        passed += int(case["expected"] == case["actual"])
    count = len(cases)
    rate = passed / count
    return {
        "evaluation_id": evaluation_id,
        "status": "PASS" if passed == count else "FAIL",
        "sample_count": count,
        "passed": passed,
        "pass_rate": round(rate, 6),
        "certification": "NOT_GRANTED",
        "limitations": ["Exact fixture comparison only; domain validity requires independent benchmark and holdout review."],
    }
