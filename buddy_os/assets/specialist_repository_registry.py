"""Fail-closed lifecycle ledger for Buddy-delegated specialist repositories.

Evidence entries are references to independently verified CI, dispatch, and approval
artifacts. This module validates their shape and commit binding; it does not fetch or
cryptographically attest remote evidence on its own.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping

SHA_RE = re.compile(r"^[0-9a-f]{40}$")
DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
LIFECYCLE = ("catalogued", "implemented", "sandbox_verified", "benchmark_verified", "regression_verified", "production_verified")


class SpecialistRegistryError(ValueError):
    """Invalid catalog, evidence record, or lifecycle transition."""


@dataclass
class SpecialistRepositoryAsset:
    repository: str
    capability_id: str
    domain: str
    division_owners: list[str]
    manifest_path: str
    status: str
    runtime_verified: bool
    local_orchestration: bool
    promotion_requirements: dict[str, list[str]] = field(default_factory=dict)
    pinned_commit: str | None = None
    evidence_log: dict[str, dict[str, Any]] = field(default_factory=dict)


class SpecialistRepositoryRegistry:
    """Loads the single authoritative federation catalog and enforces evidence gates."""

    def __init__(
        self,
        catalog_path: str | Path = "config/specialist-repository-registry.json",
        state_path: str | Path = "evidence/specialist-repository-evidence.json",
        evidence_verifier: Callable[[str, str, Mapping[str, Any]], bool] | None = None,
    ) -> None:
        self.catalog_path = Path(catalog_path)
        self.state_path = Path(state_path)
        self.evidence_verifier = evidence_verifier
        raw = json.loads(self.catalog_path.read_text(encoding="utf-8"))
        if raw.get("schema") != "dreamco.specialist_repository_registry.v1":
            raise SpecialistRegistryError("unsupported_specialist_registry_schema")
        if raw.get("orchestration", {}).get("single_orchestrator") is not True:
            raise SpecialistRegistryError("single_orchestrator_contract_required")
        if raw.get("orchestration", {}).get("specialist_local_orchestration") is not False:
            raise SpecialistRegistryError("specialist_local_orchestration_must_be_disabled")

        roster_rows = raw.get("division_roster", [])
        if not isinstance(roster_rows, list) or not roster_rows or any(not isinstance(x, str) for x in roster_rows):
            raise SpecialistRegistryError("invalid_division_roster")
        division_roster = set(roster_rows)
        if len(division_roster) != len(roster_rows):
            raise SpecialistRegistryError("duplicate_division_roster_entry")
        self.assets: dict[str, SpecialistRepositoryAsset] = {}
        seen_capabilities: set[str] = set()
        for row in raw.get("specialist_repositories", []):
            repository = row.get("repository")
            capability_id = row.get("capability_id")
            if not isinstance(repository, str) or not re.fullmatch(r"[a-z0-9-]+", repository):
                raise SpecialistRegistryError("invalid_repository_slug")
            if not isinstance(capability_id, str) or not re.fullmatch(r"dreamco\.[a-z0-9_]+", capability_id):
                raise SpecialistRegistryError("invalid_capability_id")
            if repository in self.assets:
                raise SpecialistRegistryError("duplicate_specialist_repository")
            if capability_id in seen_capabilities:
                raise SpecialistRegistryError("duplicate_specialist_capability_id")
            seen_capabilities.add(capability_id)
            if row.get("local_orchestration") is not False:
                raise SpecialistRegistryError("specialist_local_orchestration_must_be_disabled")
            owners = row.get("division_owners", [])
            if not isinstance(owners, list) or not owners:
                raise SpecialistRegistryError("specialist_requires_division_owners")
            if any(not isinstance(owner, str) or not owner for owner in owners):
                raise SpecialistRegistryError("invalid_specialist_division_owner")
            if len(set(owners)) != len(owners):
                raise SpecialistRegistryError("duplicate_specialist_division_owner")
            unknown_owners = set(owners) - division_roster
            if unknown_owners:
                raise SpecialistRegistryError(f"unknown_specialist_division_owner:{','.join(sorted(unknown_owners))}")
            requirements = row.get("promotion_requirements", {})
            if not isinstance(requirements, dict):
                raise SpecialistRegistryError("promotion_requirements_must_be_an_object")
            normalized = {}
            for stage in ("to_sandbox_verified", "to_production_verified"):
                gates = requirements.get(stage, [])
                if not isinstance(gates, list) or not gates or any(not isinstance(g, str) or not g for g in gates):
                    raise SpecialistRegistryError(f"missing_or_invalid_{stage}_gates")
                if len(gates) != len(set(gates)):
                    raise SpecialistRegistryError(f"duplicate_{stage}_gate")
                normalized[stage] = list(gates)
            status = row.get("status")
            if status not in {"manifest_pr_open", *LIFECYCLE}:
                raise SpecialistRegistryError("unknown_specialist_lifecycle_status")
            self.assets[repository] = SpecialistRepositoryAsset(
                repository=repository,
                capability_id=capability_id,
                domain=str(row.get("domain", "")),
                division_owners=list(owners),
                manifest_path=str(row.get("manifest_path", "")),
                status=status,
                runtime_verified=bool(row.get("runtime_verified", False)),
                local_orchestration=False,
                promotion_requirements=normalized,
            )
        if len(self.assets) != 15:
            raise SpecialistRegistryError(f"expected_15_specialist_repositories_found_{len(self.assets)}")
        self._load_state()

    def _load_state(self) -> None:
        if not self.state_path.exists():
            return
        raw = json.loads(self.state_path.read_text(encoding="utf-8"))
        if raw.get("schema") != "dreamco.specialist_repository_evidence.v1":
            raise SpecialistRegistryError("unsupported_evidence_state_schema")
        for repository, state in raw.get("assets", {}).items():
            if repository not in self.assets:
                raise SpecialistRegistryError("evidence_state_contains_unknown_repository")
            asset = self.assets[repository]
            status = state.get("status", asset.status)
            if status not in {"manifest_pr_open", *LIFECYCLE}:
                raise SpecialistRegistryError("invalid_persisted_lifecycle_status")
            pinned = state.get("pinned_commit")
            if pinned is not None and not SHA_RE.fullmatch(str(pinned)):
                raise SpecialistRegistryError("invalid_persisted_commit_sha")
            evidence = state.get("evidence_log", {})
            if not isinstance(evidence, dict):
                raise SpecialistRegistryError("invalid_persisted_evidence_log")
            allowed = set(asset.promotion_requirements["to_sandbox_verified"]) | set(
                asset.promotion_requirements["to_production_verified"]
            )
            if set(evidence) - allowed:
                raise SpecialistRegistryError("persisted_evidence_contains_undeclared_gate")
            validated = {}
            for gate, record in evidence.items():
                normalized = self._validate_evidence(record, gate)
                self._verify_external_evidence(repository, gate, normalized)
                validated[gate] = normalized
            runtime_verified = state.get("runtime_verified", False)
            if not isinstance(runtime_verified, bool):
                raise SpecialistRegistryError("invalid_persisted_runtime_verified_flag")
            if status in {"sandbox_verified", "production_verified"}:
                if not pinned:
                    raise SpecialistRegistryError("verified_state_requires_pinned_commit")
                required_stage = "to_sandbox_verified"
                missing = set(asset.promotion_requirements[required_stage]) - set(validated)
                if missing:
                    raise SpecialistRegistryError("persisted_sandbox_state_missing_evidence")
                if any(validated[g]["commit_sha"] != pinned for g in asset.promotion_requirements[required_stage]):
                    raise SpecialistRegistryError("persisted_sandbox_evidence_commit_mismatch")
                if not runtime_verified:
                    raise SpecialistRegistryError("verified_state_requires_runtime_verified_true")
            if status == "production_verified":
                missing = set(asset.promotion_requirements["to_production_verified"]) - set(validated)
                if missing:
                    raise SpecialistRegistryError("persisted_production_state_missing_evidence")
                if any(validated[g]["commit_sha"] != pinned for g in asset.promotion_requirements["to_production_verified"]):
                    raise SpecialistRegistryError("persisted_production_evidence_commit_mismatch")
            asset.status = status
            asset.runtime_verified = runtime_verified
            asset.pinned_commit = pinned
            asset.evidence_log = validated

    @staticmethod
    def _validate_evidence(evidence: Mapping[str, Any], gate: str) -> dict[str, Any]:
        required = {"source_url", "commit_sha", "artifact_sha256", "verified_by", "verified_at", "result"}
        if not isinstance(evidence, Mapping) or not required.issubset(evidence):
            raise SpecialistRegistryError("evidence_record_missing_required_fields")
        if not str(evidence["source_url"]).startswith("https://"):
            raise SpecialistRegistryError("evidence_source_must_be_https")
        if not SHA_RE.fullmatch(str(evidence["commit_sha"])):
            raise SpecialistRegistryError("evidence_commit_sha_must_be_immutable_40_hex")
        if not DIGEST_RE.fullmatch(str(evidence["artifact_sha256"])):
            raise SpecialistRegistryError("evidence_artifact_sha256_invalid")
        if not str(evidence["verified_by"]).strip() or evidence["result"] != "passed":
            raise SpecialistRegistryError("evidence_must_have_verifier_and_pass_result")
        try:
            datetime.fromisoformat(str(evidence["verified_at"]).replace("Z", "+00:00"))
        except ValueError as exc:
            raise SpecialistRegistryError("evidence_verified_at_must_be_iso8601") from exc
        if gate == "human_approval_recorded" and evidence.get("approved") is not True:
            raise SpecialistRegistryError("human_approval_evidence_must_explicitly_record_approval")
        return dict(evidence)

    def _verify_external_evidence(self, repository: str, gate: str, evidence: Mapping[str, Any]) -> None:
        if self.evidence_verifier is None:
            raise SpecialistRegistryError("external_evidence_verifier_not_configured")
        try:
            verified = self.evidence_verifier(repository, gate, evidence)
        except Exception as exc:
            raise SpecialistRegistryError("external_evidence_verification_failed") from exc
        if verified is not True:
            raise SpecialistRegistryError("external_evidence_verification_rejected")

    def record_evidence(self, repository: str, gate: str, evidence: Mapping[str, Any]) -> None:
        asset = self.assets.get(repository)
        if asset is None:
            raise KeyError(f"unknown specialist repository: {repository}")
        allowed = set(asset.promotion_requirements["to_sandbox_verified"]) | set(
            asset.promotion_requirements["to_production_verified"]
        )
        if gate not in allowed:
            raise SpecialistRegistryError("evidence_gate_not_declared_for_repository")
        normalized = self._validate_evidence(evidence, gate)
        self._verify_external_evidence(repository, gate, normalized)
        asset.evidence_log[gate] = normalized
        self._persist()

    def _require_gates(self, asset: SpecialistRepositoryAsset, stage: str, commit_sha: str) -> None:
        required = asset.promotion_requirements[stage]
        missing = set(required) - set(asset.evidence_log)
        if missing:
            raise PermissionError(f"missing_evidence_gates:{','.join(sorted(missing))}")
        mismatched = []
        for gate in required:
            normalized = self._validate_evidence(asset.evidence_log[gate], gate)
            self._verify_external_evidence(asset.repository, gate, normalized)
            if normalized["commit_sha"] != commit_sha:
                mismatched.append(gate)
        if mismatched:
            raise PermissionError(f"evidence_commit_mismatch:{','.join(sorted(mismatched))}")

    def mark_sandbox_verified(self, repository: str, pinned_commit: str) -> SpecialistRepositoryAsset:
        asset = self.assets.get(repository)
        if asset is None:
            raise KeyError(f"unknown specialist repository: {repository}")
        if asset.status not in {"catalogued", "implemented"}:
            raise SpecialistRegistryError("sandbox_verification_requires_catalogued_or_implemented_state")
        if not SHA_RE.fullmatch(str(pinned_commit)):
            raise SpecialistRegistryError("sandbox_verification_requires_immutable_40_hex_commit_sha")
        self._require_gates(asset, "to_sandbox_verified", pinned_commit)
        asset.status = "sandbox_verified"
        asset.runtime_verified = True
        asset.pinned_commit = pinned_commit
        self._persist()
        return asset

    def promote_to_production(self, repository: str, pinned_commit: str) -> SpecialistRepositoryAsset:
        asset = self.assets.get(repository)
        if asset is None:
            raise KeyError(f"unknown specialist repository: {repository}")
        if asset.status != "sandbox_verified":
            raise SpecialistRegistryError("production_promotion_requires_sandbox_verified_state")
        if not SHA_RE.fullmatch(str(pinned_commit)):
            raise SpecialistRegistryError("production_promotion_requires_immutable_40_hex_commit_sha")
        if asset.pinned_commit != pinned_commit:
            raise SpecialistRegistryError("production_commit_must_match_sandbox_verified_commit")
        self._require_gates(asset, "to_sandbox_verified", pinned_commit)
        self._require_gates(asset, "to_production_verified", pinned_commit)
        asset.status = "production_verified"
        asset.runtime_verified = True
        self._persist()
        return asset

    def discover_by_capability(self, capability_id: str, min_state: str = "sandbox_verified") -> list[SpecialistRepositoryAsset]:
        if min_state not in LIFECYCLE:
            raise SpecialistRegistryError("unknown_minimum_lifecycle_state")
        minimum = LIFECYCLE.index(min_state)
        return [
            asset for asset in self.assets.values()
            if asset.capability_id == capability_id
            and asset.status in LIFECYCLE
            and LIFECYCLE.index(asset.status) >= minimum
        ]

    def _persist(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": "dreamco.specialist_repository_evidence.v1",
            "assets": {
                repository: {
                    "status": asset.status,
                    "runtime_verified": asset.runtime_verified,
                    "pinned_commit": asset.pinned_commit,
                    "evidence_log": asset.evidence_log,
                }
                for repository, asset in sorted(self.assets.items())
                if asset.evidence_log or asset.pinned_commit or asset.status in {"sandbox_verified", "production_verified"}
            },
        }
        fd, temp_name = tempfile.mkstemp(prefix=self.state_path.name + ".", dir=str(self.state_path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(payload, stream, indent=2, sort_keys=True)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_name, self.state_path)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)
