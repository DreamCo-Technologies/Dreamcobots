# WEB-101, WEB-102 and WEB-103

Original fictional examples teach people and Buddy how to extract facts and
entity triples, diagnose tested software fixes, and order procedural steps.
The targets are 92% precision (with full reference coverage), 88% correct
solutions and 90% pairwise ordering with all required steps. These are
assessment thresholds, not achieved model scores. Public transfer examples are
practice only; independent mastery requires unseen private holdouts and
retention/regression evidence.

Generate deterministic module JSONL locally:
```sh
python -m buddy.learning.web_learning_curriculum > web-curriculum.jsonl
python -m buddy.learning.web_learning_curriculum --grade WEB-102 debug-practice --answer-json '["guard_empty","normalize_units"]'
```

The shared course registry records reviewed-candidate status only; it does not
automatically schedule drafts or grant model-training rights. The separate
authorized web export review producer may supply a local receipt to
`review_training_candidate`; a trusted host must independently validate its
exact rights, identity, expiry, review and content hashes. A candidate receipt
does not start SFT/QLoRA or full-weight training. Submit separately to the
existing signed five-prerequisite training readiness gate with a rights-cleared
dataset, isolated private holdout, signed ticket, compute lease and worker
attestation. Never put private source text or receipts in the public dashboard.

- Wikimedia: verify each source revision and license, attribution, and applicable share-alike obligations. See [Wikimedia terms](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use) and [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- Reddit: obtain express rightsholder permission for ML training and applicable provider agreement/commercial clearance; see [Data API Terms](https://redditinc.com/policies/data-api-terms).
- YouTube: caption download requires authorized edit access to that video's captions, and separate training rights; see [captions.download](https://developers.google.com/youtube/data/reference/rest/v3/captions/download).

No provider access, fetching, video transcription, or third-party content was
used by the compiler. Rewriting and low overlap do not prove ownership or
resolve licensing obligations.

## Authorized local review and model-candidate intake

Given explicitly authorized local source/review files and a current rights
manifest, run the bounded review producer without a network request:

```sh
python -m buddy.knowledge.authorized_web_ingestion /authorized/local --rights-file rights.json --review-file review.json --authorized --output-name review-receipt.json
```

The receipt is local and private. Prepare a local array of selected review
receipts and a matching local consent array binding exact receipt/source/review
and rights digests, model registry digest, 120-target model identity and
version, requested language, method, split, expiry and consent. The candidate
intake command produces metadata-only output for future signed gate review:

```sh
python -m buddy.training.web_candidate_intake --receipts /authorized/local/reviews.json --consents /authorized/local/consents.json --public-summary > /authorized/local/web-summary.json
```

Open Buddy's learning lab and choose that aggregate summary file. The picker
does not upload, persist, dispatch, or start training. The Command Center
shows public synthetic module metadata only; no private source or candidate
receipt is included.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_adaptive_curriculum.py](tools/buddy_adaptive_curriculum.py)
- [tools/buddy_conversation_learning_policy.py](tools/buddy_conversation_learning_policy.py)
- [tools/buddy_failure_learning.py](tools/buddy_failure_learning.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_adaptive_curriculum.py](tests/test_buddy_adaptive_curriculum.py)
- [tests/test_buddy_conversation_learning_policy.py](tests/test_buddy_conversation_learning_policy.py)
- [tests/test_buddy_failure_learning.py](tests/test_buddy_failure_learning.py)
