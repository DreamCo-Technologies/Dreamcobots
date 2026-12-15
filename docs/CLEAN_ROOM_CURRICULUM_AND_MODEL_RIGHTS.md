# Clean-Room Curriculum, Provenance, and Model Rights Standard

## Status and scope

This standard governs source intake, curriculum authoring, evaluation assets, datasets, and model lineage. It is a technical control framework, not legal advice, a copyright opinion, or a guarantee that DreamCo owns every contribution or every trained parameter.

## Non-negotiable rules

1. No source enters training solely because it is publicly accessible.
2. Record the exact asset, version, origin, rights holder, license identifier and version, acquisition date, permitted use, attribution, and review decision.
3. Unknown, missing, ambiguous, custom, non-commercial, ShareAlike, copyleft, gated, or contract-restricted rights are blocked pending documented legal review. This includes CC-BY-SA, CC-BY-NC, GPL, AGPL, LGPL, and incompatible dataset/model terms.
4. Separate source metadata/factual task descriptors from expressive source text. Metadata extraction does not authorize copying protected expression or bypass website/API terms.
5. Clean-room authors must receive only approved factual blueprints and constraints, not restricted source prose, examples, solutions, or code.
6. Store source excerpts used for overlap screening in a restricted transient workspace; do not export them into the training corpus or ordinary build logs.
7. Similarity/overlap thresholds are screening signals, not legal safe harbors. A 5-gram score below 5% does not prove independent authorship or eliminate copyright risk.
8. CC-BY-4.0 is commercially usable subject to attribution and other license conditions; it does not automatically confer exclusive ownership of the source-derived material. CC0/public-domain facts and DreamCo-original expression must be separately labeled.
9. Public-domain status must be established per work. Not all government-funded, contractor-created, state/local, or hosted material is automatically public domain. U.S. federal employee works under 17 U.S.C. 105 require a work-specific assessment; third-party material may be embedded.
10. Keep a complete THIRD_PARTY_NOTICES.md and per-record attribution/obligation ledger.

## Seven intake domains

- freeCodeCamp: use approved repository materials under their actual pinned license; extract skill objectives and testable outcomes. Rewrite all expressive prompts, walkthroughs, examples, and starter code independently.
- Hugging Face: review each model, dataset, tokenizer, code artifact, and benchmark separately. A repository-level license label is not enough. Record base-model restrictions and acceptable use terms.
- O*NET: record the applicable CC-BY attribution and version. Create original DreamCo scenarios; do not claim exclusive ownership over licensed source facts or text.
- Official documentation: retain only legally reviewed API facts, interface signatures, identifiers, and standards requirements. Vendor documentation terms and API terms still apply.
- Academic sources: assess each paper, dataset, textbook, figure, code appendix, and supplementary artifact independently. Exclude NC and SA materials from this proprietary pipeline.
- Government/procurement: assess each asset's author, agency, contractor status, embedded third-party content, and data-use terms. Do not assume SAM.gov or state/local content is public domain.
- DreamCo internal: require repository ownership/authorization, contributor rights, secret/PII scrubbing, and evidence that failures/fixes are real and reproducible.

## Model and weight lineage

A trained checkpoint is not automatically exclusively owned by DreamCo because the training corpus passed this gate. Record:
- base model name, exact revision, model card, license, terms, and provenance;
- tokenizer, vocabulary, configuration, and inherited components;
- every adapter, merged checkpoint, optimizer artifact, and training dataset manifest;
- data author/rights status and exclusions;
- training code commit, run ticket, worker attestation, compute authorization, and reproducible run receipt;
- independent evaluation and legal review.

If a third-party base model is used, DreamCo's rights in modifications and output remain subject to the base model license and applicable law. For an ownership objective requiring no third-party model-weight entanglement, train from a DreamCo-controlled initialization using only cleared data and independently authored code, after legal review.

## Release gate

Training and commercial release remain blocked unless:
- all seven domain inventories are represented where required;
- every asset has a resolved license and rights decision;
- all attribution and notice obligations are fulfilled;
- clean-room authoring and overlap screening are recorded;
- no prohibited source material or secrets/PII entered the corpus;
- the independent training-readiness gate passes;
- model lineage and checkpoint hashes are complete;
- legal review approves the intended commercial distribution.

A generated provenance certificate is an integrity and audit record only. It is not a title instrument or an ownership guarantee.
