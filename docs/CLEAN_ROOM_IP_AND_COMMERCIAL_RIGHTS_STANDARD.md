# DreamCo Clean-Room IP, Curriculum Rights, and Commercial Release Standard

**Status:** mandatory proposed control; production enforcement begins only after implementation is merged and verified. This is an engineering policy, not a legal opinion.

## Ownership objective and legal limits

DreamCo's objective is to own its original curriculum text, original labs, original assessments, original software, and independently created model artifacts to the fullest extent permitted by law and contract. Third-party rights remain with their owners. A dataset license, model license, source-code license, provider terms, employment/contractor agreement, privacy obligation, or publicity right is not displaced by a DreamCo provenance label.

Do not state that a generated curriculum or model is "100% owned", "copyright-clear", or "unrestricted" solely because a source is public, factual, metadata-only, government-hosted, or has a low n-gram overlap score. Copyrightability, derivative-work status, compilation rights, contract restrictions, trademark/patent rights, privacy, publicity, and model-provider terms require context-specific review. U.S. federal government works may be public domain in the United States under 17 U.S.C. 105, but exceptions, contractor-created material, embedded third-party material, and non-U.S. rights must be checked.

## Seven approved discovery domains

1. freecodecamp_engineering: use approved repository metadata and topic/skill objectives as discovery signals. Do not copy lesson prose, videos, transcripts, tests, project wording, or expressive sequence. Confirm exact repository license, file scope, and attribution obligations.
2. huggingface_ml_benchmarks: record model/dataset/Space identity, task metadata, declared license, revision, and benchmark facts. Check exact artifact card, dataset terms, gated terms, acceptable-use terms, and underlying components. Block NC, SA, GPL/AGPL, unknown, and unverified sources from this proprietary pipeline.
3. onet_occupations_tasks: preserve exact O*NET release, attribution, license, and field-level provenance. Create original scenarios and learning text; do not claim exclusive rights over source data.
4. official_vendor_security_docs: use standard identifiers, interface facts, API signatures, CLI options, and control IDs only where permitted. Vendor docs may have contractual terms and copyrighted examples; do not ingest prose by default.
5. open_academic_textbooks: require item-level CC0/public-domain/CC-BY or other specifically approved rights. Exclude NC and SA from this proprietary training pipeline. Author independent explanations and retain required attribution.
6. gov_grants_procurement: validate government source ownership and terms per record. A government domain is not proof every embedded work is public domain.
7. dreamco_ci_debugging_sims: ingest only DreamCo-owned or explicitly licensed code, sanitized CI traces, and verified fixes. Remove secrets, credentials, PII, customer content, and confidential third-party material.

## Independent permission dimensions

Every source record must separately document permission to access/collect, retain/transform, display/quote, train models, use commercially, redistribute, and any attribution, privacy, consent, retention, or withdrawal obligations. An allowlist is a prefilter, not a grant of missing permissions. CC-BY-4.0 permits commercial use subject to its terms and attribution; it does not transfer exclusive ownership of the source. CC-BY-SA, CC-BY-NC, GPL, AGPL, unknown, and unverified terms are excluded from this proprietary pipeline unless counsel approves a separately isolated use.

## Clean-room process

1. Record source identity, immutable revision, license evidence, owner, access basis, and permitted metadata in a restricted provenance store.
2. Keep verbatim third-party source text outside the training corpus. Do not show it to a lesson generator or model teacher under a clean-room label.
3. Create a factual blueprint containing only approved facts, identifiers, schemas, skill objectives, and references. Record extraction method and reviewer.
4. Have an independent author or approved generator create original lesson prose, starter code, labs, tests, and answer keys from the blueprint.
5. Run exact-match, near-duplicate, n-gram, and semantic similarity checks where lawful and technically available. Scores are triage signals, not legal proof.
6. Require human rights, technical, and attribution review before training approval.
7. Bind record hash, source references, permissions, reviewer, policy version, and timestamp in a signed provenance receipt. Signing keys remain outside the repository.
8. Permit training only after the separate training-readiness gate approves dataset, holdout, ticket, compute, and worker.

The ownership_curriculum_builder.py script is an engineering prefilter. It does not issue a legal certificate, assert exclusive ownership, or unlock training.

## Training and model lineage

Every dataset and checkpoint must identify the exact base model and immutable revision; full license and acceptable-use terms; tokenizer/processor, adapters, code and configuration hashes; every dataset, permission record, transformation and split; teacher identity/version/output terms; run, seed, compute authorization and worker attestation; evaluation suite and independent reviewer; checkpoint hash and release decision.

A DreamCo-authored adapter or fine-tune does not automatically make the underlying base model or resulting checkpoint exclusively DreamCo-owned. Base-model licenses and third-party components continue to govern. For a fully proprietary stack, use DreamCo-owned base architecture/weights trained only on rights-cleared data, or obtain counsel's documented approval for the exact base license and intended distribution.

## Notices and release gate

Maintain THIRD_PARTY_NOTICES.md with exact component, version/revision, copyright holder, license, attribution, source URL, modifications, and distribution obligations. Do not create a blanket root license purporting to relicense third-party components.

Block commercial release if item-level rights evidence, training permission, commercial permission, attribution, privacy/PII review, provenance integrity, base-model terms, model lineage, independent evaluation, release approval, or withdrawal review is missing. Required outputs: signed rights report, third-party notices, dataset manifest, model card, checkpoint SHA-256, license inventory, evaluation report, SBOM, and rollback/withdrawal procedure.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/datasets/clean_room_rights.py](buddy/datasets/clean_room_rights.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_clean_room_rights.py](tests/test_clean_room_rights.py)
