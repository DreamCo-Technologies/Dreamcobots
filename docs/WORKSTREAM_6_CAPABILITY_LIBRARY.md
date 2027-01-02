# Workstream 6 — Global Capability & Software Intelligence Library

## Purpose and boundaries

This profile index describes languages, frameworks, packages, databases, runtimes and tools so Buddy can compare technologies for project briefs. The record preserves the supplied 22-field descriptive core (including tested-capability and lifecycle fields) and adds separate evidence, timestamp, offline, tag, platform and hardware-constraint metadata. It is a technical-profile layer over the existing config/library_ecosystems.json, 531-item unverified seed catalog, buddy.learning.universal_library_registry, study-guide schema, and Bootcamp curriculum. It does not replace those registries or the canonical capability taxonomy.

The first implementation stores reviewed technical profiles in a local SQLite WAL database. It does not automatically download packages, execute third-party code, grant training rights, or claim worldwide catalog completeness. Candidate discovery metadata remains distinct from a researched profile. The importer brings all 531 existing seed candidates into a separate metadata-only table and retains their download-pending and execution-prohibited policy; candidate import never creates a technology profile.

## Verification lifecycle

researched → documented → installed → tested → benchmarked → verified

New profiles may be registered only as researched. The documented stage is reached only through a matching passing evidence receipt. Every promotion advances exactly one stage and requires an existing JSON evidence receipt inside the configured evidence root. A receipt must match the technology ID and target stage, say passed, and include a run ID, 40-character commit SHA, an artifact path inside the evidence root, and a SHA-256 digest that is recomputed against the actual artifact bytes. Receipts are hashed into an append-only evidence ledger. The verified_at field is set only on the final verified stage.

Receipt schema: dreamco.capability_evidence.v1. This receipt format checks file integrity and profile/stage binding; it is not itself a cryptographic GitHub Actions attestation. The verified stage therefore means the complete local evidence lifecycle has passing, hash-bound receipts, not that DreamCo has certified the technology for production. A trusted attestation verifier is required before using this stage as a release authorization.

Example receipt fields: schema, tech_id, stage, result, run_id, commit_sha, artifact_sha256.

## Project matcher

The matcher returns per-layer recommendations with matched terms, evidence stage, evidence reference, constraint exclusions, and missing core layers. require_verified=True means exactly the verified stage. License allowlists, offline-only mode, platform, RAM and accelerator constraints are applied before ranking. Compatibility declarations are checked against the selected language before a framework, database, package or runtime can be recommended. Up to four ranked packages are returned. A stack is complete only when language, framework and database layers are present; packages and runtimes are additive.

## Run tests

python -m pytest -q tests/test_capability_library.py

## Seed policy

The seed helper adds only six researched profile drafts (Python, TypeScript, SQLite, FastAPI, PyTorch and Playwright). It does not call them tested or verified. The existing 531 seed candidates remain unverified until identity, version, official documentation, rights, security and sandbox evidence are separately reviewed.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/knowledge/capability_library.py](buddy/knowledge/capability_library.py)
- [buddy/world/global_intelligence_hub.py](buddy/world/global_intelligence_hub.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_capability_library.py](tests/test_capability_library.py)
- [tests/test_capability_library_tools.py](tests/test_capability_library_tools.py)
- [tests/test_global_intelligence_hub.py](tests/test_global_intelligence_hub.py)
