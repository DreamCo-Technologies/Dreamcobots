"""Signed, staged Buddy updates with automatic rollback."""

from .client import (
    TrustStore,
    UpdateClient,
    UpdateRejected,
    canonical_manifest_bytes,
    canonical_trust_bytes,
    verify_manifest,
    verify_package,
)

__all__ = [
    "TrustStore",
    "UpdateClient",
    "UpdateRejected",
    "canonical_manifest_bytes",
    "canonical_trust_bytes",
    "verify_manifest",
    "verify_package",
]
