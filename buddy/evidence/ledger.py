"""Compatibility facade for Buddy's signed evidence ledger."""
from __future__ import annotations

from pathlib import Path
from typing import Mapping

from evidence.ledger.four_domain_gate import EvidenceGateError, FourDomainEvidenceGate


class BuddyEvidenceLedger:
    """Expose the established Buddy name while deriving metrics from proof files.

    Caller-supplied metrics are intentionally rejected: metrics must be parsed and
    validated from the hashed domain artifacts by FourDomainEvidenceGate.
    """

    def __init__(self, ledger_dir: str = "evidence/ledger", signing_key: str | bytes | None = None):
        root = Path(ledger_dir)
        self._gate = FourDomainEvidenceGate(
            ledger_dir=root,
            artifacts_dir=root.parent / "artifacts",
            signing_key=signing_key,
        )

    def record_receipt(
        self, domain: str, commit_sha: str, artifacts: Mapping[str, str | Path],
        metrics: Mapping[str, object] | None = None,
    ) -> dict:
        if metrics:
            raise EvidenceGateError("Caller-supplied metrics are not accepted; evidence is derived from artifacts.")
        return self._gate.record_receipt(domain, commit_sha, artifacts)

    def assert_production_ready(self, expected_commit_sha: str) -> dict:
        return self._gate.assert_production_ready(expected_commit_sha)
