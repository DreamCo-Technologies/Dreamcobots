"""Audit 65 MasterBot identities against the existing shared runtime.

IDs 1-45 are domain divisions backed by config/divisions and App_bots manifests.
IDs 46-65 are shared-platform profiles, not duplicate standalone runtimes.
This inventory/evidence gate never grants readiness or edits source data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config/masterbot-65-registry.json"
CONTRACTS = ROOT / "config/masterbot-65-mission-contracts.json"
MODEL_MANIFEST = ROOT / "config/generated/division-model-manifest.json"
PLATFORM_PROFILES = ROOT / "config/masterbot_profiles/masterbots-46-65.json"
BOT_MANIFEST = ROOT / "config/bots/bot-manifests.generated.json"
FLEET_STATUS = ROOT / "website/data/fleet-runtime-status.json"
DIVISION_MANIFESTS = ROOT / "config/bots/division-manifests.generated.json"


def load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"required file missing: {path.relative_to(ROOT)}") from exc
    if not isinstance(value, dict):
        raise TypeError(f"expected JSON object: {path.relative_to(ROOT)}")
    return value


def add_issue(
    issues: list[dict[str, str]], severity: str, code: str, message: str, path: str = ""
) -> None:
    issues.append(
        {"severity": severity, "code": code, "message": message, "path": path}
    )


def parse_frontmatter(path: Path) -> dict[str, Any] | None:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\s*\n(.*?)\n---\s*(?:\n|$)", text, re.DOTALL)
    if not match:
        return None
    # Avoid a YAML dependency: only scalar key/value fields are relevant here.
    fields: dict[str, Any] = {}
    for line in match.group(1).splitlines():
        found = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*?)\s*$", line)
        if found:
            fields[found.group(1)] = found.group(2).strip().strip("'\"")
    return fields


def source_commit_sha() -> str:
    """Return the exact workflow commit, or the checked-out Git commit locally."""
    supplied = os.environ.get("GITHUB_SHA", "").strip().lower()
    try:
        value = (
            subprocess.check_output(
                ["git", "rev-parse", "HEAD"],
                cwd=ROOT,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            .strip()
            .lower()
        )
    except (OSError, subprocess.CalledProcessError):
        return "UNCOMMITTED_WORKTREE"
    if supplied and supplied != value:
        raise ValueError("workflow revision differs from checked-out source")
    return value if re.fullmatch(r"[0-9a-f]{40}", value) else "UNCOMMITTED_WORKTREE"


def validate_runtime_receipt(
    receipt: dict[str, Any],
    revision: str,
    bot_manifest: dict[str, Any],
    division_manifests: dict[str, Any],
) -> None:
    """Accept only exact source-bound offline receipt metadata from the current run."""
    if (
        receipt.get("schema") != "dreamco.division_offline_runtime_receipt.v1"
        or receipt.get("source_commit_sha") != revision
        or not re.fullmatch(r"[a-f0-9]{40}", revision)
        or receipt.get("manifest_digest") != bot_manifest.get("source_digest")
        or receipt.get("bot_manifest_sha256")
        != hashlib.sha256(BOT_MANIFEST.read_bytes()).hexdigest()
        or receipt.get("division_manifest_sha256")
        != hashlib.sha256(DIVISION_MANIFESTS.read_bytes()).hexdigest()
        or receipt.get("offline_only") is not True
        or receipt.get("production_verified") is not False
        or type(receipt.get("engine_unit_tests_passed")) is not bool
    ):
        raise ValueError("runtime receipt revision, artifact or offline scope mismatch")
    sys.path.insert(0, str(ROOT))
    from buddy.fleet_runtime.contract import load_fixtures

    fixture_digest = hashlib.sha256(
        json.dumps(load_fixtures(), sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    if receipt.get("fixture_sha256") != fixture_digest:
        raise ValueError("runtime receipt fixture digest mismatch")
    bot_count = len(bot_manifest["bots"])
    tested = receipt.get("offline_tested_bot_count")
    if (
        receipt.get("bot_count") != bot_count
        or type(tested) is not int
        or not 0 <= tested <= bot_count
    ):
        raise ValueError("runtime receipt bot coverage mismatch")
    manifest_rows = division_manifests["divisions"]
    expected = {row["name"]: row for row in manifest_rows}
    rows = receipt.get("divisions")
    if (
        not isinstance(rows, list)
        or len(rows) != len(expected)
        or receipt.get("division_count") != len(expected)
    ):
        raise ValueError("runtime receipt division coverage mismatch")
    seen = set()
    for row in rows:
        name = row.get("name")
        if name not in expected or name in seen:
            raise ValueError("runtime receipt unknown or duplicate division")
        seen.add(name)
        source = expected[name]
        if (
            row.get("smoke_bots") != source["smoke_bots"]
            or row.get("bots") != source["bots"]
            or row.get("state") not in {"TESTED", "IMPLEMENTED", "BLOCKED", "SPEC_ONLY"}
            or type(row.get("smoke_passed")) is not bool
            or not isinstance(row.get("smoke_failures"), list)
            or (
                row["state"] == "TESTED"
                and (
                    receipt["engine_unit_tests_passed"] is not True
                    or not row["smoke_passed"]
                    or row["smoke_failures"]
                    or not source["smoke_bots"]
                )
            )
        ):
            raise ValueError(
                "runtime receipt inconsistent or non-offline division state"
            )

    if "shared_collaboration_diagnostics" in receipt:
        from buddy.fleet_runtime.shared_diagnostics import validate_shared_diagnostics

        validate_shared_diagnostics(
            receipt["shared_collaboration_diagnostics"],
            receipt["engine_unit_tests_passed"],
        )


def audit(runtime_evidence: Path | None = None) -> dict[str, Any]:
    global_issues: list[dict[str, str]] = []
    registry = load_json(REGISTRY)
    contracts = load_json(CONTRACTS)
    model_manifest = load_json(MODEL_MANIFEST)
    platform_profiles = load_json(PLATFORM_PROFILES)
    bot_manifest = load_json(BOT_MANIFEST)
    fleet_status = load_json(FLEET_STATUS)
    division_manifests = load_json(DIVISION_MANIFESTS)
    revision = source_commit_sha()
    scope = "COMMITTED_OFFLINE_SNAPSHOT"
    if runtime_evidence is not None:
        try:
            receipt = load_json(runtime_evidence)
            validate_runtime_receipt(
                receipt, revision, bot_manifest, division_manifests
            )
            fleet_status = receipt
            scope = "SAME_REVISION_OFFLINE_RECEIPT"
            if receipt["offline_tested_bot_count"] != receipt["bot_count"]:
                add_issue(
                    global_issues,
                    "BLOCKER",
                    "FLEET_OFFLINE_SMOKE_INCOMPLETE",
                    "same-source receipt has incomplete offline bot smoke coverage",
                )
        except (OSError, ValueError, TypeError, KeyError):
            scope = "INVALID_OFFLINE_RECEIPT"
            fleet_status = {"manifest_digest": None, "divisions": []}
            add_issue(
                global_issues,
                "BLOCKER",
                "RUNTIME_EVIDENCE_INVALID",
                "offline receipt missing, stale, incomplete or inconsistent",
            )
    registry_rows = registry.get("divisions")
    contract_rows = contracts.get("divisions")
    if not isinstance(registry_rows, list) or registry.get("canonical_count") != 65:
        raise ValueError(
            "registry must declare canonical_count=65 and a divisions array"
        )
    if not isinstance(contract_rows, list) or contracts.get("canonical_count") != 65:
        raise ValueError(
            "mission contracts must declare canonical_count=65 and a divisions array"
        )

    by_id: dict[int, dict[str, Any]] = {}
    for row in registry_rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), int):
            add_issue(
                global_issues,
                "BLOCKER",
                "INVALID_REGISTRY_ROW",
                "registry row lacks integer id",
            )
            continue
        ident = row["id"]
        if ident in by_id:
            add_issue(
                global_issues,
                "BLOCKER",
                "DUPLICATE_DIVISION_ID",
                f"duplicate registry id {ident}",
            )
        by_id[ident] = row
    expected = set(range(1, 66))
    if set(by_id) != expected:
        add_issue(
            global_issues,
            "BLOCKER",
            "CANONICAL_ID_SET_MISMATCH",
            f"expected IDs 1..65; missing={sorted(expected - set(by_id))}, extra={sorted(set(by_id) - expected)}",
        )

    contract_by_id: dict[int, dict[str, Any]] = {}
    for row in contract_rows:
        if not isinstance(row, dict) or not isinstance(row.get("masterbot_id"), int):
            add_issue(
                global_issues,
                "BLOCKER",
                "INVALID_CONTRACT_ROW",
                "contract row lacks integer masterbot_id",
            )
            continue
        ident = row["masterbot_id"]
        if ident in contract_by_id:
            add_issue(
                global_issues,
                "BLOCKER",
                "DUPLICATE_CONTRACT_ID",
                f"duplicate contract id {ident}",
            )
        contract_by_id[ident] = row
    if set(contract_by_id) != expected:
        add_issue(
            global_issues,
            "BLOCKER",
            "CONTRACT_ID_SET_MISMATCH",
            f"expected IDs 1..65; missing={sorted(expected - set(contract_by_id))}, extra={sorted(set(contract_by_id) - expected)}",
        )

    models_by_id = {
        row.get("division_id"): row
        for row in model_manifest.get("records", [])
        if isinstance(row, dict)
    }
    platform_by_id = {
        row.get("id"): row
        for row in platform_profiles.get("masterbots", [])
        if isinstance(row, dict)
    }
    fleet_by_name = {
        row.get("name"): row
        for row in fleet_status.get("divisions", [])
        if isinstance(row, dict)
    }
    runtime_by_name = {
        row.get("name"): row
        for row in division_manifests.get("divisions", [])
        if isinstance(row, dict)
    }
    digest_matches = fleet_status.get("manifest_digest") == bot_manifest.get(
        "source_digest"
    )
    if not digest_matches:
        add_issue(
            global_issues,
            "BLOCKER",
            "FLEET_STATUS_STALE",
            "fleet runtime status digest does not match the generated bot manifest",
        )
    lanes: list[dict[str, Any]] = []
    for ident in sorted(expected):
        registry_row = by_id.get(ident, {})
        contract = contract_by_id.get(ident, {})
        issues: list[dict[str, str]] = []
        name = str(registry_row.get("name", "")).strip()
        contract_name = str(contract.get("masterbot_name", "")).strip()
        if not name:
            add_issue(
                issues, "BLOCKER", "MISSING_CANONICAL_NAME", "registry name is empty"
            )
        if contract_name != name:
            add_issue(
                issues,
                "BLOCKER",
                "IDENTITY_MISMATCH",
                f"registry name={name!r}, contract name={contract_name!r}",
            )
        for field in ("mission", "authority_boundary"):
            if not str(contract.get(field, "")).strip():
                add_issue(
                    issues,
                    "BLOCKER",
                    "MISSING_CONTRACT_FIELD",
                    f"contract field {field!r} is missing",
                )
        runtime_state = "PROFILE_ONLY"
        runtime_detail: dict[str, Any] = {}
        if ident <= 45:
            domain_path = ROOT / "config" / "divisions" / f"{name.lower()}.json"
            source_path = ROOT / "App_bots" / f"{name}.json"
            if not domain_path.is_file():
                add_issue(
                    issues,
                    "BLOCKER",
                    "DOMAIN_MANIFEST_MISSING",
                    "canonical domain superbot manifest is missing",
                    domain_path.relative_to(ROOT).as_posix(),
                )
            else:
                try:
                    domain_manifest = load_json(domain_path)
                    identity = domain_manifest.get("identity", {})
                    if (
                        domain_manifest.get("schema") != "dreamco.division_superbot.v3"
                        or identity.get("division") != name
                    ):
                        add_issue(
                            issues,
                            "BLOCKER",
                            "DOMAIN_MANIFEST_IDENTITY_INVALID",
                            "domain manifest schema or identity does not match canonical lane",
                            domain_path.relative_to(ROOT).as_posix(),
                        )
                except (TypeError, ValueError) as exc:
                    add_issue(
                        issues,
                        "BLOCKER",
                        "DOMAIN_MANIFEST_INVALID",
                        str(exc),
                        domain_path.relative_to(ROOT).as_posix(),
                    )
            if not source_path.is_file():
                add_issue(
                    issues,
                    "BLOCKER",
                    "APP_BOT_SOURCE_MISSING",
                    "canonical App_bots division source is missing",
                    source_path.relative_to(ROOT).as_posix(),
                )
            else:
                try:
                    source = load_json(source_path)
                    if source.get("division") != name or not isinstance(
                        source.get("bots"), list
                    ):
                        add_issue(
                            issues,
                            "BLOCKER",
                            "APP_BOT_SOURCE_INVALID",
                            "App_bots source division or bots array is invalid",
                            source_path.relative_to(ROOT).as_posix(),
                        )
                except (TypeError, ValueError) as exc:
                    add_issue(
                        issues,
                        "BLOCKER",
                        "APP_BOT_SOURCE_INVALID",
                        str(exc),
                        source_path.relative_to(ROOT).as_posix(),
                    )
            fleet_row = fleet_by_name.get(name)
            if not digest_matches:
                add_issue(
                    issues,
                    "BLOCKER",
                    "RUNTIME_EVIDENCE_STALE",
                    "fleet status is not bound to the generated bot manifest",
                )
            elif not fleet_row:
                add_issue(
                    issues,
                    "BLOCKER",
                    "RUNTIME_DIVISION_NOT_AUDITED",
                    "no fleet runtime division result exists for this lane",
                )
            elif (
                fleet_row.get("state")
                not in {"TESTED", "CONNECTED", "VERIFIED", "PRODUCTION"}
                or fleet_row.get("smoke_passed") is not True
            ):
                add_issue(
                    issues,
                    "BLOCKER",
                    "RUNTIME_SMOKE_NOT_PASSED",
                    f"runtime state={fleet_row.get('state')!r}; smoke_passed={fleet_row.get('smoke_passed')!r}",
                )
            else:
                runtime_state = str(fleet_row.get("state"))
                runtime_detail = {
                    "bots": fleet_row.get("bots"),
                    "smoke_bots": fleet_row.get("smoke_bots"),
                    "smoke_passed": fleet_row.get("smoke_passed"),
                    "sources": fleet_row.get("sources"),
                }
            route = runtime_by_name.get(name)
            if route and route.get("primary_masterbot_id") not in (None, ident):
                add_issue(
                    issues,
                    "BLOCKER",
                    "OWNER_ROUTE_MISMATCH",
                    f"runtime division is primarily owned by MasterBot {route.get('primary_masterbot_id')}, expected {ident}",
                )
            elif not route:
                add_issue(
                    issues,
                    "BLOCKER",
                    "RUNTIME_OWNER_ROUTE_MISSING",
                    "generated shared-runtime division manifest has no matching owner route",
                )
        else:
            platform = platform_by_id.get(ident)
            if not platform or platform.get("name") != name:
                add_issue(
                    issues,
                    "BLOCKER",
                    "PLATFORM_PROFILE_MISSING",
                    "shared-platform profile is missing or mismatched",
                )
            diagnostics = (
                {
                    row["id"]: row
                    for row in fleet_status.get("shared_collaboration_diagnostics", [])
                }
                if scope == "SAME_REVISION_OFFLINE_RECEIPT"
                else {}
            )
            diagnostic = diagnostics.get(ident)
            if diagnostic is not None:
                runtime_detail = {"shared_collaboration_diagnostics": diagnostic}
            add_issue(
                issues,
                "BLOCKER",
                "SHARED_PLATFORM_RUNTIME_MAPPING_MISSING",
                "IDs 46-65 are shared-platform identities; their profile exists but no independent runtime/health/benchmark mapping is certified",
            )

        training = (
            contract.get("training")
            if isinstance(contract.get("training"), dict)
            else {}
        )
        evidence = (
            contract.get("evidence")
            if isinstance(contract.get("evidence"), dict)
            else {}
        )
        model = models_by_id.get(ident, {})
        model_training = (
            model.get("training") if isinstance(model.get("training"), dict) else {}
        )
        evaluation = (
            model.get("evaluation") if isinstance(model.get("evaluation"), dict) else {}
        )
        serving = model.get("serving") if isinstance(model.get("serving"), dict) else {}
        if (
            model.get("lifecycle_state") != "trained"
            or model_training.get("weights_trained") is not True
        ):
            add_issue(
                issues,
                "BLOCKER",
                "MODEL_WEIGHTS_NOT_TRAINED",
                f"model lifecycle={model.get('lifecycle_state')!r}; weights_trained={model_training.get('weights_trained')!r}",
            )
        if not model_training.get("checkpoint_sha256"):
            add_issue(
                issues,
                "BLOCKER",
                "MODEL_CHECKPOINT_MISSING",
                "no independently hashed model checkpoint exists",
            )
        if evaluation.get("benchmark_status") != "PASSED" or not evaluation.get(
            "last_result"
        ):
            add_issue(
                issues,
                "BLOCKER",
                "MODEL_BENCHMARK_NOT_PASSED",
                f"benchmark_status={evaluation.get('benchmark_status')!r}; no qualifying result recorded",
            )
        if not evaluation.get("private_holdout_result") and not evaluation.get(
            "holdout_evidence_ref"
        ):
            add_issue(
                issues,
                "BLOCKER",
                "PRIVATE_HOLDOUT_EVIDENCE_MISSING",
                "no independent private holdout result is recorded",
            )
        if (
            serving.get("status") != "DEPLOYED"
            or not serving.get("endpoint")
            or not serving.get("deployment_revision")
        ):
            add_issue(
                issues,
                "BLOCKER",
                "MODEL_NOT_DEPLOYED",
                "no verified model endpoint and deployment revision are recorded",
            )
        if not (model.get("release_evidence") or {}).get("approval_record"):
            add_issue(
                issues,
                "BLOCKER",
                "OWNER_RELEASE_APPROVAL_MISSING",
                "model release has no owner approval evidence",
            )
        if evidence.get("independent_holdout_required") is not True:
            add_issue(
                issues,
                "BLOCKER",
                "HOLDOUT_POLICY_MISSING",
                "independent holdout requirement is not true",
            )
        if training.get("requires_authorized_sources") is not True:
            add_issue(
                issues,
                "BLOCKER",
                "DATA_RIGHTS_POLICY_MISSING",
                "authorized-source requirement is not true",
            )

        readiness = "BLOCKED"
        if not any(i["severity"] == "BLOCKER" for i in issues):
            readiness = "PRODUCTION_READY"
        elif runtime_state in {"TESTED", "CONNECTED", "VERIFIED", "PRODUCTION"}:
            readiness = "TESTED_BLOCKED_FOR_PRODUCTION"
        lanes.append(
            {
                "division_id": ident,
                "division_name": name,
                "runtime_state": runtime_state,
                "runtime_evidence": runtime_detail,
                "model_id": model.get("model_id"),
                "model_lifecycle": model.get("lifecycle_state"),
                "readiness": readiness,
                "blocker_count": sum(i["severity"] == "BLOCKER" for i in issues),
                "issues": issues,
            }
        )

    # Markdown in the canonical divisions/ tree is treated as an executable spec.
    spec_root = ROOT / "divisions"
    unmapped: list[str] = []
    if spec_root.exists():
        for path in sorted(spec_root.rglob("*.md")):
            fields = parse_frontmatter(path)
            required = ("division_id", "lane_number", "owner_repo", "input_schema")
            if fields is None or any(not fields.get(key) for key in required):
                unmapped.append(path.relative_to(ROOT).as_posix())
                add_issue(
                    global_issues,
                    "BLOCKER",
                    "UNMAPPED_MARKDOWN_SPEC",
                    "Markdown spec lacks required frontmatter; quarantined, no lane inferred",
                    path.relative_to(ROOT).as_posix(),
                )
                continue
            try:
                lane = int(str(fields["lane_number"]))
                division_id = int(str(fields["division_id"]))
            except ValueError:
                lane = division_id = -1
            if (
                lane not in expected
                or division_id not in expected
                or lane != division_id
            ):
                add_issue(
                    global_issues,
                    "BLOCKER",
                    "INVALID_MARKDOWN_LANE",
                    "division_id and lane_number must identify the same canonical lane 01..65",
                    path.relative_to(ROOT).as_posix(),
                )

    blocker_total = sum(row["blocker_count"] for row in lanes) + sum(
        issue["severity"] == "BLOCKER" for issue in global_issues
    )
    return {
        "schema": "dreamco.division_readiness_audit.v1",
        "source_commit_sha": revision,
        "runtime_evidence_scope": scope,
        "source_registry": REGISTRY.relative_to(ROOT).as_posix(),
        "source_contracts": CONTRACTS.relative_to(ROOT).as_posix(),
        "canonical_division_count": 65,
        "audited_division_count": len(lanes),
        "domain_division_count": 45,
        "shared_platform_masterbot_count": 20,
        "runtime_tested_count": sum(
            row["runtime_state"] in {"TESTED", "CONNECTED", "VERIFIED", "PRODUCTION"}
            for row in lanes
        ),
        "platform_profile_only_count": sum(
            row["runtime_state"] == "PROFILE_ONLY"
            for row in lanes
            if row["division_id"] >= 46
        ),
        "production_ready_count": sum(
            row["readiness"] == "PRODUCTION_READY" for row in lanes
        ),
        "blocked_division_count": sum(
            row["readiness"] != "PRODUCTION_READY" for row in lanes
        ),
        "blockers_by_code": dict(
            sorted(
                Counter(
                    i["code"]
                    for row in lanes
                    for i in row["issues"]
                    if i["severity"] == "BLOCKER"
                ).items()
            )
        ),
        "fleet_manifest_digest_matches": digest_matches,
        "fleet_status_digest": fleet_status.get("manifest_digest"),
        "bot_manifest_source_digest": bot_manifest.get("source_digest"),
        "model_manifest_status": model_manifest.get("status"),
        "blocker_count": blocker_total,
        "unmapped_markdown_specs": unmapped,
        "global_issues": global_issues,
        "divisions": lanes,
        "status": "BLOCKED" if blocker_total else "EVIDENCE_REQUIRED",
        "note": "Static audit only; production readiness additionally requires exact-SHA runtime, sandbox, integration, holdout, security, backup/restore, and owner approval evidence.",
    }


def render_markdown(report: dict[str, Any]) -> str:
    """Render a human-readable blocker report from the same audited snapshot."""
    lines = [
        "# DreamCo 65-MasterBot Readiness Audit",
        "",
        f"- Source commit: {report['source_commit_sha']}",
        f"- Status: **{report['status']}**",
        f"- Audited identities: {report['audited_division_count']} / 65",
        f"- Runtime-tested domain divisions: {report['runtime_tested_count']} / 45",
        f"- Shared-platform profiles only: {report['platform_profile_only_count']} / 20",
        f"- Production-ready: {report['production_ready_count']} / 65",
        f"- Blocked divisions: {report['blocked_division_count']} / 65",
        f"- Total blockers: {report['blocker_count']}",
        "",
        "## Blockers by rule",
        "",
        "| Rule | Count |",
        "|---|---:|",
    ]
    for code, count in sorted(report["blockers_by_code"].items()):
        lines.append(f"| {code} | {count} |")
    lines.extend(
        [
            "",
            "## Per-division status",
            "",
            "| ID | MasterBot | Runtime | Model lifecycle | Readiness | Blockers |",
            "|---:|---|---|---|---|---:|",
        ]
    )
    for row in report["divisions"]:
        name = str(row["division_name"]).replace("|", "\\|")
        lines.append(
            f"| {row['division_id']} | {name} | {row['runtime_state']} | "
            f"{row['model_lifecycle'] or 'unknown'} | {row['readiness']} | {row['blocker_count']} |"
        )
    lines.extend(["", "## Global blockers", ""])
    if report["global_issues"]:
        for issue in report["global_issues"]:
            lines.append(
                f"- **{issue['code']}** ({issue['severity']}): {issue['message']} — {issue['path']}"
            )
    else:
        lines.append("- None")
    lines.extend(
        [
            "",
            "## Evidence boundary",
            "",
            report["note"],
            "",
            "This report is a static inventory/evidence gate. A successful audit workflow does not itself establish runtime, sandbox, integration, model mastery, or production readiness.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json-out", type=Path, help="write the full machine-readable report"
    )
    parser.add_argument(
        "--markdown-out",
        type=Path,
        default=Path("artifacts/65-division-readiness.md"),
        help="write the human-readable blocker report",
    )
    parser.add_argument(
        "--fail-on-blockers",
        action="store_true",
        help="exit 1 when any blocker is found",
    )
    parser.add_argument(
        "--runtime-evidence",
        type=Path,
        help="require a same-revision offline runtime receipt",
    )
    args = parser.parse_args()
    try:
        report = audit(args.runtime_evidence)
    except (OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "AUDIT_ERROR", "error": str(exc)}, indent=2))
        return 2
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        destination = (
            args.json_out if args.json_out.is_absolute() else ROOT / args.json_out
        )
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(rendered, encoding="utf-8")
    markdown_destination = (
        args.markdown_out
        if args.markdown_out.is_absolute()
        else ROOT / args.markdown_out
    )
    markdown_destination.parent.mkdir(parents=True, exist_ok=True)
    markdown_destination.write_text(render_markdown(report), encoding="utf-8")
    print(
        json.dumps(
            {
                key: report[key]
                for key in (
                    "status",
                    "canonical_division_count",
                    "audited_division_count",
                    "runtime_tested_count",
                    "platform_profile_only_count",
                    "production_ready_count",
                    "blocked_division_count",
                    "blocker_count",
                    "blockers_by_code",
                    "unmapped_markdown_specs",
                )
            },
            indent=2,
        )
    )
    if args.fail_on_blockers and report["blocker_count"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
