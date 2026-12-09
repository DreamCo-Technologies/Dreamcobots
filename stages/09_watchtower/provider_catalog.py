"""Provider-neutral source catalog and per-user source selection for Opportunity Watchtower.

This module validates provider choices and their declared adapter capabilities. It
never fetches remote data, handles credentials, or treats a selection as consent.
Concrete adapters must be separately implemented, reviewed and sandbox-verified.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Mapping

LANES = frozenset({"shopping", "sports_ev", "hustles", "free_resources", "public_benefits", "community_support", "workforce", "government_contracts", "grants_and_funding", "credit", "inventor_support"})
ADAPTER_TYPES = frozenset({"official_api", "public_rss", "public_json_feed", "user_import", "custom_adapter"})
LIFECYCLE = ("discovered", "configured", "connected", "authorized", "healthy", "sandbox-verified", "production-verified")
SECRET_REFERENCE_PREFIX = "secret://"

@dataclass(frozen=True)
class ProviderChoice:
    provider_id: str
    lane: str
    adapter_type: str
    enabled: bool
    credential_ref: str | None
    status: str

def validate_provider_catalog(catalog: Mapping[str, Any]) -> list[ProviderChoice]:
    """Validate a provider catalog; return normalized choices or raise ValueError."""
    if catalog.get("schema") != "dreamco.opportunity_provider_catalog.v1":
        raise ValueError("Unsupported provider catalog schema")
    providers = catalog.get("providers")
    if not isinstance(providers, list):
        raise ValueError("providers must be a list")
    seen: set[str] = set()
    choices: list[ProviderChoice] = []
    for item in providers:
        if not isinstance(item, dict):
            raise ValueError("each provider must be an object")
        provider_id, lane = item.get("provider_id"), item.get("lane")
        adapter_type, status = item.get("adapter_type"), item.get("status", "discovered")
        if not isinstance(provider_id, str) or not provider_id.strip():
            raise ValueError("provider_id must be a non-empty string")
        if provider_id in seen:
            raise ValueError(f"duplicate provider_id: {provider_id}")
        seen.add(provider_id)
        if lane not in LANES:
            raise ValueError(f"unsupported lane for {provider_id}")
        if adapter_type not in ADAPTER_TYPES:
            raise ValueError(f"unsupported adapter_type for {provider_id}")
        if status not in LIFECYCLE:
            raise ValueError(f"invalid lifecycle status for {provider_id}")
        enabled = item.get("enabled", False)
        if not isinstance(enabled, bool):
            raise ValueError(f"enabled must be boolean for {provider_id}")
        credential_ref = item.get("credential_ref")
        if credential_ref is not None and (
            not isinstance(credential_ref, str)
            or not credential_ref.startswith(SECRET_REFERENCE_PREFIX)
            or len(credential_ref) <= len(SECRET_REFERENCE_PREFIX)
        ):
            raise ValueError(f"credential_ref must be a secret:// reference for {provider_id}")
        # A selection cannot self-assert connection, authorization or verification.
        if enabled and status != "discovered":
            raise ValueError(f"{provider_id}: selected catalog entry must start as discovered")
        choices.append(ProviderChoice(provider_id, lane, adapter_type, enabled, credential_ref, status))
    return choices

def selected_providers(catalog: Mapping[str, Any], lane: str | None = None) -> list[ProviderChoice]:
    """Return user-selected providers for a lane; no network action is performed."""
    choices = validate_provider_catalog(catalog)
    if lane is not None and lane not in LANES:
        raise ValueError(f"unsupported lane: {lane}")
    return [c for c in choices if c.enabled and (lane is None or c.lane == lane)]

def provider_readiness(choice: ProviderChoice, adapter_capabilities: set[str]) -> dict[str, Any]:
    """Report adapter coverage separately from selection and lifecycle evidence."""
    required = {"fetch", "normalize", "health_check", "provenance"}
    missing = sorted(required - set(adapter_capabilities))
    return {
        "provider_id": choice.provider_id, "lane": choice.lane,
        "selected": choice.enabled, "status": choice.status,
        "adapter_contract_complete": not missing,
        "missing_adapter_capabilities": missing,
        "network_enabled": False, "authorization_verified": False,
        "production_verified": False,
    }
