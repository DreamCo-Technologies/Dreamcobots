#!/usr/bin/env python3
"""Deterministic provenance-first Buddy bootcamp dataset compiler.

Only sources explicitly approved in data/training/source_registry.json enter
training JSONL. All other records are quarantined for human review.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import re
import tempfile
from collections import Counter, defaultdict
from datetime import UTC, date, datetime
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "data/training/buddy_master_curriculum.jsonl"
DEFAULT_RECEIPT = ROOT / "artifacts/bootcamp_compile_receipt.json"
DEFAULT_REVIEW = ROOT / "artifacts/bootcamp_review_queue.jsonl"
DEFAULT_REGISTRY = ROOT / "data/training/source_registry.json"
SCHEMA = "buddy-sft-v1"
SYSTEM = (
    "You are Buddy, an assistant for DreamCo Technologies. Be accurate, state uncertainty, "
    "distinguish educational information from professional advice, respect consent and licensing, "
    "and never claim verification, training, or legal conclusions without evidence."
)
APPROVED = {"APPROVED_PROPRIETARY", "APPROVED_PUBLIC_DOMAIN", "APPROVED_LICENSED"}


def canonical(value: Any) -> str:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
    )


def sha(value: bytes | str) -> str:
    return hashlib.sha256(
        value.encode("utf-8") if isinstance(value, str) else value
    ).hexdigest()


def norm(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def load_registry(path: Path) -> dict[str, dict[str, Any]]:
    data = (
        json.loads(path.read_text(encoding="utf-8"))
        if path.exists()
        else {"sources": {}}
    )
    sources = data.get("sources", {}) if isinstance(data, dict) else {}
    if not isinstance(sources, dict):
        raise TypeError("registry sources must be an object")
    return sources


def rights_for(
    source_id: str, registry: dict[str, dict[str, Any]]
) -> tuple[str, dict[str, Any]]:
    item = registry.get(source_id, {})
    if not isinstance(item, dict):
        return "UNVERIFIED", {}
    status = str(item.get("rights_status", "UNVERIFIED")).upper()
    complete = bool(
        item.get("evidence_ref") and item.get("reviewed_by") and item.get("reviewed_at")
    )
    training_permission = item.get("training_permission") is True
    return (
        (status, item)
        if status in APPROVED and complete and training_permission
        else ("UNVERIFIED", item)
    )


def make_record(
    domain: str,
    subdomain: str,
    prompt: str,
    answer: str,
    source_id: str,
    source_ref: str,
    source_hash: str,
    registry: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    prompt = norm(prompt)
    answer = answer.strip()
    if len(prompt) < 8 or len(answer) < 8:
        raise ValueError("prompt and answer must each be at least 8 characters")
    identity = {"schema": SCHEMA, "prompt": prompt, "answer": norm(answer)}
    digest = sha(canonical(identity))
    status, meta = rights_for(source_id, registry)
    return {
        "schema_version": SCHEMA,
        "sample_id": f"buddy-{digest[:20]}",
        "content_sha256": digest,
        "domain": domain,
        "subdomain": subdomain,
        "domain_tags": [domain],
        "subdomain_tags": [subdomain],
        "source": {
            "source_id": source_id,
            "source_ref": source_ref,
            "source_sha256": source_hash,
        },
        "source_lineage": [
            {
                "source_id": source_id,
                "source_ref": source_ref,
                "source_sha256": source_hash,
                "rights_status": status,
                "evidence_ref": meta.get("evidence_ref"),
                "reviewed_by": meta.get("reviewed_by"),
                "reviewed_at": meta.get("reviewed_at"),
                "license": meta.get("license"),
                "training_permission": meta.get("training_permission") is True,
            }
        ],
        "rights": {
            "rights_status": status,
            "ownership_claim": meta.get("ownership_claim", "Not established"),
            "evidence_ref": meta.get("evidence_ref"),
            "reviewed_by": meta.get("reviewed_by"),
            "reviewed_at": meta.get("reviewed_at"),
            "verified_as_of": meta.get("verified_as_of"),
            "review_due_at": meta.get("review_due_at"),
            "license": meta.get("license"),
            "training_permission": meta.get("training_permission") is True,
        },
        "target_model_ids": [],
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": answer},
        ],
    }


def file_hash(path: Path) -> str:
    return (
        sha(path.read_bytes()) if path.exists() else sha(f"missing:{path.as_posix()}")
    )


def _atomic_write(path: Path, payload: bytes) -> None:
    path = path.absolute()
    if path.is_symlink():
        raise ValueError(f"refusing to replace symlinked compiler output: {path}")
    for parent in (path.parent, *path.parent.parents):
        if parent.is_symlink():
            raise ValueError(f"refusing to write through symlinked directory: {parent}")
    if path.exists() and not path.is_file():
        raise ValueError(f"refusing to replace non-file compiler output: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    for parent in (path.parent, *path.parent.parents):
        if parent.is_symlink():
            raise ValueError(f"refusing to write through symlinked directory: {parent}")
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def collect_engine_records(
    registry: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    rows = []
    manifest = []
    specs = [
        (
            "capital_funding",
            "buddy.finance.capital_funding_engine",
            "BuddyCapitalFundingEngine",
        ),
        (
            "multi_domain_advisory",
            "buddy.advisory.multi_domain_advisory_engine",
            "BuddyMultiDomainAdvisoryEngine",
        ),
        (
            "ai_law_compliance",
            "buddy.compliance.ai_law_compliance_engine",
            "BuddyAILawComplianceEngine",
        ),
    ]
    for domain, module_name, class_name in specs:
        try:
            module = importlib.import_module(module_name)
            engine = getattr(module, class_name)()
        except (ImportError, AttributeError, TypeError) as exc:
            manifest.append(
                {
                    "source_id": domain,
                    "status": "UNAVAILABLE",
                    "detail": type(exc).__name__,
                }
            )
            continue
        path = Path(module.__file__).resolve()
        try:
            source_ref = path.relative_to(ROOT).as_posix()
        except ValueError:
            source_ref = module_name
        digest = file_hash(path)
        source_id = f"repo:{source_ref}"
        manifest.append({"source_id": source_id, "status": "LOADED", "sha256": digest})
        if domain == "capital_funding":
            items = engine.list_all_instruments()
            for item in items:
                rows.append(
                    make_record(
                        domain,
                        str(item.get("category", "general")),
                        f"Explain the funding instrument {item.get('name', 'unnamed')}, its structure, requirements, costs, and risks.",
                        canonical(item),
                        source_id,
                        module_name,
                        digest,
                        registry,
                    )
                )
        elif domain == "multi_domain_advisory":
            for item in engine.list_all_domains():
                key = str(item.get("domain", "general"))
                rows.append(
                    make_record(
                        domain,
                        key,
                        f"Explain Buddy's {key} advisory scope, boundaries, and review requirements.",
                        canonical(item),
                        source_id,
                        module_name,
                        digest,
                        registry,
                    )
                )
        else:
            for item in engine.list_all_laws():
                key = str(item.get("law_id", "law"))
                rows.append(
                    make_record(
                        domain,
                        key,
                        f"Summarize the applicability and requirements of {item.get('title', key)}.",
                        canonical(item),
                        source_id,
                        module_name,
                        digest,
                        registry,
                    )
                )
    # Optional global intelligence module: compile only static, source-backed
    # resource catalogs. Never call live geocoding, Overpass, World Bank, or travel APIs.
    try:
        world = importlib.import_module("buddy.world.global_intelligence_hub")
        world_path = Path(world.__file__).resolve()
        try:
            world_ref = world_path.relative_to(ROOT).as_posix()
        except ValueError:
            world_ref = "buddy.world.global_intelligence_hub"
        world_hash = file_hash(world_path)
        world_id = f"repo:{world_ref}"
        manifest.append(
            {"source_id": world_id, "status": "LOADED", "sha256": world_hash}
        )
        for category, items in sorted(getattr(world, "US_RESOURCES", {}).items()):
            prompt = f"Which official United States public-resource directories are listed for {category.replace('_', ' ')}?"
            answer = canonical(
                {
                    "category": category,
                    "resources": items,
                    "eligibility_determined": False,
                    "availability_verified": False,
                    "caution": "Directory entries are discovery starting points; independently verify current eligibility and availability.",
                }
            )
            rows.append(
                make_record(
                    "global_intelligence",
                    category,
                    prompt,
                    answer,
                    world_id,
                    "US_RESOURCES",
                    world_hash,
                    registry,
                )
            )
        indicators = getattr(world, "WB_INDICATORS", {})
        units = getattr(world, "WB_INDICATOR_UNITS", {})
        for key, indicator in sorted(indicators.items()):
            answer = canonical(
                {
                    "indicator": key,
                    "world_bank_indicator_code": indicator,
                    "unit": units.get(key),
                    "source": "World Bank Open Data",
                    "interpretation_guardrail": "A code and unit identify a measure; they are not a current observation or forecast.",
                }
            )
            rows.append(
                make_record(
                    "global_intelligence",
                    "economic_indicators",
                    f"What does the World Bank indicator {key} measure, and how should Buddy describe it?",
                    answer,
                    world_id,
                    f"WB_INDICATORS.{key}",
                    world_hash,
                    registry,
                )
            )
    except ModuleNotFoundError:
        manifest.append(
            {
                "source_id": "buddy.world.global_intelligence_hub",
                "status": "UNAVAILABLE",
                "detail": "module_not_present_on_compiler_branch",
            }
        )
    except (AttributeError, TypeError) as exc:
        manifest.append(
            {
                "source_id": "buddy.world.global_intelligence_hub",
                "status": "UNAVAILABLE",
                "detail": type(exc).__name__,
            }
        )
    return rows, manifest


def _verified_repair_evidence(item: dict[str, Any]) -> bool:
    """Require a real commit SHA, an in-repository regression test, and UTC verification time."""
    commit_sha = item.get("merge_commit_sha") or item.get("head_sha")
    if not isinstance(commit_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", commit_sha):
        return False
    if item.get("head_sha") is not None and (
        not isinstance(item["head_sha"], str)
        or not re.fullmatch(r"[0-9a-f]{40}", item["head_sha"])
    ):
        return False
    test_ref = item.get("regression_test_ref")
    if not isinstance(test_ref, str) or not test_ref.strip():
        return False
    if "\\" in test_ref:
        return False
    relative = Path(test_ref)
    if relative.is_absolute() or ".." in relative.parts:
        return False
    test_path = (ROOT / relative).resolve()
    if ROOT.resolve() not in test_path.parents or not test_path.is_file():
        return False
    timestamp = item.get("verification_timestamp")
    if not isinstance(timestamp, str) or not timestamp.strip():
        return False
    try:
        parsed = datetime.fromisoformat(timestamp)
    except ValueError:
        return False
    return (
        parsed.tzinfo is not None
        and parsed.utcoffset() is not None
        and parsed.utcoffset().total_seconds() == 0
        and item.get("merged") is True
        and item.get("relevant_checks_passed") is True
    )


def collect_repair_lessons(
    registry: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], int]:
    rows = []
    rejected = 0
    for path in (
        ROOT / "data/training/self_healing_lessons.jsonl",
        ROOT / "data/training/user_bug_lessons.jsonl",
    ):
        if not path.exists():
            continue
        digest = file_hash(path)
        source_id = f"repo:{path.relative_to(ROOT).as_posix()}"
        for line_no, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), 1
        ):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                rejected += 1
                continue
            if not isinstance(item, dict):
                rejected += 1
                continue
            verified = _verified_repair_evidence(item)
            prompt = next(
                (
                    item.get(k)
                    for k in ("prompt", "user_prompt", "instruction", "question")
                    if isinstance(item.get(k), str) and item[k].strip()
                ),
                "",
            )
            answer = next(
                (
                    item.get(k)
                    for k in (
                        "verified_completion",
                        "verified_patch",
                        "completion",
                        "assistant_response",
                        "response",
                        "answer",
                    )
                    if isinstance(item.get(k), str) and item[k].strip()
                ),
                "",
            )
            if not verified or not prompt or not answer:
                rejected += 1
                continue
            row = make_record(
                "autonomous_self_healing",
                "verified_repair",
                prompt,
                answer,
                source_id,
                f"{path.relative_to(ROOT).as_posix()}:{line_no}",
                digest,
                registry,
            )
            row["repair_evidence"] = {
                "merged": True,
                "head_sha": item.get("head_sha"),
                "merge_commit_sha": item.get("merge_commit_sha"),
                "regression_test_ref": item.get("regression_test_ref"),
                "verification_timestamp": item.get("verification_timestamp"),
            }
            rows.append(row)
    return rows, rejected


def validate_record(row: dict[str, Any], today: date | None = None) -> list[str]:
    errors = []
    messages = row.get("messages")
    if not isinstance(messages, list) or len(messages) != 3:
        return ["messages must contain exactly system, user, assistant"]
    if [m.get("role") for m in messages] != ["system", "user", "assistant"]:
        errors.append("invalid ChatML roles")
    if any(
        not isinstance(m.get("content"), str) or not m["content"].strip()
        for m in messages
    ):
        errors.append("empty message")
    identity = {
        "schema": row["schema_version"],
        "prompt": messages[1]["content"],
        "answer": norm(messages[2]["content"]),
    }
    if row.get("content_sha256") != sha(canonical(identity)):
        errors.append("content hash mismatch")
    if not row.get("source", {}).get("source_sha256"):
        errors.append("source hash missing")
    if row.get("rights", {}).get("rights_status") not in APPROVED:
        errors.append("source rights not approved")
    if row.get("rights", {}).get("training_permission") is not True:
        errors.append("explicit training permission missing")
    lineage = row.get("source_lineage")
    if not isinstance(lineage, list) or not lineage:
        errors.append("source lineage missing")
    else:
        for item in lineage:
            if not isinstance(item, dict):
                errors.append("source lineage entry invalid")
                continue
            if (
                not isinstance(item.get("rights_status"), str)
                or item["rights_status"] not in APPROVED
            ):
                errors.append("source lineage rights not approved")
            if item.get("training_permission") is not True:
                errors.append("source lineage training permission missing")
            if any(
                not isinstance(item.get(key), str) or not item[key].strip()
                for key in ("evidence_ref", "reviewed_by", "reviewed_at", "license")
            ):
                errors.append("source lineage rights evidence incomplete")
    sensitive = scan_sensitive_text(
        messages[1]["content"] + "\n" + messages[2]["content"]
    )
    if sensitive:
        errors.extend(sensitive)
    if row.get("domain") == "ai_law_compliance":
        rights = row.get("rights", {})
        try:
            verified = date.fromisoformat(str(rights.get("verified_as_of", "")))
            due = date.fromisoformat(str(rights.get("review_due_at", "")))
            current = today or datetime.now(UTC).date()
            if verified > current:
                errors.append("legal source verification date is in the future")
            if due < current:
                errors.append("legal source review is overdue")
            if due < verified:
                errors.append("legal review due date precedes verification date")
        except (TypeError, ValueError):
            errors.append(
                "legal source requires ISO verified_as_of and review_due_at dates"
            )
    return errors


def inspect_canonical_targets() -> dict[str, Any]:
    master_path = ROOT / "config/masterbot-65-registry.json"
    domain_path = ROOT / "config/domain-55-training-registry.json"
    fleet_path = ROOT / "config/model-fleet-120-registry.json"
    crosswalk_path = ROOT / "config/generated/masterbot-55-domain-crosswalk.json"
    master = json.loads(master_path.read_text(encoding="utf-8"))
    domains = json.loads(domain_path.read_text(encoding="utf-8"))
    fleet = json.loads(fleet_path.read_text(encoding="utf-8"))
    crosswalk = json.loads(crosswalk_path.read_text(encoding="utf-8"))
    master_rows = master.get("divisions", [])
    domain_rows = domains.get("domains", [])
    master_ids = [int(row["id"]) for row in master_rows]
    model_ids = [str(row["model_id"]) for row in domain_rows]
    if len(master_rows) != 65 or sorted(master_ids) != list(range(1, 66)):
        raise ValueError(
            "canonical MasterBot registry must contain IDs 1 through 65 exactly once"
        )
    if len(domain_rows) != 55 or len(set(model_ids)) != 55:
        raise ValueError(
            "canonical Domain Model registry must contain 55 unique model IDs"
        )
    if (
        domains.get("canonical_count") != 55
        or domains.get("independent_models") is not True
    ):
        raise ValueError("Domain Model registry contract is inconsistent")
    if any(
        row.get("parameter_count_target") != 45038208
        or row.get("parameter_count_tolerance") != 0
        for row in domain_rows
    ):
        raise ValueError("Domain Model parameter target mismatch")
    if any(
        row.get("training_scope") != "all_model_parameters_full_weight"
        or row.get("independent_initialization") is not True
        or row.get("shared_trainable_weights") is not False
        or row.get("adapter_only_qualifies") is not False
        for row in domain_rows
    ):
        raise ValueError(
            "every Domain Model must remain an independent full-weight target"
        )

    fleet_master = fleet.get("masterbot_models", [])
    fleet_domains = fleet.get("domain_models", [])
    fleet_counts = fleet.get("counts", {})
    independence = fleet.get("independence", {})
    required_independence = (
        "full_weight_per_model",
        "independent_initialization",
        "independent_tokenizer_artifact",
        "independent_dataset_lineage",
        "independent_optimizer_state",
        "independent_checkpoint",
        "independent_holdout",
    )
    if (
        fleet.get("schema") != "dreamco.model_fleet_120.v1"
        or fleet.get("canonical_model_count") != 120
        or len(fleet_master) != 65
        or len(fleet_domains) != 55
        or fleet_counts.get("masterbot_models") != 65
        or fleet_counts.get("domain_specialist_models") != 55
        or fleet_counts.get("total_independent_models") != 120
        or fleet_counts.get("shared_trainable_backbones") != 0
        or fleet_counts.get("adapter_only_models_counted") != 0
    ):
        raise ValueError(
            "canonical model fleet must contain 65 MasterBots plus 55 independent Domain Models"
        )
    if (
        any(independence.get(flag) is not True for flag in required_independence)
        or independence.get("shared_trainable_weights_allowed") is not False
    ):
        raise ValueError("model fleet independence contract is incomplete")
    architecture = fleet.get("architecture", {})
    masterbot_target = 54_342_144
    domain_target = 45_038_208
    if (
        architecture.get("formula_parameter_count") != masterbot_target
        or fleet.get("parameter_count_target") != masterbot_target
    ):
        raise ValueError("canonical APR-021 MasterBot architecture formula mismatch")
    measured_parameters = architecture.get("measured_runtime_parameter_count")
    if measured_parameters is not None and measured_parameters != masterbot_target:
        raise ValueError(
            "measured runtime MasterBot parameter count does not match APR-021"
        )
    fleet_master_ids = [row.get("masterbot_id") for row in fleet_master]
    fleet_domain_ids = [row.get("domain_id") for row in fleet_domains]
    if sorted(fleet_master_ids) != list(range(1, 66)) or set(fleet_domain_ids) != {
        row["domain_id"] for row in domain_rows
    }:
        raise ValueError(
            "fleet target identities do not match the canonical MasterBot and Domain Model registries"
        )
    master_names = {row["id"]: row["name"] for row in master_rows}
    if any(
        row.get("masterbot_name") != master_names.get(row.get("masterbot_id"))
        for row in fleet_master
    ):
        raise ValueError(
            "fleet MasterBot names do not match the canonical 65-division registry"
        )
    domain_by_id = {row["domain_id"]: row for row in domain_rows}
    for fleet_row in fleet_domains:
        domain_row = domain_by_id[fleet_row["domain_id"]]
        for key in ("domain_name", "model_id", "model_version", "training_seed"):
            if fleet_row.get(key) != domain_row.get(key):
                raise ValueError(
                    f"fleet and Domain Model registries disagree for {fleet_row['domain_id']} field {key}"
                )
        if fleet_row.get("artifacts", {}).get("root") != domain_row.get(
            "artifacts", {}
        ).get("root"):
            raise ValueError(
                f"fleet and Domain Model artifact roots disagree for {fleet_row['domain_id']}"
            )
    all_model_ids = [row.get("model_id") for row in fleet_master + fleet_domains]
    if (
        any(not isinstance(value, str) or not value for value in all_model_ids)
        or len(set(all_model_ids)) != 120
    ):
        raise ValueError("all 120 model IDs must be unique and independently named")
    for row in fleet_master:
        if (
            row.get("parameter_count_target") != masterbot_target
            or row.get("parameter_count_tolerance") != 0
            or row.get("training_scope") != "all_model_parameters_full_weight"
            or row.get("independent_initialization") is not True
            or row.get("shared_trainable_weights") is not False
            or row.get("adapter_only_qualifies") is not False
        ):
            raise ValueError(
                "every MasterBot must satisfy the APR-021 independent full-weight contract"
            )
    for row in fleet_domains:
        if (
            row.get("parameter_count_target") != domain_target
            or row.get("parameter_count_tolerance") != 0
            or row.get("training_scope") != "all_model_parameters_full_weight"
            or row.get("independent_initialization") is not True
            or row.get("shared_trainable_weights") is not False
            or row.get("adapter_only_qualifies") is not False
        ):
            raise ValueError(
                "every Domain Model must satisfy its separate 45,038,208 full-weight contract"
            )

    crosswalk_counts = crosswalk.get("counts", {})
    expected_crosswalk = {
        "masterbots": 65,
        "domain_divisions": 55,
        "approved_primary_domain_mappings": 45,
        "approved_collaborator_mappings": 10,
        "approved_shared_platform_services": 20,
        "unresolved_domain_divisions": 0,
        "unresolved_masterbots": 0,
    }
    if crosswalk.get("schema") != "dreamco.masterbot_domain_crosswalk.v1" or any(
        crosswalk_counts.get(key) != value for key, value in expected_crosswalk.items()
    ):
        raise ValueError(
            "canonical 65-to-55 crosswalk counts or unresolved mappings are invalid"
        )
    crosswalk_rows = crosswalk.get("domains", [])
    if len(crosswalk_rows) != 55 or {
        row.get("domain_id") for row in crosswalk_rows
    } != {row["domain_id"] for row in domain_rows}:
        raise ValueError(
            "crosswalk domain identities do not match the 55 Domain Model registry"
        )
    if any(
        row.get("review_required") is not False
        or row.get("mapping_status")
        not in {"approved_exact_name_match", "approved_collaborator_mapping"}
        for row in crosswalk_rows
    ):
        raise ValueError(
            "every domain crosswalk row must have an approved, resolved mapping"
        )
    crosswalk_by_id = {row["domain_id"]: row for row in crosswalk_rows}
    for domain_row in domain_rows:
        link = crosswalk_by_id[domain_row["domain_id"]]
        mapping = domain_row.get("masterbot_mapping") or {}
        if (
            link.get("masterbot_id") != mapping.get("masterbot_id")
            or link.get("mapping_status") != mapping.get("mapping_status")
            or sorted(link.get("collaborator_masterbot_ids", []))
            != sorted(mapping.get("collaborator_masterbot_ids", []))
        ):
            raise ValueError(
                f"crosswalk mapping differs from Domain Model registry for {domain_row['domain_id']}"
            )

    return {
        "masterbot_count": len(master_rows),
        "masterbot_ids": sorted(master_ids),
        "domain_model_count": len(domain_rows),
        "domain_model_ids": sorted(model_ids),
        "total_independent_targets": len(master_rows) + len(domain_rows),
        "masterbot_parameter_target": masterbot_target,
        "domain_parameter_target": domain_target,
        "fleet_parameter_formula_count": architecture["formula_parameter_count"],
        "measured_runtime_parameter_count": measured_parameters,
        "crosswalk_counts": expected_crosswalk,
        "domain_model_status_counts": dict(
            sorted(
                Counter(
                    str(row.get("model_status", "UNKNOWN")) for row in domain_rows
                ).items()
            )
        ),
        "fleet_model_status_counts": dict(
            sorted(
                Counter(
                    str(row.get("model_status", "UNKNOWN"))
                    for row in fleet_master + fleet_domains
                ).items()
            )
        ),
        "fleet_artifact_status_counts": dict(
            sorted(
                Counter(
                    str((row.get("artifacts") or {}).get("status", "UNKNOWN"))
                    for row in fleet_master + fleet_domains
                ).items()
            )
        ),
        "training_claim": False,
        "source_hashes": {
            "masterbot_registry_sha256": file_hash(master_path),
            "domain_registry_sha256": file_hash(domain_path),
            "model_fleet_registry_sha256": file_hash(fleet_path),
            "crosswalk_sha256": file_hash(crosswalk_path),
        },
    }


def static_source_manifest() -> list[dict[str, str]]:
    paths = [
        "config/masterbot-65-registry.json",
        "config/domain-55-training-registry.json",
        "config/model-fleet-120-registry.json",
        "config/generated/masterbot-55-domain-crosswalk.json",
        "config/authorized-training-datasets/manifest.json",
        "data/training/source_registry.json",
        "config/buddy-bootcamp-curriculum-v1.json",
        "buddy/bootcamp/buddy_bootcamp.yaml",
        "buddy/bootcamp/resource_registry.yaml",
        "buddy/bootcamp/learning_source_catalog.yaml",
        "buddy/world/global_intelligence_hub.py",
        "buddy/world/data_quality.py",
        "buddy/api/world_hub_router.py",
        "docs/BUDDY_GLOBAL_INTELLIGENCE_HUB.md",
        "docs/DATA_SCIENCE_PRODUCTION_CONTRACT.md",
        "tools/buddy_complaint_intake.py",
        "docs/BUDDY_COMPLAINT_SELF_HEALING.md",
        "data/training/self_healing_lessons.jsonl",
        "data/training/user_bug_lessons.jsonl",
        "buddy/learning/division_curriculum_builder.py",
    ]
    return [
        {
            "source_id": f"repo:{name}",
            "status": "PRESENT" if (ROOT / name).is_file() else "MISSING",
            "sha256": file_hash(ROOT / name),
        }
        for name in paths
    ]


def deduplicate_records(
    rows: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], int]:
    unique = {}
    duplicates = 0
    for row in rows:
        rights = row.get("rights", {})
        key = "|".join(
            (
                row["content_sha256"],
                str(rights.get("rights_status", "UNVERIFIED")),
                str(rights.get("training_permission") is True),
            )
        )
        if key in unique:
            duplicates += 1
            existing = unique[key]
            existing["domain_tags"] = sorted(
                set(existing.get("domain_tags", []) + row.get("domain_tags", []))
            )
            existing["subdomain_tags"] = sorted(
                set(existing.get("subdomain_tags", []) + row.get("subdomain_tags", []))
            )
            known = {canonical(x) for x in existing.get("source_lineage", [])}
            for lineage in row.get("source_lineage", []):
                if canonical(lineage) not in known:
                    existing.setdefault("source_lineage", []).append(lineage)
                    known.add(canonical(lineage))
            existing["source_lineage"].sort(
                key=lambda x: (x["source_id"], x["source_ref"])
            )
        else:
            unique[key] = row
    return unique, duplicates


EMAIL_RE = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?1[ .-]?)?(?:\(?\d{3}\)?[ .-]?)\d{3}[ .-]\d{4}(?!\d)"
)
SECRET_PATTERNS = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)


def scan_sensitive_text(value: str) -> list[str]:
    findings = []
    if EMAIL_RE.search(value):
        findings.append("possible_email_address")
    if PHONE_RE.search(value):
        findings.append("possible_phone_number")
    if any(pattern.search(value) for pattern in SECRET_PATTERNS):
        findings.append("possible_secret_or_private_key")
    return findings


def _prompt_shingles(value: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]+", value.casefold())
    if len(tokens) < 3:
        compact = " ".join(tokens)
        return (
            {compact[i : i + 5] for i in range(max(1, len(compact) - 4))}
            if compact
            else set()
        )
    return {" ".join(tokens[i : i + 3]) for i in range(len(tokens) - 2)}


def find_near_duplicate_pairs(
    rows: list[dict[str, Any]], threshold: float = 0.92
) -> list[tuple[str, str, float]]:
    """Find highly similar prompts using trigram blocking and normalized sequence ratio."""
    if len(rows) > 5000:
        raise ValueError(
            "near-duplicate scan is capped at 5000 rows; use a scalable reviewed deduplication job"
        )
    shingles = [_prompt_shingles(row["messages"][1]["content"]) for row in rows]
    inverted: dict[str, list[int]] = {}
    for index, items in enumerate(shingles):
        for item in items:
            inverted.setdefault(item, []).append(index)
    candidates = set()
    for indexes in inverted.values():
        if len(indexes) > 250:
            continue
        for offset, left in enumerate(indexes):
            for right in indexes[offset + 1 :]:
                candidates.add((left, right))
    pairs = []
    for left, right in sorted(candidates):
        a, b = shingles[left], shingles[right]
        if not a or not b:
            continue
        left_text = norm(rows[left]["messages"][1]["content"]).casefold()
        right_text = norm(rows[right]["messages"][1]["content"]).casefold()
        score = SequenceMatcher(None, left_text, right_text, autojunk=False).ratio()
        if score >= threshold:
            pairs.append(
                (rows[left]["sample_id"], rows[right]["sample_id"], round(score, 4))
            )
    return pairs


def deterministic_splits(rows: list[dict[str, Any]], split_dir: Path) -> dict[str, Any]:
    """Split by connected source, curriculum, and repair-incident groups."""
    parent = list(range(len(rows)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left: int, right: int) -> None:
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[max(root_left, root_right)] = min(root_left, root_right)

    owner_by_key: dict[str, int] = {}
    for index, row in enumerate(rows):
        keys = []
        lineage = row.get("source_lineage", [])
        if isinstance(lineage, list):
            keys.extend(
                "source:" + item["source_id"]
                for item in lineage
                if isinstance(item, dict)
                and isinstance(item.get("source_id"), str)
                and item["source_id"]
            )
        evidence = row.get("repair_evidence")
        if isinstance(evidence, dict):
            incident = evidence.get("merge_commit_sha") or evidence.get("head_sha")
            if isinstance(incident, str) and incident:
                keys.append("repair:" + incident)
        domains = row.get("domain_tags")
        subdomains = row.get("subdomain_tags")
        if not isinstance(domains, list) or not domains:
            domains = [row.get("domain", "unknown")]
        if not isinstance(subdomains, list) or not subdomains:
            subdomains = [row.get("subdomain", "unknown")]
        keys.append(
            "curriculum:"
            + ",".join(sorted(str(value) for value in domains))
            + "|"
            + ",".join(sorted(str(value) for value in subdomains))
        )
        for key in set(keys):
            if key in owner_by_key:
                union(index, owner_by_key[key])
            else:
                owner_by_key[key] = index

    components: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for index, row in enumerate(rows):
        components[find(index)].append(row)
    grouped = {}
    for items in components.values():
        identity = "|".join(
            sorted(
                str(row.get("sample_id") or row.get("content_sha256") or "")
                for row in items
            )
        )
        grouped["group:" + sha(identity)] = items

    total = len(rows)
    targets = {"train": total * 0.8, "validation": total * 0.1, "test": total * 0.1}
    buckets = {"train": [], "validation": [], "test": []}
    group_assignments = {"train": 0, "validation": 0, "test": 0}
    ordered = sorted(grouped.items(), key=lambda item: (-len(item[1]), sha(item[0])))
    # A source file, curriculum unit, or repair incident never crosses splits.
    # Fewer than three independent connected groups cannot support three splits.
    if len(ordered) < 3:
        split_dir.mkdir(parents=True, exist_ok=True)
        hashes = {}
        counts = {}
        for name in ("train", "validation", "test"):
            payload = b""
            _atomic_write(split_dir / f"{name}.jsonl", payload)
            hashes[name] = sha(payload)
            counts[name] = 0
        return {
            "status": "BLOCKED_INSUFFICIENT_INDEPENDENT_GROUPS",
            "strategy": "deterministic_source_curriculum_incident_grouped_greedy_80_10_10_v2",
            "counts": counts,
            "group_counts": {
                "total": len(grouped),
                "train": 0,
                "validation": 0,
                "test": 0,
            },
            "sha256": hashes,
            "private_holdout_included": False,
        }
    for _group_id, items in ordered:
        deficits = {name: targets[name] - len(buckets[name]) for name in buckets}
        destination = max(
            ("train", "validation", "test"),
            key=lambda name: (
                deficits[name],
                -("train", "validation", "test").index(name),
            ),
        )
        buckets[destination].extend(items)
        group_assignments[destination] += 1
    split_dir.mkdir(parents=True, exist_ok=True)
    hashes = {}
    counts = {}
    for name, items in buckets.items():
        items.sort(key=lambda row: row["content_sha256"])
        payload = "".join(canonical(row) + "\n" for row in items).encode("utf-8")
        _atomic_write(split_dir / f"{name}.jsonl", payload)
        hashes[name] = sha(payload)
        counts[name] = len(items)
    return {
        "status": "GROUPED_SPLIT_CREATED",
        "strategy": "deterministic_source_curriculum_incident_grouped_greedy_80_10_10_v2",
        "counts": counts,
        "group_counts": {"total": len(grouped), **group_assignments},
        "sha256": hashes,
        "private_holdout_included": False,
    }


def compile_master_dataset(
    output_path: Path = DEFAULT_OUTPUT,
    receipt_path: Path = DEFAULT_RECEIPT,
    review_path: Path = DEFAULT_REVIEW,
    registry_path: Path = DEFAULT_REGISTRY,
    strict: bool = False,
    split_dir: Path | None = None,
) -> dict[str, Any]:
    registry = load_registry(registry_path)
    target_catalog = inspect_canonical_targets()
    manifest = static_source_manifest()
    rows, engine_manifest = collect_engine_records(registry)
    manifest.extend(engine_manifest)
    repairs, rejected = collect_repair_lessons(registry)
    rows.extend(repairs)
    unique, duplicates = deduplicate_records(rows)
    eligible = []
    review = []
    invalid = 0
    for row in unique.values():
        errors = validate_record(row)
        if errors:
            invalid += 1
            row["review_reasons"] = errors
            review.append(row)
        elif row["rights"]["rights_status"] in APPROVED:
            eligible.append(row)
        else:
            row["review_reasons"] = ["rights approval missing or incomplete"]
            review.append(row)
    order = lambda r: (r["domain"], r["subdomain"], r["content_sha256"])
    near_pairs = find_near_duplicate_pairs(eligible)
    near_ids = {
        sample_id for left, right, _score in near_pairs for sample_id in (left, right)
    }
    remaining = []
    for row in eligible:
        if row["sample_id"] in near_ids:
            row["review_reasons"] = ["near_duplicate_prompt_requires_human_resolution"]
            review.append(row)
        else:
            remaining.append(row)
    eligible = remaining
    eligible.sort(key=order)
    review.sort(key=order)
    split_dir = split_dir or (receipt_path.parent / "bootcamp_splits")
    artifact_paths = [
        output_path.resolve(),
        review_path.resolve(),
        receipt_path.resolve(),
    ]
    artifact_paths.extend(
        (split_dir / f"{name}.jsonl").resolve()
        for name in ("train", "validation", "test")
    )
    if len(set(artifact_paths)) != len(artifact_paths):
        raise ValueError(
            "compiler output, review, receipt, and split artifact paths must be distinct"
        )
    protected_paths = {registry_path.resolve()}
    # The source manifest represents repository files as repo:<relative-path>.
    # Protect all such sources, including missing expected sources, before writing.
    for item in manifest:
        source_id = item.get("source_id", "")
        if source_id.startswith("repo:"):
            relative = Path(source_id.removeprefix("repo:"))
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("source manifest contains an unsafe repository path")
            protected_paths.add((ROOT / relative).resolve())
    if any(path in protected_paths for path in artifact_paths):
        raise ValueError(
            "compiler outputs must not overwrite a source, registry, or canonical configuration file"
        )
    output_bytes = ("".join(canonical(r) + "\n" for r in eligible)).encode()
    review_bytes = ("".join(canonical(r) + "\n" for r in review)).encode()
    _atomic_write(output_path, output_bytes)
    _atomic_write(review_path, review_bytes)
    split_manifest = deterministic_splits(eligible, split_dir)
    manifest.sort(key=lambda x: x["source_id"])
    receipt = {
        "schema_version": 1,
        "compiler_schema": SCHEMA,
        "compiler_version": "1.0.0",
        "compiled_at": datetime.now(UTC).isoformat(),
        "compiler_sha256": file_hash(Path(__file__)),
        "output_file": str(output_path),
        "output_sha256": sha(output_bytes),
        "review_file": str(review_path),
        "review_sha256": sha(review_bytes),
        "total_training_pairs": len(eligible),
        "quarantined_pairs": len(review),
        "rejected_repair_rows": rejected,
        "duplicate_count": duplicates,
        "validation_error_count": invalid,
        "domain_breakdown": dict(
            sorted(Counter(r["domain"] for r in eligible).items())
        ),
        "source_manifest": manifest,
        "canonical_target_catalog": target_catalog,
        "rights_policy": "Only explicitly approved sources enter training JSONL.",
        "training_status": "DATASET_COMPILED_NOT_TRAINED",
        "model_training_claim": False,
        "dataset_release_status": (
            "BLOCKED_NO_APPROVED_ROWS"
            if not eligible
            else "BLOCKED_INSUFFICIENT_INDEPENDENT_GROUPS"
            if split_manifest["status"] != "GROUPED_SPLIT_CREATED"
            else "REQUIRES_PRIVATE_HOLDOUT_AND_SIGNED_DATASET_REVIEW"
        ),
        "model_foundry_eligibility": "NOT_REGISTERED_IN_AUTHORIZED_TRAINING_MANIFEST",
        "training_authorization": "NOT_AUTHORIZED_BY_COMPILATION",
        "private_holdout_status": "NOT_CREATED_BY_BOOTCAMP_COMPILER",
        "source_registry": {
            "path": str(registry_path),
            "present": registry_path.is_file(),
            "sha256": file_hash(registry_path),
        },
        "holdout_status": "NOT_CREATED",
        "split_directory": str(split_dir),
        "split_manifest": split_manifest,
        "quality_checks": {
            "schema_validation": "PASS" if invalid == 0 else "FAIL",
            "exact_content_deduplication": "APPLIED",
            "source_sha256": "RECORDED",
            "rights_evidence": "REQUIRED",
            "legal_freshness": "REQUIRED_FOR_AI_LAW",
            "repair_evidence": "MERGED_CHECKED_SHA_AND_REGRESSION_REQUIRED",
            "near_duplicate_scan": "NO_APPROVED_ROWS"
            if not eligible and not near_pairs
            else "PASS"
            if not near_pairs
            else "REVIEW_REQUIRED",
            "pii_secret_scan": "APPLIED_DURING_SCHEMA_VALIDATION",
            "train_validation_test_split": split_manifest["status"],
            "source_curriculum_incident_grouping": "APPLIED",
        },
        "known_gaps": [
            "semantic near-duplicate detection beyond normalized sequence similarity",
            "advanced PII detection beyond email/phone patterns and common secret formats",
            "private per-target holdout creation",
            "target-specific curriculum assignment and coverage audit",
            "human review of source facts and legal freshness",
        ],
    }
    receipt["receipt_hash_scope"] = (
        "SHA-256 of canonical receipt JSON before receipt_sha256 is added."
    )
    receipt["receipt_sha256"] = sha(canonical(receipt))
    _atomic_write(
        receipt_path,
        (
            json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        ).encode("utf-8"),
    )
    if strict and (
        review
        or rejected
        or invalid
        or not eligible
        or split_manifest["status"] != "GROUPED_SPLIT_CREATED"
    ):
        raise RuntimeError(
            "strict compilation failed: review/rejection evidence, no eligible rows, or split integrity blocker remains"
        )
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--receipt", type=Path, default=DEFAULT_RECEIPT)
    parser.add_argument("--review", type=Path, default=DEFAULT_REVIEW)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument(
        "--split-dir", type=Path, default=DEFAULT_RECEIPT.parent / "bootcamp_splits"
    )
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args(argv)
    result = compile_master_dataset(
        args.output,
        args.receipt,
        args.review,
        args.registry,
        args.strict,
        args.split_dir,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
