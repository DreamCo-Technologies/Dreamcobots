"""Fail-closed lifecycle ledger for Buddy-delegated specialist repositories.

Evidence entries are references to independently verified CI, dispatch, and approval
artifacts. This module validates their shape and commit binding. A trusted external
verifier must be injected; without one, evidence cannot be recorded or promoted.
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
LIFECYCLE_ORDER = (
    "discovered",
    "configured",
    "connected",
    "authorized",
    "healthy",
    "sandbox-verified",
    "production-verified",
)
REGISTRY_STATUSES = {"manifest_pr_open", "manifest_pr_closed_unmerged", "manifest_merged_unverified", "catalogued", "implemented"}


class SpecialistRegistryError(ValueError):
    """Invalid catalog, evidence record, or lifecycle transition."""


@dataclass
class SpecialistRepositoryAsset:
    asset_id: str
    repository: str
    capability_id: str
    domain: str
    division_owners: list[str]
    manifest_path: str
    registry_status: str
    current_state: str
    runtime_verified: bool
    local_orchestration: bool
    promotion_requirements: dict[str, list[str]] = field(default_factory=dict)
    pinned_commit: str | None = None
    evidence_log: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def status(self) -> str:
        """Compatibility alias: status now means the actual lifecycle state."""
        return self.current_state


class SpecialistRepositoryRegistry:
    """Loads the single authoritative catalog and enforces sequential evidence gates."""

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
        seen_repositories: set[str] = set()
        for row in raw.get("specialist_repositories", []):
            asset_id = row.get("asset_id")
            repository = row.get("repository")
            capability_id = row.get("capability_id")
            if not isinstance(asset_id, str) or not re.fullmatch(r"repo_[a-z0-9_]+", asset_id):
                raise SpecialistRegistryError("invalid_specialist_asset_id")
            if not isinstance(repository, str) or not re.fullmatch(r"[a-z0-9-]+", repository):
                raise SpecialistRegistryError("invalid_repository_slug")
            if asset_id != "repo_" + repository.replace("-", "_"):
                raise SpecialistRegistryError("specialist_asset_id_repository_mismatch")
            if not isinstance(capability_id, str) or not re.fullmatch(r"dreamco\.[a-z0-9_]+", capability_id):
                raise SpecialistRegistryError("invalid_capability_id")
            if asset_id in self.assets:
                raise SpecialistRegistryError("duplicate_specialist_asset_id")
            if repository in seen_repositories:
                raise SpecialistRegistryError("duplicate_specialist_repository")
            seen_repositories.add(repository)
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

            registry_status = row.get("status")
            if registry_status not in REGISTRY_STATUSES:
                raise SpecialistRegistryError("unknown_specialist_registry_status")
            current_state = row.get("current_state", "discovered")
            if current_state not in LIFECYCLE_ORDER:
                raise SpecialistRegistryError("unknown_specialist_lifecycle_state")

            self.assets[asset_id] = SpecialistRepositoryAsset(
                asset_id=asset_id,
                repository=repository,
                capability_id=capability_id,
                domain=str(row.get("domain", "")),
                division_owners=list(owners),
                manifest_path=str(row.get("manifest_path", "")),
                registry_status=registry_status,
                current_state=current_state,
                runtime_verified=bool(row.get("runtime_verified", False)),
                local_orchestration=False,
                promotion_requirements=normalized,
            )
        if len(self.assets) != 15:
            raise SpecialistRegistryError(f"expected_15_specialist_repositories_found_{len(self.assets)}")
        self._load_state()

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

    def _transition_gates(self, asset: SpecialistRepositoryAsset, target_state: str) -> list[str]:
        declared = set(asset.promotion_requirements["to_sandbox_verified"])
        if target_state == "configured":
            return ["manifest_schema_valid"]
        if target_state == "connected":
            gate = "repository_access_verified" if "repository_access_verified" in declared else "standalone_repository_exists"
            return [gate]
        if target_state == "authorized":
            return ["human_approval_recorded"]
        if target_state == "healthy":
            gate = "ci_media_studio_green" if "ci_media_studio_green" in declared else "ci_green"
            return [gate]
        if target_state == "sandbox-verified":
            return asset.promotion_requirements["to_sandbox_verified"]
        if target_state == "production-verified":
            return (
                asset.promotion_requirements["to_sandbox_verified"]
                + asset.promotion_requirements["to_production_verified"]
            )
        raise SpecialistRegistryError("unsupported_lifecycle_transition_target")

    def _verify_gate_list(self, asset: SpecialistRepositoryAsset, gates: list[str], commit_sha: str) -> None:
        missing = set(gates) - set(asset.evidence_log)
        if missing:
            raise PermissionError(f"missing_evidence_gates:{','.join(sorted(missing))}")
        mismatched = []
        for gate in gates:
            normalized = self._validate_evidence(asset.evidence_log[gate], gate)
            self._verify_external_evidence(asset.repository, gate, normalized)
            if normalized["commit_sha"] != commit_sha:
                mismatched.append(gate)
        if mismatched:
            raise PermissionError(f"evidence_commit_mismatch:{','.join(sorted(mismatched))}")

    def record_evidence(self, asset_id: str, gate: str, evidence: Mapping[str, Any]) -> None:
        asset = self.assets.get(asset_id)
        if asset is None:
            raise KeyError(f"unknown specialist asset: {asset_id}")
        allowed = set(asset.promotion_requirements["to_sandbox_verified"]) | set(
            asset.promotion_requirements["to_production_verified"]
        )
        if gate not in allowed:
            raise SpecialistRegistryError("evidence_gate_not_declared_for_repository")
        normalized = self._validate_evidence(evidence, gate)
        self._verify_external_evidence(asset.repository, gate, normalized)
        asset.evidence_log[gate] = normalized
        self._persist()

    def _advance(self, asset_id: str, target_state: str, pinned_commit: str) -> SpecialistRepositoryAsset:
        asset = self.assets.get(asset_id)
        if asset is None:
            raise KeyError(f"unknown specialist asset: {asset_id}")
        if target_state not in LIFECYCLE_ORDER:
            raise SpecialistRegistryError("unknown_specialist_lifecycle_state")
        if not SHA_RE.fullmatch(str(pinned_commit)):
            raise SpecialistRegistryError("lifecycle_transition_requires_immutable_40_hex_commit_sha")
        current_index = LIFECYCLE_ORDER.index(asset.current_state)
        target_index = LIFECYCLE_ORDER.index(target_state)
        if target_index != current_index + 1:
            raise SpecialistRegistryError(
                f"invalid_lifecycle_transition:{asset.current_state}->{target_state}"
            )
        if asset.pinned_commit and asset.pinned_commit != pinned_commit:
            raise SpecialistRegistryError("lifecycle_transition_commit_must_remain_pinned")
        gates = self._transition_gates(asset, target_state)
        self._verify_gate_list(asset, gates, pinned_commit)
        asset.current_state = target_state
        asset.pinned_commit = pinned_commit
        asset.runtime_verified = target_state == "production-verified"
        self._persist()
        return asset

    def mark_configured(self, asset_id: str, pinned_commit: str) -> SpecialistRepositoryAsset:
        return self._advance(asset_id, "configured", pinned_commit)

    def mark_connected(self, asset_id: str, pinned_commit: str) -> SpecialistRepositoryAsset:
        return self._advance(asset_id, "connected", pinned_commit)

    def mark_authorized(self, asset_id: str, pinned_commit: str) -> SpecialistRepositoryAsset:
        return self._advance(asset_id, "authorized", pinned_commit)

    def mark_healthy(self, asset_id: str, pinned_commit: str) -> SpecialistRepositoryAsset:
        return self._advance(asset_id, "healthy", pinned_commit)

    def mark_sandbox_verified(self, asset_id: str, pinned_commit: str) -> SpecialistRepositoryAsset:
        return self._advance(asset_id, "sandbox-verified", pinned_commit)

    def promote_to_production(self, asset_id: str, pinned_commit: str) -> SpecialistRepositoryAsset:
        return self._advance(asset_id, "production-verified", pinned_commit)

    def discover_by_capability(
        self,
        capability_id: str,
        min_state: str = "sandbox-verified",
    ) -> list[SpecialistRepositoryAsset]:
        if min_state not in LIFECYCLE_ORDER:
            raise SpecialistRegistryError("unknown_minimum_lifecycle_state")
        minimum = LIFECYCLE_ORDER.index(min_state)
        return [
            asset for asset in self.assets.values()
            if asset.capability_id == capability_id
            and LIFECYCLE_ORDER.index(asset.current_state) >= minimum
        ]

    def _load_state(self) -> None:
        if not self.state_path.exists():
            return
        raw = json.loads(self.state_path.read_text(encoding="utf-8"))
        if raw.get("schema") != "dreamco.specialist_repository_evidence.v1":
            raise SpecialistRegistryError("unsupported_evidence_state_schema")
        for asset_id, state in raw.get("assets", {}).items():
            if asset_id not in self.assets:
                raise SpecialistRegistryError("evidence_state_contains_unknown_asset")
            asset = self.assets[asset_id]
            current_state = state.get("current_state", "discovered")
            if current_state not in LIFECYCLE_ORDER:
                raise SpecialistRegistryError("invalid_persisted_lifecycle_state")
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
                self._verify_external_evidence(asset.repository, gate, normalized)
                validated[gate] = normalized
            asset.evidence_log = validated
            runtime_verified = state.get("runtime_verified", False)
            if not isinstance(runtime_verified, bool):
                raise SpecialistRegistryError("invalid_persisted_runtime_verified_flag")
            if current_state != "discovered":
                if not pinned:
                    raise SpecialistRegistryError("non_discovered_state_requires_pinned_commit")
                gates_to_check = []
                state_index = LIFECYCLE_ORDER.index(current_state)
                if state_index >= LIFECYCLE_ORDER.index("configured"):
                    gates_to_check.append("manifest_schema_valid")
                if state_index >= LIFECYCLE_ORDER.index("connected"):
                    gates_to_check.extend(self._transition_gates(asset, "connected"))
                if state_index >= LIFECYCLE_ORDER.index("authorized"):
                    gates_to_check.append("human_approval_recorded")
                if state_index >= LIFECYCLE_ORDER.index("healthy"):
                    gates_to_check.extend(self._transition_gates(asset, "healthy"))
                if state_index >= LIFECYCLE_ORDER.index("sandbox-verified"):
                    gates_to_check.extend(asset.promotion_requirements["to_sandbox_verified"])
                if state_index >= LIFECYCLE_ORDER.index("production-verified"):
                    gates_to_check.extend(asset.promotion_requirements["to_production_verified"])
                self._verify_gate_list(asset, list(dict.fromkeys(gates_to_check)), str(pinned))
            expected_runtime = current_state == "production-verified"
            if runtime_verified is not expected_runtime:
                raise SpecialistRegistryError("persisted_runtime_verified_flag_does_not_match_lifecycle")
            asset.current_state = current_state
            asset.runtime_verified = runtime_verified
            asset.pinned_commit = pinned
            asset.evidence_log = validated

    def _persist(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": "dreamco.specialist_repository_evidence.v1",
            "assets": {
                asset_id: {
                    "current_state": asset.current_state,
                    "runtime_verified": asset.runtime_verified,
                    "pinned_commit": asset.pinned_commit,
                    "evidence_log": asset.evidence_log,
                }
                for asset_id, asset in sorted(self.assets.items())
                if asset.evidence_log or asset.pinned_commit or asset.current_state != "discovered"
            },
        }
        fd, temporary = tempfile.mkstemp(prefix=self.state_path.name + ".", dir=str(self.state_path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(payload, stream, indent=2, sort_keys=True)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.state_path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
