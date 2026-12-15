"""Single construction path for Watchtower-authorized Hustler and R&D services."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Mapping

from .agents import RDSynthesizer
from .bio_genomics_agent import BioGenomicsAgent
from .collectors import ResearchCollectors
from .dispatcher import BuddyHustlerAgentDispatcher
from .risk_gate import RiskGate
from .watchtower_authorization import WatchtowerAuthorizationBridge


@dataclass(frozen=True)
class HustlerRNDServices:
    authorization: WatchtowerAuthorizationBridge
    collectors: ResearchCollectors
    rd_synthesizer: RDSynthesizer
    bio_genomics: BioGenomicsAgent
    dispatcher: BuddyHustlerAgentDispatcher

    def readiness(self) -> dict[str, Any]:
        auth = self.authorization.readiness()
        source_ready = auth["source_approval_verifier_configured"] and bool(auth["selected_and_enabled_provider_ids"])
        return {
            "authorization": auth,
            "collector_source_authorization": "HOST_VERIFIER_CONFIGURED" if source_ready else "DEFAULT_DENY_OR_PROVIDER_UNSELECTED",
            "commercial_and_research_rights": "HOST_VERIFIER_CONFIGURED" if auth["rights_verifier_configured"] else "DEFAULT_DENY",
            "llm_finding_authorization": "HOST_VERIFIER_CONFIGURED" if auth["finding_authorizer_configured"] else "DEFAULT_DENY",
            "network_requests_performed": False,
            "external_side_effects_performed": False,
        }


def build_hustler_rnd_services(
    *,
    ledger,
    source_catalog: Mapping[str, Any],
    provider_catalog: Mapping[str, Any],
    selected_provider_ids: set[str] | list[str] | None = None,
    approval_verifier: Callable[[str, Any], bool] | None = None,
    rights_verifier: Callable[[Any, str], bool] | None = None,
    finding_authorizer: Callable[[Mapping[str, Any]], bool] | None = None,
    risk_gate: RiskGate | None = None,
    dispatcher_options: Mapping[str, Any] | None = None,
) -> HustlerRNDServices:
    """Wire source selection, item rights, public-finding authorization and Watchtower routing.

    Missing callbacks remain deny-by-default. This factory loads no secrets and makes no
    network calls. Provider selection is necessary but never sufficient for data rights.
    """
    bridge = WatchtowerAuthorizationBridge(
        source_catalog=source_catalog,
        provider_catalog=provider_catalog,
        ledger=ledger,
        selected_provider_ids=selected_provider_ids,
        approval_verifier=approval_verifier,
        rights_verifier=rights_verifier,
        finding_authorizer=finding_authorizer,
    )
    collectors = ResearchCollectors(source_authorizer=bridge.authorize_source)
    rd_synthesizer = RDSynthesizer(finding_authorizer=bridge.authorize_finding)
    bio_genomics = BioGenomicsAgent(
        collectors=collectors,
        finding_authorizer=bridge.authorize_finding,
    )
    options = dict(dispatcher_options or {})
    forbidden = {"ledger", "risk_gate", "rights_verifier", "rd_synthesizer", "bio_agent"}
    if forbidden.intersection(options):
        raise ValueError("dispatcher_options cannot override canonical ledger or authorization wiring")
    dispatcher = BuddyHustlerAgentDispatcher(
        ledger=ledger,
        risk_gate=risk_gate,
        rights_verifier=bridge.verify_rights,
        rd_synthesizer=rd_synthesizer,
        bio_agent=bio_genomics,
        **options,
    )
    return HustlerRNDServices(
        authorization=bridge,
        collectors=collectors,
        rd_synthesizer=rd_synthesizer,
        bio_genomics=bio_genomics,
        dispatcher=dispatcher,
    )
