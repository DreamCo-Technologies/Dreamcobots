# DreamCo Bootcamp Commercial Rights and Provenance Policy

**Status:** implementation policy proposal; this document does not certify any source, dataset, model, or training run as approved.
**Owner:** DreamCo Technologies
**Applies to:** Buddy Bootcamp, Dream Brain ingestion, all 65 learning divisions, Model Foundry, model training, and commercial distribution.

## 1. Commercial ownership objective

DreamCo's default product strategy is to create and retain ownership of original DreamCo-authored curriculum, lesson explanations, exercises, assessments, software, model architectures, and independently developed model weights, subject to the rights and obligations applicable to every incorporated input.

A source being free to access, educational, hosted on GitHub, or downloadable from Hugging Face does not by itself authorize copying, adaptation, redistribution, or model training. Rights must be evaluated for the exact asset, version, intended use, and output.

This policy is a conservative engineering control, not a legal opinion. Ambiguous or material licensing questions require qualified legal review.

## 2. Source-specific rules

### 2.1 freeCodeCamp

- Do not automate access to or crawl the live freeCodeCamp website. Its published Terms of Service prohibit automated access and monitoring, subject to the stated public-search-engine indexing exception.
- For permitted repository-based research, use the official freeCodeCamp GitHub repository and pin the exact commit/release.
- Do not assume one license covers every file. The repository distinguishes software from curriculum resources; inspect the license and notices applicable to each exact path and revision.
- The repository software is identified as BSD-3-Clause. Curriculum materials have separate copyright/licensing treatment; curriculum content has been identified as CC BY-SA 4.0. Verify the exact current file/path notices before any reuse.
- For DreamCo's proprietary clean-room curriculum, use only independently developed high-level subject/topic references where legally permissible. Do not copy, adapt, lightly paraphrase, or include ShareAlike curriculum text, challenge wording, tests, or solutions in proprietary lessons or training corpora.
- If DreamCo intentionally reuses or adapts CC BY-SA material, isolate that material and comply with the applicable attribution and ShareAlike requirements; do not label it exclusively proprietary.
- Do not imply freeCodeCamp endorsement, affiliation, sponsorship, or partnership.

Official references:
- https://github.com/freeCodeCamp/freeCodeCamp
- https://github.com/freeCodeCamp/freeCodeCamp/blob/main/LICENSE.md
- https://opensource.freecodecamp.org/terms-of-service/

### 2.2 O*NET

- Prefer official O*NET downloadable database releases or official Web Services; do not scrape pages when an official data package or service is available.
- Record the exact database version, file, retrieval date, source URL, and any third-party exceptions.
- The O*NET 31.0 Database is generally licensed under CC BY 4.0, subject to the license page's stated exceptions. Other O*NET family products and third-party content can have different terms; do not infer that every item on every O*NET site is covered by the database license.
- When using covered database content, credit the O*NET 31.0 Database and USDOL/ETA, link to CC BY 4.0, identify modifications, and follow the O*NET trademark usage rules.
- Use O*NET as an occupational reference/taxonomy input. DreamCo's own lesson content, assessment design, capability taxonomy, and product identity must remain clearly distinguishable.
- Do not state or imply USDOL/ETA approval, endorsement, testing, or affiliation.

Suggested attribution for O*NET 31.0 Database use:
> This program incorporates information from the O*NET 31.0 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under the CC BY 4.0 license. O*NET® is a trademark of USDOL/ETA. DreamCo has modified or supplemented some information. USDOL/ETA has not approved, endorsed, or tested these modifications.

Official references:
- https://www.onetcenter.org/license_db.html
- https://www.onetcenter.org/database.html
- https://www.onetcenter.org/license_agreements.html
- https://creativecommons.org/licenses/by/4.0/

### 2.3 Hugging Face

- Hugging Face is a hosting and distribution platform; it is not a blanket license for hosted models, datasets, code, or Spaces.
- Evaluate every model, dataset, code repository, and other artifact independently.
- Capture the repository ID, immutable revision/commit, model or dataset card, license identifier and full license text, upstream authors, intended-use restrictions, attribution, access terms, and relevant provider terms.
- Missing, conflicting, custom, or unclear license metadata means quarantine pending review; it does not mean permission is granted.
- Review model weights, tokenizer files, code, training data, evaluation data, and generated outputs as distinct rights-bearing assets.
- Do not treat a model's permissive code license as proof that its weights or training data are permissively licensed.
- Do not treat open weights as automatically permitting commercial use, fine-tuning, redistribution, or use in every downstream product.
- Llama, Gemma, OpenRAIL, and other custom/community licenses are conditional. Review the exact version's complete terms and restrictions before approval; do not encode generic assumptions about user thresholds, naming, redistribution, or deployment rights.

Official reference:
- https://huggingface.co/docs/hub/repositories-licenses

## 3. Conservative ingestion decision policy

Every artifact must receive one explicit decision before it enters a DreamCo curriculum build, retrieval corpus, benchmark, or training run:

| Decision | Meaning | Permitted handling |
|---|---|---|
| APPROVED_PERMISSIVE | Exact asset/version and intended use reviewed; commercial use is permitted | Use only within documented scope and notices |
| APPROVED_ATTRIBUTION | Use permitted with attribution or change notices | Use with machine-checked attribution and provenance |
| CONDITIONAL_REVIEW | Custom terms, field-of-use limits, redistribution restrictions, or unresolved obligations | Quarantine until documented legal/owner approval |
| REFERENCE_ONLY | May be consulted for permitted research, but not copied/adapted/trained on under current approval | Store minimal reference metadata and independently author outputs |
| SHAREALIKE_ISOLATED | Reuse is intentionally permitted only with applicable ShareAlike obligations | Keep outputs and notices segregated; never silently merge into proprietary-only materials |
| BLOCKED | Non-commercial, prohibited, incompatible, invalid, or disallowed for the proposed use | Exclude from build and training |
| UNKNOWN_QUARANTINE | Missing, contradictory, or unverifiable rights metadata | No ingestion into production or training |

The allowlist is not an assertion that a license identifier alone clears all rights. MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, ISC, CC0, CC BY 4.0, and Unlicense may be candidates for approval only after verifying the exact asset, notices, scope, and intended use.

The following are conservative default quarantine/block signals for proprietary commercial curriculum and training until reviewed: CC BY-NC variants, CC BY-SA variants, CC BY-ND variants, research-only terms, custom restrictive terms, GPL/AGPL or other reciprocal software/data licenses, non-commercial restrictions, and unknown/other license metadata. A license label by itself does not settle whether or how a particular dataset, software component, or model weight affects a downstream model; legal review must assess the actual asset and use.

No training job may consume an artifact in CONDITIONAL_REVIEW, REFERENCE_ONLY, SHAREALIKE_ISOLATED, BLOCKED, or UNKNOWN_QUARANTINE status unless a separate, explicit, recorded approval authorizes that exact use.

## 4. Required provenance record

Each external artifact must have a versioned record containing at least:

- source platform and canonical repository/source URL;
- exact repository, asset, file paths, and immutable revision/hash;
- creator, copyright owner, and upstream attribution;
- license identifier, full license text or stable license URL, and retrieval date;
- source version/release and relevant terms-of-service version;
- proposed use: inspect, cite, summarize, transform, redistribute, benchmark, train, fine-tune, distill, or deploy;
- commercial-use, redistribution, attribution, ShareAlike, field-of-use, privacy, and model-use findings;
- third-party exceptions, notices, and obligations;
- decision, reviewer, timestamp, evidence, and expiry/re-review trigger;
- downstream datasets, lessons, checkpoints, benchmarks, and products that used the artifact;
- withdrawal, takedown, deletion, or retraining response where required.

The provenance record must be queryable by source, division, dataset, experiment, checkpoint, and product release.

## 5. Clean-room curriculum authoring

For a proprietary DreamCo lesson:

1. A researcher records only permitted reference metadata and high-level learning objectives.
2. An author who is not copying protected expression writes original explanations, examples, exercises, diagrams, tests, and rubrics.
3. A reviewer checks for substantial textual/code similarity, copied problem wording, distinctive sequencing, answer leakage, and incompatible source material.
4. Source references and the clean-room review are attached to the lesson.
5. The lesson is independently tested and versioned.
6. The lesson is eligible for proprietary release only after its source and rights checks pass.

A clean-room label is not a legal safe harbor and does not cure copying. Keep evidence of independent authorship and the source material actually consulted.

## 6. Training and model-weight controls

- Enforce rights checks before data enters preprocessing, tokenization, synthetic-data generation, training, fine-tuning, distillation, or evaluation.
- Keep curriculum/reference-only materials out of model training unless separately approved for that exact training use.
- Preserve lineage from each training example to source artifacts, transformations, split assignment, and approval.
- Maintain separate training, validation, and sealed holdout datasets; prevent benchmark leakage.
- Record base model, tokenizer, code commit, configuration, seed, hardware, dataset manifests, run ID, checkpoint hashes, evaluation metrics, and approvals.
- Do not infer that generated weights are automatically free of all source obligations. Assess the exact licenses, source material, model terms, and applicable law.
- A model checkpoint is not commercially releasable until its complete lineage and intended deployment rights have been reviewed.
- If a source is later found to be improperly included, quarantine affected datasets/checkpoints/releases, trace downstream lineage, and follow the documented remediation process.

## 7. Notices and brand independence

Maintain a generated or reviewed THIRD_PARTY_NOTICES.md for the actual assets included in each release. Retain required copyright notices and license texts for software and models; include applicable attribution and change notices for data/content.

Suggested independence statement:
> DreamCo Bootcamp and its AI models are independently developed products. They are not affiliated with, sponsored by, or endorsed by freeCodeCamp, Hugging Face, or the U.S. Department of Labor, Employment and Training Administration.

This statement does not replace any source-specific attribution, license text, or trademark requirements. Use O*NET® only as an adjective with an appropriate generic product/data description, and do not use third-party names or marks in a way that implies endorsement.

## 8. Automated enforcement and release gates

The ingestion and release pipeline should:

1. resolve immutable source revisions and retrieve license/notice metadata;
2. reject missing or malformed provenance;
3. classify assets using explicit policy rules and conservative quarantine defaults;
4. require human approval for conditional/custom terms;
5. generate attribution and third-party notice inventories;
6. scan lesson and dataset manifests for unapproved source IDs;
7. block training manifests containing non-approved artifacts;
8. emit a machine-readable decision report and audit trail;
9. validate model/data/lesson lineage before release;
10. fail closed when policy services or evidence are unavailable.

Tests must cover permissive approvals, required attribution, ShareAlike isolation, NC rejection, unknown-license quarantine, conflicting metadata, immutable revision changes, expired approvals, missing notices, and attempted use of reference-only assets in training.

## 9. Release acceptance checklist

- [ ] Every external asset has an immutable source/version record.
- [ ] License and terms were checked at the asset level.
- [ ] Intended use is explicitly approved, including commercial training where applicable.
- [ ] Required notices and attributions are generated and verified.
- [ ] ShareAlike and other reciprocal obligations are isolated and honored.
- [ ] No unknown, blocked, or reference-only asset appears in a training manifest.
- [ ] Curriculum clean-room review is complete for proprietary lessons.
- [ ] Dataset and checkpoint lineage is complete.
- [ ] Holdout separation and leakage checks pass.
- [ ] Model terms and deployment rights are reviewed.
- [ ] Third-party brand independence statements are accurate.
- [ ] Release evidence is retained and independently auditable.

## 10. Implementation ownership

Reuse the existing canonical DreamCo ingestion, policy-gate, dataset registry, model registry, experiment ledger, and release-verification systems. Do not create duplicate policy engines or provenance registries. First map this standard onto existing code and identify gaps; then implement the smallest shared enforcement changes with regression tests.

**No training run, paid compute, external API spend, customer-data transfer, model promotion, or production deployment is authorized by this policy document.**

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_dreamco_bootcamp_120_candidates.py](tools/build_dreamco_bootcamp_120_candidates.py)
- [tools/build_dreamco_bootcamp_seed_data.py](tools/build_dreamco_bootcamp_seed_data.py)
- [tools/build_dreamco_bootcamp_tokenizer_manifest.py](tools/build_dreamco_bootcamp_tokenizer_manifest.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
