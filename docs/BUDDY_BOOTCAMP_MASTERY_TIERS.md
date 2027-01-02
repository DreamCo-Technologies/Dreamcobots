# Buddy Bootcamp Mastery: Honest Runtime Tiers

## What the time estimates mean

The following are planning targets, not promises or certification guarantees. Measure actual workflow duration and resource use for each commit.

| Tier | Work performed | Planning target | What it proves |
|---|---|---:|---|
| 1. Knowledge index and router baseline | Index already-present, rights-cleared text; train lightweight lexical routing heads; evaluate on independent holdout | 3–8 minutes for a small repository snapshot | Retrieval/index build and routing baseline only, if rights and holdout gates pass |
| 2. Compact adapter experiment | Fine-tune a supported compact backbone with a real LoRA implementation, fixed tokenizer/base revision, checkpoints and independent evaluation | 45–120 minutes only for a small model/data set on suitable hardware; CPU timing is not guaranteed | Adapter experiment quality on its measured holdout, not all-division mastery |
| 3. From-scratch pretraining | Train new model weights from initialization | Days to weeks or longer, depending on tokens, model size, hardware and quality target | A trained checkpoint only after independent evaluation and release gates |

## Current DreamCo evidence

The latest Fast Track Knowledge Index run on PR #18939 indexed 675 records and 3,771 vocabulary tokens, but reported:

- 0 rights-eligible training records
- 0 independent holdout records
- 675 records with unknown rights, excluded from router training
- Status: NOT_CERTIFIED
- Cost: unmeasured

This is a successful ingestion/indexing workflow with a failed-closed certification result. It is not 55-division mastery, and the unknown-rights source text is not persisted in the approved index.

The current Fast Track implementation is a per-dimension Multinomial Naive Bayes router plus BM25 retrieval. It does not update neural weights. The separate experimental 25M trainer is a from-scratch local CPU/MPS experiment, not LoRA and not a GitHub-hosted GPU training job.

## GitHub runner reality

Current GitHub documentation lists standard public-repository Ubuntu runners at 4 vCPU and 16 GB RAM. Standard private-repository Ubuntu runners are listed at 2 vCPU and 8 GB RAM. GitHub-hosted jobs have a 6-hour maximum execution time. Standard runners are free and unlimited for public repositories; private repository use draws on included compute and can be billed beyond the allowance. GitHub Free currently lists 500 MB of artifact storage and 10 GB of cache storage per repository; check the account's current plan and usage before retaining large checkpoints. Public standard-runner compute is free, but artifact storage is a separate limit.

Sources:
- https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run/choose-the-runner-for-a-job
- https://docs.github.com/en/actions/reference/limits
- https://docs.github.com/en/actions/concepts/billing-and-usage

## Required execution order

1. Keep the 675 unknown-rights records quarantined until rights evidence is reviewed.
2. Generate first-party synthetic router tasks only from canonical DreamCo division metadata, with source hashes and explicit owner authorization.
3. Assign the train/holdout split before training; keep holdout prompt families separate from training templates.
4. Run Tier 1 and publish the router only if every required dimension has enough independent holdout examples and passes the threshold.
5. Treat Tier 2 as a separate optional adapter experiment. Require a supported architecture adapter, pinned base model/tokenizer, approved data, checkpointing, measured runtime, and independent evaluation.
6. Do not label Buddy as Bootcamp-mastered until all required division and college evaluations pass. Retrieval availability and successful training steps are not mastery.

## Cost and approval rules

A public standard GitHub runner may be free, but no workflow may assume all storage, private-repository usage, external downloads, or future compute is free. The auto-ingest workflow inventories source metadata; it does not download YouTube captions, train neural weights, or infer training permission from public availability. Generated evidence is proposed through a PR rather than pushed directly to main.


## Tier 2 implementation status

Tier 2 is a planning target, not an implemented or measured DreamCo training run yet. This PR does not contain a pinned, rights-cleared pretrained base checkpoint or a verified LoRA/QLoRA architecture adapter. The separate 25M experiment trains from random initialization; it is not LoRA. Do not report the 45–120 minute target as achieved until a real adapter run records its base-model revision, license, dataset authorization, hardware, elapsed time, checkpoints and independent holdout result.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/audit_buddy_bootcamp_coverage.py](tools/audit_buddy_bootcamp_coverage.py)
- [tools/buddy_bootcamp_engine.py](tools/buddy_bootcamp_engine.py)
- [tools/buddy_source_bootcamp_planner.py](tools/buddy_source_bootcamp_planner.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
