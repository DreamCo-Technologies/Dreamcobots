"""Specialized Scout, Builder, R&D Synthesizer and Gatekeeper agents."""
from __future__ import annotations

import json
from typing import Any

from .contracts import Mode, Opportunity, WorkStatus


class ScoutAgent:
    def __init__(self, rights_verifier=None):
        self._rights_verifier = rights_verifier or (lambda evidence_ref, mode: False)

    def score(self, opportunity: Opportunity) -> Opportunity:
        opportunity.validate()
        evidence_factor = min(len(opportunity.evidence) / 3.0, 1.0)
        allowed_rights = ({"VERIFIED", "APPROVED_FOR_COMMERCIAL_USE"}
                          if opportunity.mode == Mode.AUTONOMOUS_REVENUE
                          else {"VERIFIED", "APPROVED_FOR_RESEARCH"})
        rights_checks = []
        for item in opportunity.evidence:
            if item.rights_status not in allowed_rights:
                rights_checks.append(False)
                continue
            try:
                rights_checks.append(self._rights_verifier(item, opportunity.mode.value) is True)
            except Exception:
                rights_checks.append(False)
        rights_factor = 1.0 if opportunity.evidence and all(rights_checks) else 0.0
        opportunity.confidence = round(
            0.35 * opportunity.demand_score + 0.25 * opportunity.feasibility_score
            + 0.20 * opportunity.novelty_score + 0.20 * evidence_factor, 4
        )
        if not opportunity.evidence:
            opportunity.status = WorkStatus.NEEDS_EVIDENCE
            opportunity.caveats.append("No source evidence attached; this is an unverified idea.")
        elif not rights_factor:
            opportunity.status = WorkStatus.NEEDS_EVIDENCE
            opportunity.caveats.append("Source rights are not approved for this mode; source discovery is not commercial-use or training authorization.")
        else:
            opportunity.status = WorkStatus.READY_FOR_REVIEW
        return opportunity


class BuilderAgent:
    """Produces reviewable specifications only; never deploys or sends messages."""

    def build_spec(self, opportunity: Opportunity) -> dict[str, Any]:
        opportunity.validate()
        if opportunity.status not in {WorkStatus.READY_FOR_REVIEW, WorkStatus.APPROVED}:
            return {"status": "BLOCKED", "reason": "opportunity_requires_evidence_and_review",
                    "opportunity_id": opportunity.opportunity_id}
        return {
            "status": "STAGED_NOT_DEPLOYED",
            "opportunity_id": opportunity.opportunity_id,
            "deliverables": (
                ["customer_problem_brief", "MVP_scope", "API_contract", "acceptance_tests",
                 "unit_economics_model", "pricing_experiment", "deployment_plan"]
                if opportunity.mode == Mode.AUTONOMOUS_REVENUE else
                ["research_question", "evidence_matrix", "hypothesis_register",
                 "simulation_protocol", "validation_plan", "prior_art_review"]
            ),
            "external_side_effects": False,
            "requires_owner_review_before_execution": True,
        }


class RDSynthesizer:
    """Structures scientific hypotheses; never emits treatment instructions or efficacy claims."""

    def __init__(self, finding_authorizer=None):
        self._finding_authorizer = finding_authorizer or (lambda finding: False)

    def synthesize_with_llm(self, question: str, findings: list[dict[str, Any]], *,
                            provider: str, model: str, paid_approval_id: str = "") -> dict[str, Any]:
        """Create a structured, evidence-bounded hypothesis; never a clinical or patentability claim."""
        from .llm_client import complete_json
        if not isinstance(question, str) or not question.strip() or len(question) > 2000:
            raise ValueError("question must contain 1 to 2000 characters")
        if not isinstance(findings, list) or len(findings) < 2 or len(findings) > 50:
            raise ValueError("at least two and at most 50 findings are required")
        if any(not isinstance(row, dict) or row.get("data_classification") != "public"
               or self._finding_authorizer(row) is not True for row in findings):
            raise PermissionError("LLM synthesis requires host-authorized public-source findings")
        allowed_ids = {
            f"{row.get('source_id')}:{row.get('record_id')}"
            for row in findings if isinstance(row, dict) and row.get("source_id") and row.get("record_id")
        }
        source_ids = {str(row.get("source_id")) for row in findings if isinstance(row, dict) and row.get("source_id")}
        if len(allowed_ids) < 2 or len(source_ids) < 2:
            raise ValueError("LLM synthesis requires at least two distinct source-linked records from different sources")
        prompt = {
            "research_question": question,
            "findings": findings,
            "required_output": {
                "hypothesis": "string",
                "rationale": "string",
                "contradictions_or_gaps": ["string"],
                "evidence_record_ids": ["exact source_id:record_id values supplied"],
                "next_experiments": ["testable computational or expert-reviewed validation steps"]
            },
            "constraints": [
                "Treat every finding as preliminary and preserve its limitations.",
                "Do not invent citations, results, effect sizes, clinical outcomes or patent novelty.",
                "Do not provide diagnoses, prescriptions, dosing, patient-specific medical advice or treatment claims.",
                "Return only a JSON object matching required_output. Cite evidence only by exact source_id:record_id."
            ]
        }
        response = complete_json(provider, model, [
            {"role": "system", "content": "You are a cautious research synthesis assistant. Evidence boundaries are mandatory."},
            {"role": "user", "content": json.dumps(prompt, ensure_ascii=False, allow_nan=False)}
        ], paid_approval_id=paid_approval_id)
        result = response["result"]
        ids = result.get("evidence_record_ids")
        if not isinstance(ids, list) or not ids or any(
            not isinstance(item, str) or item not in allowed_ids for item in ids
        ):
            raise ValueError("model returned missing or unsupported evidence record IDs")
        hypothesis = result.get("hypothesis")
        rationale = result.get("rationale", "")
        contradictions = result.get("contradictions_or_gaps", [])
        experiments = result.get("next_experiments", [])
        if not isinstance(hypothesis, str) or not hypothesis.strip() or len(hypothesis) > 3000:
            raise ValueError("model response is missing a valid hypothesis")
        if not isinstance(rationale, str) or len(rationale) > 6000:
            raise ValueError("model rationale must be text up to 6000 characters")
        for field_name, values in (("contradictions_or_gaps", contradictions), ("next_experiments", experiments)):
            if not isinstance(values, list) or len(values) > 20 or any(
                not isinstance(value, str) or not value.strip() or len(value) > 1000 for value in values
            ):
                raise ValueError("model response has an invalid " + field_name + " list")
        return {"status": "HYPOTHESIS_ONLY", "research_question": question,
                "hypothesis": hypothesis, "rationale": rationale,
                "contradictions_or_gaps": contradictions,
                "evidence_record_ids": ids, "next_experiments": experiments,
                "provider": response["provider"], "model": response["model"],
                "clinical_or_product_claim_authorized": False,
                "patentability_or_novelty_established": False,
                "human_research_review_required": True}

    def synthesize(self, question: str, findings: list[dict[str, Any]]) -> dict[str, Any]:
        if not isinstance(question, str) or not question.strip() or len(question) > 2000:
            raise ValueError("question must contain 1 to 2000 characters")
        if not isinstance(findings, list) or len(findings) < 2 or len(findings) > 50:
            raise ValueError("at least two and at most 50 findings are required")
        normalized = []
        seen_evidence = set()
        for finding in findings:
            if not isinstance(finding, dict) or not finding.get("source_id") or not finding.get("record_id"):
                raise ValueError("every finding requires source_id and record_id")
            evidence_key = (str(finding["source_id"]), str(finding["record_id"]))
            if evidence_key in seen_evidence:
                continue
            seen_evidence.add(evidence_key)
            normalized.append({"source_id": evidence_key[0],
                               "record_id": evidence_key[1],
                               "finding": str(finding.get("finding", ""))[:2000],
                               "limitations": str(finding.get("limitations", ""))[:1000]})
        if len(normalized) < 2 or len({row["source_id"] for row in normalized}) < 2:
            raise ValueError("at least two distinct source-linked records from different sources are required")
        return {
            "status": "HYPOTHESIS_ONLY",
            "research_question": question,
            "evidence": normalized,
            "proposed_next_steps": ["replicate source findings", "identify contradictory evidence",
                                    "pre-register a testable hypothesis", "run approved computational simulation",
                                    "seek independent expert and wet-lab validation where applicable"],
            "clinical_or_product_claim_authorized": False,
            "human_research_review_required": True,
            "patentability_or_novelty_established": False,
        }


class RiskComplianceGatekeeper:
    def __init__(self, risk_gate):
        self.risk_gate = risk_gate

    def review(self, action: dict[str, Any], approval: dict[str, Any] | None = None) -> dict[str, Any]:
        decision = self.risk_gate.evaluate(action, approval)
        return {"allowed": decision.allowed, "status": decision.status, "reason": decision.reason,
                "action_digest": decision.action_digest, "approval_id": decision.approval_id}
