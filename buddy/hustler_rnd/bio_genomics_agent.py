"""Evidence-oriented biomedical and genomics literature discovery."""
from __future__ import annotations

from typing import Any

from .collectors import ResearchCollectors
from .agents import RDSynthesizer


class BioGenomicsAgent:
    def __init__(self, collectors: ResearchCollectors | None = None, finding_authorizer=None):
        self.collectors = collectors
        self.synthesizer = RDSynthesizer(finding_authorizer=finding_authorizer)

    def search_literature(self, query: str, *, limit: int = 10, authorization=None) -> dict[str, Any]:
        return (self.collectors or ResearchCollectors()).pubmed_search(query, limit=limit, authorization=authorization)

    def fetch_abstracts(self, record_ids: list[str], *, authorization=None) -> dict[str, Any]:
        return (self.collectors or ResearchCollectors()).pubmed_abstracts(
            record_ids, authorization=authorization
        )

    def search_gene_records(self, query: str, *, limit: int = 10, authorization=None) -> dict[str, Any]:
        return (self.collectors or ResearchCollectors()).ncbi_gene_search(query, limit=limit, authorization=authorization)

    def fetch_gene_summaries(self, record_ids: list[str], *, authorization=None) -> dict[str, Any]:
        return (self.collectors or ResearchCollectors()).ncbi_gene_summaries(
            record_ids, authorization=authorization
        )

    def search_compound_records(self, query: str, *, limit: int = 10, authorization=None) -> dict[str, Any]:
        return (self.collectors or ResearchCollectors()).chembl_molecule_search(query, limit=limit, authorization=authorization)

    def search_activity_records(self, target_chembl_id: str, *, limit: int = 10,
                                authorization=None) -> dict[str, Any]:
        return (self.collectors or ResearchCollectors()).chembl_activity_search(
            target_chembl_id, limit=limit, authorization=authorization
        )

    def build_hypothesis_with_llm(self, question: str, findings: list[dict[str, Any]], *,
                                  provider: str, model: str, paid_approval_id: str = "") -> dict[str, Any]:
        return self.synthesizer.synthesize_with_llm(
            question, findings, provider=provider, model=model,
            paid_approval_id=paid_approval_id,
        )

    def build_hypothesis(self, question: str, findings: list[dict[str, Any]]) -> dict[str, Any]:
        return self.synthesizer.synthesize(question, findings)
