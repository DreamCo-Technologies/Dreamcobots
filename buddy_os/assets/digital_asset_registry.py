"""Governed digital-asset registry for Buddy.

Assets are first-class objects: discoverable, versioned, attributable and
connected to capabilities. Secret material is represented only by references.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
from typing import Dict, Iterable, List, Optional


ASSET_TYPES = (
    "agent", "bot", "skill", "tool", "api", "connector", "model", "dataset",
    "prompt", "workflow", "code", "repository", "document", "knowledge",
    "template", "schema", "configuration", "infrastructure", "benchmark",
    "experiment", "policy", "media", "image", "audio", "video", "font",
    "package", "container", "plugin", "report", "dashboard", "secret_reference",
)


@dataclass
class DigitalAsset:
    asset_id: str
    name: str
    asset_type: str
    description: str = ""
    version: str = "0.1.0"
    source_uri: Optional[str] = None
    content_hash: Optional[str] = None
    owner: Optional[str] = None
    license: Optional[str] = None
    provenance: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    capabilities: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    lifecycle: str = "discovered"
    utility_score: float = 0.0
    trust_score: float = 0.0
    risk_score: float = 0.0
    secret_ref_only: bool = False
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class DigitalAssetRegistry:
    """In-memory registry suitable for tests and as a persistence adapter contract."""

    def __init__(self) -> None:
        self._assets: Dict[str, DigitalAsset] = {}

    @staticmethod
    def fingerprint(content: bytes) -> str:
        return "sha256:" + sha256(content).hexdigest()

    def register(self, asset: DigitalAsset) -> DigitalAsset:
        if asset.asset_type not in ASSET_TYPES:
            raise ValueError(f"unsupported asset type: {asset.asset_type}")
        if asset.secret_ref_only and asset.asset_type != "secret_reference":
            raise ValueError("secret_ref_only assets must use secret_reference type")
        self._assets[asset.asset_id] = asset
        return asset

    def get(self, asset_id: str) -> Optional[DigitalAsset]:
        return self._assets.get(asset_id)

    def search(self, query: str = "", asset_type: Optional[str] = None, tag: Optional[str] = None) -> List[DigitalAsset]:
        needle = query.lower().strip()
        result = []
        for asset in self._assets.values():
            haystack = " ".join([asset.name, asset.description, *asset.tags, *asset.capabilities]).lower()
            if needle and needle not in haystack:
                continue
            if asset_type and asset.asset_type != asset_type:
                continue
            if tag and tag not in asset.tags:
                continue
            result.append(asset)
        return sorted(result, key=lambda item: (-item.utility_score, item.name))

    def capability_assets(self, capability: str) -> List[DigitalAsset]:
        return self.search(asset_type=None, query=capability)

    def manifest(self) -> List[dict]:
        return [asdict(asset) for asset in sorted(self._assets.values(), key=lambda item: item.asset_id)]

    def dependencies_of(self, asset_id: str) -> Iterable[DigitalAsset]:
        asset = self.get(asset_id)
        if not asset:
            return ()
        return tuple(self._assets[dep] for dep in asset.dependencies if dep in self._assets)


# Specialist repository federation is a governed extension of the generic asset registry.
from .specialist_repository_registry import (
    SpecialistRegistryError,
    SpecialistRepositoryAsset,
    SpecialistRepositoryRegistry,
)


class DreamCoAssetRegistryExtension(DigitalAssetRegistry):
    """Expose specialist repositories as ordinary Buddy assets plus gated lifecycle APIs.

    The generic asset search remains available. Specialist lifecycle changes are
    delegated to SpecialistRepositoryRegistry, whose default evidence verifier fails
    closed until a trusted GitHub-attestation verifier is explicitly injected.
    """

    def __init__(
        self,
        catalog_path: str = "config/specialist-repository-registry.json",
        state_path: str = "evidence/specialist-repository-evidence.json",
        evidence_verifier=None,
    ) -> None:
        super().__init__()
        self.specialist_registry = SpecialistRepositoryRegistry(
            catalog_path=catalog_path,
            state_path=state_path,
            evidence_verifier=evidence_verifier,
        )
        self._sync_specialist_assets()

    @property
    def assets(self):
        return self.specialist_registry.assets

    @property
    def required_gates_by_asset(self):
        return {
            repository: asset.promotion_requirements
            for repository, asset in self.specialist_registry.assets.items()
        }

    def _sync_specialist_assets(self) -> None:
        for specialist in self.specialist_registry.assets.values():
            self.register(
                DigitalAsset(
                    asset_id=f"specialist_repo:{specialist.repository}",
                    name=specialist.repository,
                    asset_type="repository",
                    description=f"Specialist domain: {specialist.domain}. Lifecycle: {specialist.current_state}.",
                    source_uri=f"https://github.com/DreamCo-Technologies/{specialist.repository}",
                    owner="DreamCo-Technologies",
                    license="PROPRIETARY-DREAMCO",
                    capabilities=[specialist.capability_id],
                    tags=["specialist_repository", *specialist.division_owners],
                    lifecycle=specialist.current_state,
                    trust_score=0.0,
                    risk_score=0.0,
                )
            )

    def record_evidence(self, repository: str, gate: str, evidence) -> None:
        self.specialist_registry.record_evidence(repository, gate, evidence)

    def mark_configured(self, repository: str, pinned_commit: str) -> SpecialistRepositoryAsset:
        asset = self.specialist_registry.mark_configured(repository, pinned_commit)
        self._sync_specialist_assets()
        return asset

    def mark_connected(self, repository: str, pinned_commit: str) -> SpecialistRepositoryAsset:
        asset = self.specialist_registry.mark_connected(repository, pinned_commit)
        self._sync_specialist_assets()
        return asset

    def mark_authorized(self, repository: str, pinned_commit: str) -> SpecialistRepositoryAsset:
        asset = self.specialist_registry.mark_authorized(repository, pinned_commit)
        self._sync_specialist_assets()
        return asset

    def mark_healthy(self, repository: str, pinned_commit: str) -> SpecialistRepositoryAsset:
        asset = self.specialist_registry.mark_healthy(repository, pinned_commit)
        self._sync_specialist_assets()
        return asset

    def mark_sandbox_verified(self, repository: str, pinned_commit: str) -> SpecialistRepositoryAsset:
        asset = self.specialist_registry.mark_sandbox_verified(repository, pinned_commit)
        self._sync_specialist_assets()
        return asset

    def promote_to_production(self, repository: str, pinned_commit: str) -> SpecialistRepositoryAsset:
        asset = self.specialist_registry.promote_to_production(repository, pinned_commit)
        self._sync_specialist_assets()
        return asset

    def discover_by_capability(self, capability_id: str, min_state: str = "sandbox_verified"):
        return self.specialist_registry.discover_by_capability(capability_id, min_state)
