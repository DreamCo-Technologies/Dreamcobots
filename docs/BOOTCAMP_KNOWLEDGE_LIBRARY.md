# DreamCo Bootcamp Knowledge Library

## Purpose

The Knowledge Library is the governed catalog for Bootcamp learning resources across the 55 canonical domains and 65 MasterBot lanes. It is designed to include textbooks, encyclopedias, open courses, official documentation, code repositories, research, videos, webpages, datasets, and user-authorized private documents.

This first slice establishes a stable resource manifest and fail-closed policy validator. It is **not** a crawler, downloader, textbook copier, training launcher, or claim that the catalog is populated.

## Resource lifecycle

1. **Discover** a source and record its canonical URL, source type, language, subject tags, and provenance.
2. **Review rights** at the individual item/edition/revision level. Unknown rights remain metadata-only or link-only.
3. **Authorize access** for the intended use: human study, AI retrieval, original DreamCo summaries, or model training. These are separate permissions.
4. **Ingest** only an authorized copy or owner-private document. Pin edition/revision, retrieval timestamp, and content digest.
5. **Create original learning assets**: chapter-level summaries, glossaries, concept maps, exercises, answer rubrics, projects, and cross-disciplinary tasks.
6. **Route** approved assets to reviewed MasterBot targets. IDs must remain within the canonical 1–65 registry; unresolved ownership stays unassigned.
7. **Assess** with source-grounded tests and independent transfer tasks. Reading or indexing alone is not mastery.
8. **Train** only when separate model-training permission, dataset review, compute approval, and evaluator-only holdout requirements are satisfied.
9. **Revoke or archive** private and permissioned resources when access expires or the owner withdraws permission. Revocation must propagate to derived datasets and future training eligibility under the applicable retention policy.

## Rights and privacy rules

- Publicly reachable does not mean public domain or training permission.
- Unknown, metadata-only, and blocked rights never authorize copying, summarization from full text, dataset creation, or weight training.
- Public-domain, permissive-commercial, first-party, and explicitly permissioned resources still require attribution, source-version pinning, and scope checks.
- User-private resources are owner-scoped and revocable. Private retrieval does not imply permission to train shared model weights.
- Wikipedia/Wikimedia records must preserve the applicable license, attribution, revision, and share-alike obligations. Do not flatten those obligations into a generic "open" label.
- Code catalogs must preserve each repository/package license and distinguish documentation/indexing from copying source code or using code as training data.

## Specialist routing

Each resource may target one or more MasterBot IDs (1–65), with primary ownership resolved through the canonical registry and crosswalk. Shared foundation resources may be visible across lanes, while specialist material is routed to the owning division. A catalog entry does not grant a lane mastery or training approval.

## Code and capability intelligence

The global software catalog should connect language, package, framework, SDK, API, repository, license, version, supported platforms, maintenance status, security advisories, capabilities, human use cases, AI-agent use cases, integration compatibility, dependencies, and project-fit evidence. Prefer existing capability taxonomy and language catalog work over duplicate registries. Search breadth is measured by source coverage and last-refresh evidence; "every code in the world" is an aspirational, continuously refreshed coverage goal, not a provable finite-completion claim.

## Validation

Run:

```bash
python -m unittest tests.test_bootcamp_knowledge_catalog -v
```

The validator performs no network access and has no side effects. It validates catalog metadata and fails closed on unknown rights, invalid routing, missing provenance, and unsafe training flags.

## Not included in this PR

- Source crawling, downloading, OCR, video transcription, or third-party API integrations.
- Full-book extraction or copyrighted-book reproduction.
- Persistent study queues, backend progress storage, or user-facing dashboards.
- Dataset generation, model-weight training, checkpoint creation, or benchmark execution.
- Provider credentials, paid compute, or production deployment.

Those require separate reviewable PRs and explicit source/compute authorization.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/learning/library_knowledge_router.py](buddy/learning/library_knowledge_router.py)
- [tools/buddy_library_knowledge.py](tools/buddy_library_knowledge.py)
- [tools/build_dreamco_bootcamp_120_candidates.py](tools/build_dreamco_bootcamp_120_candidates.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_library_knowledge_router.py](tests/test_buddy_library_knowledge_router.py)
