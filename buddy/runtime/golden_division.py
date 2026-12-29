"""Shared, fail-closed runtime primitives for generated Golden Division adapters."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import threading
import uuid
from collections.abc import Callable, Mapping
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def canonical_json(value: Any) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def sha256_json(value: Any) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def validate_json_schema(
    value: Any, schema: dict[str, Any], path: str = "$"
) -> list[str]:
    """Validate the bounded JSON Schema subset used by division I/O contracts."""
    errors: list[str] = []
    expected = schema.get("type")
    type_map = {
        "object": dict,
        "array": list,
        "string": str,
        "integer": int,
        "number": (int, float),
        "boolean": bool,
    }
    if expected in type_map:
        actual = type_map[expected]
        if expected == "integer" and isinstance(value, bool):
            errors.append(f"{path}: expected integer")
            return errors
        if expected == "number" and isinstance(value, bool):
            errors.append(f"{path}: expected number")
            return errors
        if not isinstance(value, actual) or (
            expected == "number" and not isinstance(value, (int, float))
        ):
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
                errors.extend(
                    validate_json_schema(item, properties[key], f"{path}.{key}")
                )
            elif schema.get("additionalProperties") is False:
                errors.append(f"{path}.{key}: additional property is not allowed")
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        for index, item in enumerate(value):
            errors.extend(
                validate_json_schema(item, schema["items"], f"{path}[{index}]")
            )
    return errors


def verify_receipt(
    receipt: dict[str, Any], signing_key: str | bytes | None = None
) -> bool:
    """Verify receipt integrity and, when available, its HMAC authenticity."""
    body = dict(receipt)
    digest = body.pop("receipt_sha256", None)
    signature = body.get("signature")
    # The signature field is canonicalized as null before hashing; the actual
    # signature authenticates the resulting digest.
    body["signature"] = None
    if not isinstance(digest, str) or not hmac.compare_digest(
        hashlib.sha256(canonical_json(body)).hexdigest(), digest
    ):
        return False
    if receipt.get("signature_status") == "SIGNED":
        key = signing_key or os.environ.get("DREAMCO_RECEIPT_HMAC_KEY")
        if not key:
            return False
        key_bytes = key.encode("utf-8") if isinstance(key, str) else key
        expected = hmac.new(
            key_bytes, digest.encode("ascii"), hashlib.sha256
        ).hexdigest()
        return isinstance(signature, str) and hmac.compare_digest(signature, expected)
    return receipt.get("signature_status") == "UNSIGNED" and signature is None


DomainHandler = Callable[[dict[str, Any]], dict[str, Any]]


class DomainHandlerNotRegistered(LookupError):
    """No domain handler is registered for the requested action."""


class GoldenDivisionEngine:
    """Runs health checks and dispatches domain actions to registered handlers."""

    def __init__(
        self,
        division_dir: Path,
        handlers: Mapping[str, DomainHandler] | None = None,
    ):
        self._handlers: dict[str, DomainHandler] = {}
        for action, handler in (handlers or {}).items():
            self.register_handler(action, handler)
        self.division_dir = Path(division_dir).resolve()
        self.manifest = self._load_json(
            self.division_dir / ".dreamco" / "capability.json"
        )
        self.contract = self._load_json(
            self.division_dir / "schemas" / "io_contract.json"
        )
        if self.contract.get("schema_version") != "1.0.0" or any(
            not isinstance(self.contract.get(name), dict)
            or self.contract[name].get("type") != "object"
            for name in ("input_schema", "output_schema")
        ):
            raise ValueError("division I/O contract requires versioned object schemas")
        if self.manifest.get("owner_repo") != "DreamCo-Technologies/Dreamcobots":
            raise ValueError("division manifest owner_repo is invalid")
        if self.manifest.get("lifecycle_stage") not in {
            "DISCOVERED",
            "CONFIGURED",
            "IMPLEMENTED",
            "REPOSITORY_TESTED",
            "SANDBOX_VERIFIED",
            "INTEGRATION_VERIFIED",
            "LIVE_VERIFIED",
            "PRODUCTION_READY",
        }:
            raise ValueError("division manifest lifecycle_stage is invalid")
        self._receipts: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _load_json(path: Path) -> dict[str, Any]:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise TypeError(f"{path} must contain a JSON object")
        return data

    @property
    def division_id(self) -> str:
        return str(self.manifest["division_id"])

    def execute_domain_logic(self, payload: dict[str, Any]) -> dict[str, Any]:
        action = payload.get("action")
        handler = self._handlers.get(action) if isinstance(action, str) else None
        if handler is None:
            raise DomainHandlerNotRegistered(
                f"no domain handler is registered for action {action!r}"
            )
        # A handler gets its own copy, so it cannot alter the receipted input.
        return handler(deepcopy(payload))

    def register_handler(self, action: str, handler: DomainHandler) -> None:
        """Register the implementation of one domain action, exactly once."""
        if not isinstance(action, str) or not action.strip():
            raise ValueError("action must be a non-empty string")
        if action == "health_check":
            raise ValueError("health_check is reserved for the shared runtime")
        if not callable(handler):
            raise TypeError("handler must be callable")
        if action in self._handlers:
            raise ValueError(f"a handler is already registered for {action!r}")
        self._handlers[action] = handler

    def run(
        self,
        payload: dict[str, Any],
        *,
        commit_sha: str = "UNPINNED",
        dry_run: bool = True,
    ) -> dict[str, Any]:
        input_schema = self.contract.get("input_schema", {})
        errors = validate_json_schema(payload, input_schema)
        if errors:
            raise ValueError("input contract failed: " + "; ".join(errors))
        if not isinstance(dry_run, bool):
            raise TypeError("dry_run must be a boolean")
        idempotency_key = hashlib.sha256(
            self.division_id.encode("utf-8")
            + b":"
            + canonical_json(
                {"payload": payload, "commit_sha": commit_sha, "dry_run": dry_run}
            )
        ).hexdigest()
        with self._lock:
            cached = self._receipts.get(idempotency_key)
            if cached is not None:
                return deepcopy(cached)

        action = payload.get("action")
        error_code = None
        if not dry_run:
            status = "BLOCKED"
            output = {
                "status": status,
                "division_id": self.division_id,
                "domain_capabilities_verified": False,
                "error_code": "LIVE_EXECUTION_NOT_ENABLED",
            }
        elif action == "health_check":
            status = "BASELINE_ONLY"
            output = {
                "status": status,
                "division_id": self.division_id,
                "domain_capabilities_verified": False,
                "artifacts": [],
                "evidence_scope": "baseline_health_check_only",
            }
        else:
            try:
                output = self.execute_domain_logic(payload)
                if not isinstance(output, dict):
                    raise TypeError("domain output must be a JSON object")
                # A domain handler is not an independent verifier. Even a
                # successful dry run cannot self-promote lifecycle or identity.
                output = deepcopy(output)
                status = output.get("status", "UNVERIFIED")
                if not isinstance(status, str) or status not in (
                    "FAILED",
                    "BLOCKED",
                    "NOT_IMPLEMENTED",
                ):
                    status = "UNVERIFIED"
                output["status"] = status
                output["division_id"] = self.division_id
                output["domain_capabilities_verified"] = False
                output["evidence_scope"] = "domain_execution_not_verified"
                canonical_json(output)
            except (DomainHandlerNotRegistered, NotImplementedError):
                status = "NOT_IMPLEMENTED"
                error_code = "DOMAIN_HANDLER_NOT_REGISTERED"
                output = {
                    "status": status,
                    "division_id": self.division_id,
                    "domain_capabilities_verified": False,
                    "error_code": error_code,
                }
            except Exception as exc:  # noqa: BLE001 - fail closed for adapter errors.
                status = "FAILED"
                error_code = type(exc).__name__
                output = {
                    "status": status,
                    "division_id": self.division_id,
                    "domain_capabilities_verified": False,
                    "error_code": error_code,
                }

        output_errors = validate_json_schema(
            output, self.contract.get("output_schema", {})
        )
        if output_errors:
            status = "FAILED"
            error_code = "OUTPUT_CONTRACT_VALIDATION_FAILED"
            output = {
                "status": status,
                "division_id": self.division_id,
                "domain_capabilities_verified": False,
                "error_code": error_code,
            }

        artifacts = output.get("artifacts", [])
        artifact_count = len(artifacts) if isinstance(artifacts, list) else 0
        key = os.environ.get("DREAMCO_RECEIPT_HMAC_KEY")
        signature_status = "SIGNED" if key else "UNSIGNED"
        safe_summary = {
            "status": status,
            "division_id": self.division_id,
            "domain_capabilities_verified": bool(
                output.get("domain_capabilities_verified", False)
            ),
            "artifact_count": artifact_count,
            "error_code": error_code or output.get("error_code"),
            "evidence_scope": output.get(
                "evidence_scope", "domain_execution_not_verified"
            ),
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
            "timestamp_utc": datetime.now(UTC).isoformat(),
            "input_sha256": sha256_json(payload),
            "output_sha256": sha256_json(output),
            "output_summary": safe_summary,
            "signature_status": signature_status,
            "signature": None,
        }
        digest = hashlib.sha256(canonical_json(body)).hexdigest()
        body["receipt_sha256"] = digest
        if key:
            body["signature"] = hmac.new(
                key.encode("utf-8"), digest.encode("ascii"), hashlib.sha256
            ).hexdigest()
        with self._lock:
            self._receipts[idempotency_key] = deepcopy(body)
        return deepcopy(body)


def generate_synthetic_examples(
    templates: list[dict[str, Any]],
    *,
    division_id: str,
    seed: str,
    generator_version: str = "1.0.0",
    holdout_fraction: float = 0.2,
) -> list[dict[str, Any]]:
    """Generate metadata-wrapped examples from division-authored templates only."""
    if not 0.0 < holdout_fraction < 1.0:
        raise ValueError("holdout_fraction must be between 0 and 1")
    if not division_id or not seed:
        raise ValueError("division_id and seed are required")
    results = []
    for template in templates:
        if (
            not isinstance(template, dict)
            or not isinstance(template.get("template_id"), str)
            or not isinstance(template.get("task_prompt"), str)
        ):
            raise TypeError(
                "each template requires string template_id and task_prompt fields"
            )
        group_id = str(template.get("group_id") or template["template_id"])
        split_digest = hashlib.sha256(f"{seed}:{group_id}".encode()).digest()
        split = (
            "holdout"
            if int.from_bytes(split_digest[:8], "big") / (2**64) < holdout_fraction
            else "train"
        )
        record = {
            "example_id": hashlib.sha256(
                f"{division_id}:{seed}:{template['template_id']}".encode()
            ).hexdigest()[:24],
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


def evaluate_cases(
    cases: list[dict[str, Any]], *, evaluation_id: str
) -> dict[str, Any]:
    """Score exact expected/actual fixtures; this is not a domain certification."""
    if not evaluation_id:
        raise ValueError("evaluation_id is required")
    if not cases:
        return {
            "evaluation_id": evaluation_id,
            "status": "NO_EVIDENCE",
            "sample_count": 0,
            "passed": 0,
            "pass_rate": None,
        }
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
        "limitations": [
            "Exact fixture comparison only; domain validity requires independent benchmark and holdout review."
        ],
    }
