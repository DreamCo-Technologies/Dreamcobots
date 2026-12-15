"""Fail-closed adapter to Watchtower's existing source and provider authorization contracts.

This bridge never fetches data, grants rights, or infers consent. The host must supply
per-source approval, item-rights, and research-finding verifiers. All callbacks default
to deny. Provider selection is necessary but never sufficient for authorization.
"""
from __future__ import annotations

import importlib
import sys
import types
from pathlib import Path
from typing import Any, Callable, Mapping

from .contracts import EvidenceRef, Mode


def _watchtower_modules():
    root = Path(__file__).resolve().parents[2]
    watchtower_dir = root / "stages" / "09_watchtower"
    if not watchtower_dir.is_dir():
        raise RuntimeError("canonical Watchtower source modules are unavailable")
    package_name = "dreamco_hustler_watchtower_auth"
    if package_name not in sys.modules:
        package = types.ModuleType(package_name)
        package.__path__ = [str(watchtower_dir)]
        package.__package__ = package_name
        sys.modules[package_name] = package
    source_ingestion = importlib.import_module(f"{package_name}.source_ingestion")
    provider_catalog = importlib.import_module(f"{package_name}.provider_catalog")
    return source_ingestion, provider_catalog


class WatchtowerAuthorizationBridge:
    """Connect Hustler/R&D collectors to the canonical Watchtower source catalogs."""

    def __init__(
        self,
        *,
        source_catalog: Mapping[str, Any],
        provider_catalog: Mapping[str, Any],
        ledger,
        selected_provider_ids: set[str] | list[str] | None = None,
        approval_verifier: Callable[[str, Any], bool] | None = None,
        rights_verifier: Callable[[EvidenceRef, str], bool] | None = None,
        finding_authorizer: Callable[[Mapping[str, Any]], bool] | None = None,
    ):
        source_module, provider_module = _watchtower_modules()
        self._ingestor = source_module.AuthorizedSourceIngestor(source_catalog, ledger, adapters={})
        choices = provider_module.validate_provider_catalog(provider_catalog)
        self._providers = {choice.provider_id: choice for choice in choices}

        selection = provider_catalog.get("user_selection", {})
        configured_selection = selection.get("selected_provider_ids", []) if isinstance(selection, dict) else []
        chosen = configured_selection if selected_provider_ids is None else selected_provider_ids
        if not isinstance(chosen, (set, list, tuple)) or any(
            not isinstance(value, str) or not value.strip() for value in chosen
        ):
            raise ValueError("selected_provider_ids must be a collection of non-empty provider IDs")
        if len(set(chosen)) != len(chosen):
            raise ValueError("selected_provider_ids must not contain duplicates")
        unknown = set(chosen) - set(self._providers)
        if unknown:
            raise ValueError("selected_provider_ids contains an unknown provider")
        self.selected_provider_ids = frozenset(chosen)
        self._approval_verifier_configured = approval_verifier is not None
        self._rights_verifier_configured = rights_verifier is not None
        self._finding_authorizer_configured = finding_authorizer is not None
        self._approval_verifier_configured = approval_verifier is not None
        self._rights_verifier_configured = rights_verifier is not None
        self._finding_authorizer_configured = finding_authorizer is not None
        self._approval_verifier = approval_verifier or (lambda source_id, approval: False)
        self._rights_verifier = rights_verifier or (lambda evidence_ref, mode: False)
        self._finding_authorizer = finding_authorizer or (lambda finding: False)

    def authorize_source(self, source_id: str, approval: Any = None) -> bool:
        """Require catalog registration, provider selection, and a trusted approval."""
        if not isinstance(source_id, str) or source_id not in self._ingestor.sources:
            return False
        choice = self._providers.get(source_id)
        if choice is None or not choice.enabled or source_id not in self.selected_provider_ids:
            return False
        try:
            return self._approval_verifier(source_id, approval) is True
        except Exception:
            return False

    def verify_rights(self, evidence_ref: EvidenceRef, mode: str) -> bool:
        """Verify item-level research/commercial rights; provider selection is irrelevant."""
        if not isinstance(evidence_ref, EvidenceRef) or mode not in {
            Mode.AUTONOMOUS_REVENUE.value, Mode.RND_INVENTION.value
        }:
            return False
        try:
            evidence_ref.validate()
            return self._rights_verifier(evidence_ref, mode) is True
        except Exception:
            return False

    def authorize_finding(self, finding: Mapping[str, Any]) -> bool:
        """Authorize only public, catalogued records after a host item-rights check."""
        if not isinstance(finding, Mapping) or finding.get("data_classification") != "public":
            return False
        source_id = finding.get("source_id")
        if not isinstance(source_id, str) or source_id not in self._ingestor.sources:
            return False
        choice = self._providers.get(source_id)
        if choice is None or not choice.enabled or source_id not in self.selected_provider_ids:
            return False
        try:
            return self._finding_authorizer(finding) is True
        except Exception:
            return False

    def readiness(self) -> dict[str, Any]:
        """Return truthful connection/authorization status without performing network I/O."""
        return {
            "registered_source_ids": sorted(self._ingestor.sources),
            "registered_provider_ids": sorted(self._providers),
            "selected_provider_ids": sorted(self.selected_provider_ids),
            "selected_and_enabled_provider_ids": sorted(
                provider_id for provider_id, choice in self._providers.items()
                if choice.enabled and provider_id in self.selected_provider_ids
            ),
            "source_approval_verifier_configured": self._approval_verifier_configured,
            "rights_verifier_configured": self._rights_verifier_configured,
            "finding_authorizer_configured": self._finding_authorizer_configured,
            "network_requests_performed": False,
        }

    __call__ = authorize_source
