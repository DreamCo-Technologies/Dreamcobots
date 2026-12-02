# User-selectable Bootcamp training sources

## Product promise
Learners may choose DreamCo Bootcamp materials, Hugging Face datasets/models,
Google-discovered resources, Wikipedia, or another source they are authorized
to use. These are optional ingestion sources. Curriculum compilation, policy
checks, local dataset storage, training, holdout evaluation, and release
packaging run locally. No external provider is a runtime dependency.

## Discovery is not permission
- DreamCo Bootcamp: verify DreamCo authorship or the inbound license.
- Hugging Face: review each exact dataset/model card, revision, underlying
  assets, license, gated terms, and access permissions. The platform has no
  blanket license for everything hosted there.
- Google: search is a discovery connector, not a content license or blanket
  training-data grant. Review the original publisher's terms and rights before
  staging content. Never train directly on search snippets.
- Wikipedia: record article revision, author attribution, and applicable
  CC BY-SA license version. Preserve attribution and share-alike obligations
  for adapted material; do not silently mix it into proprietary datasets.
- Other resources: record publisher, exact license/version, permitted use,
  access conditions, and evidence of permission.

## User workflow
1. User selects connectors and intended use (personal study, non-commercial
   training, or commercial training).
2. Connector discovers metadata and stages only content the user may access.
   Credentials remain in the user's secret store.
3. A fail-closed policy gate evaluates each asset independently. Unknown or
   ambiguous rights remain candidates or blocked, never silently approved.
   Automatic training eligibility mirrors DatasetHub's conservative allowlist
   (CC0, CC BY 3.0/4.0, MIT, Apache-2.0, BSD-2/3-Clause, Unlicense, 0BSD).
   Unknown/custom licenses are blocked; share-alike licenses remain candidates
   pending separate dataset-policy approval; non-commercial licenses are never
   eligible for the commercial Bootcamp fleet. DreamCo proprietary lessons
   require first-party authorship or inbound-license evidence.
4. Local manifests record canonical URL, publisher/author, revision, retrieval
   time, license/version, terms-review time, permission evidence, attribution
   duties, SHA-256, and user selection/consent.
   Hugging Face sources require an exact 40-character revision SHA and
   explicit approval for gated access. Wikipedia sources remain candidates
   until article revision, attribution, share-alike obligations, and a separate
   rights-review reference are recorded; even then they remain candidates until
   DatasetHub's separate license policy explicitly permits that use. Retrieval
   and terms-review timestamps
   must be valid, current, timezone-aware ISO-8601 values; content hashes must
   be 64 hexadecimal characters.
5. Approved content is snapshotted locally. Training can then run offline.
6. Holdout and release checks preserve provenance and license obligations.

## Architecture contracts
- buddy/bootcamp/source_registry.py is provider-neutral and standard-library-only.
  It does not make network requests or start training.
- Provider adapters separately implement discovery/fetch and emit metadata
  plus locally staged bytes.
- Google results remain discovery_only until original-source review.
- Hugging Face and other catalogs are evaluated per exact asset/revision.
- A source-plan approval is not evidence that training happened. The trainer
  independently verifies authorization, hashes, compute limits, run tickets,
  and holdout isolation.

## Acceptance criteria
- Bootcamp runs with all network connectors disabled.
- Every external connector can be enabled/disabled independently.
- Platform terms are never treated as an asset license.
- Missing/unknown permission is never promoted to training approval.
- Google search results never become training examples directly.
- Wikipedia attribution/share-alike duties stay attached to derived artifacts.
- Every staged file is hash-verified and tied to a source/revision manifest.
- Redistribution requires separate license permission.
