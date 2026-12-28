# Buddy O*NET 31.0 Task Snapshot Import

## Purpose

This manual-only workflow downloads the official O*NET 31.0 Task Statements CSV, imports its occupation/task identifiers and source provenance, validates the complete release snapshot, and uploads a review artifact. It does not assign DreamCo lanes, execution tiers, training rights, or task mastery.

## Run

Open GitHub Actions and run Buddy O*NET 31.0 Task Snapshot Import. The release, download URL, and expected task count are pinned in the workflow and validator; the run fails closed if the source count or import integrity differs.

## Outputs

- data/onet/onet-task-index.json
- stages/02_curriculum/onet_task_candidates.jsonl

The index retains O*NET release 31.0, official download URL, CC BY 4.0 attribution, and the SHA-256 of the downloaded CSV. The validator cross-checks every candidate JSONL identity against the index and rejects duplicates, missing rows, source-hash drift, unexpected lane/tier assignments, or training eligibility.

## Deliberate limits

All imported tasks remain unmapped with mapping_status pending_domain_and_tier_review, execution_tier null, and training_eligible false. The artifact is a source snapshot for domain-owner review, not an approved 65-lane task map or a training dataset. A separate owner-reviewed mapping PR is required before any of the 260 AI/robot/swarm/human tiers can be populated. Model training, production routing, and graduation remain disabled.
