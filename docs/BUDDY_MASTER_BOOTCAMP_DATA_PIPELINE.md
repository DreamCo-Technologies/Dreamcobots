# Buddy Master Bootcamp Data Pipeline

> **SUPERSEDED ARCHITECTURE PROPOSAL — NOT CANONICAL OR PRODUCTION-TRAINABLE.** The registered parameter target remains 54,342,144, but the user-specified canonical MasterBot topology (vocabulary 32,000; hidden size 512; 12 layers; 8 heads; FFN 1,376) evaluates to 54,342,144 under the same formula. The 9,303,936 mismatch is unresolved. `config/model-architecture-decision.json` is authoritative and optimizer execution remains blocked. The legacy 32000/512/12/1376/512 APR-020 shape is a test fixture only. Do not use the old topology in this document as a production training recipe.


## Contract
This compiler prepares data; it does not train models, prove ownership, grant
licenses, or certify production readiness. Only source entries with an approved rights status, evidence reference,
reviewer, review date, and explicit `training_permission: true` enter the
training JSONL. Commercial-use permission is a separate decision and is never
inferred from training permission. Missing/incomplete entries are quarantined in
artifacts/bootcamp_review_queue.jsonl.

## Run
\`\`\`bash
PYTHONPATH=. python scripts/compile_master_bootcamp_jsonl.py
PYTHONPATH=. pytest -q tests/test_compile_master_bootcamp.py
\`\`\`
Use --strict for release validation. Never bypass rights review to increase
dataset size.

## Repair lesson admission
Require merged=true, relevant_checks_passed=true, exact head_sha or
merge_commit_sha, regression_test_ref, verification_timestamp, and prompt plus
verified completion. A patch, PR description, or claimed fix alone is not
training evidence.

## Data-science release gates
Before training, create deterministic train/validation/test partitions by
normalized content hash; run near-duplicate and contamination checks; inspect
domain balance; validate factual/legal freshness; review PII and secrets; and
record tokenizer, template, masking, and split settings. Split by source or
incident family where appropriate to prevent leakage. This compiler does not
invent a holdout score or claim mastery.

## 120-target architecture
The compiler reads and validates the canonical 65-entry MasterBot registry and
55-entry independent Domain Model registry, then records their IDs, source
hashes, model-status counts, and exact 54,342,144-parameter Domain Model target
in the receipt. It does not turn inventory into training examples. Each SFT
record has target_model_ids; empty means shared curriculum material is not
assigned to a target. A separately reviewed mapping is needed for assignment.
Registry status such as SPECIFIED_NOT_TRAINED remains authoritative; no registry
audit implies training, checkpoint creation, or evaluation.

## CI
The workflow is read-only for repository contents. It validates and uploads
artifacts; it never pushes to main or changes model checkpoints. Review data
and provenance before committing curated datasets or starting training.


## Release decision fields
The compile receipt includes a dataset release status, holdout status, quality
checks, split manifest, and known gaps. The compiler now performs exact
content-level deduplication, high-similarity prompt screening (token-trigram
candidate blocking plus normalized sequence similarity), and heuristic
screening for email addresses, phone numbers, common API-token formats, and
private-key headers. Suspected sensitive records and near-duplicate prompts are
quarantined; these heuristics are not a substitute for enterprise DLP or human
review.

Eligible records receive a deterministic greedy 80/10/10 train/validation/test
split grouped by domain/subdomain, or by exact repair commit for repair lessons,
with per-file SHA-256 hashes. This prevents those declared curriculum/incident
groups from crossing splits, but broader source-family and semantic leakage
review remains a pretraining gate. This is not a private holdout: per-target
private holdouts must be independently curated and access-controlled. The receipt
continues to report advanced semantic leakage analysis, comprehensive PII
detection, and target-specific coverage as open gates. A successful compile is
not a training release. Legal records additionally require ISO verified_as_of
and review_due_at dates in the source registry; overdue or undated legal
records are quarantined.


## Global intelligence source handling
When the global hub module is present, the compiler extracts only its static
official-resource directory and World Bank indicator catalog. It never calls
geocoding, Overpass, World Bank, travel, or other live endpoints during an
offline build. Live observations require separate timestamped source records
and freshness checks; a directory URL is not proof of eligibility or current
funding availability.


## Source registry entry contract
A reviewer may add an entry only after examining the actual source and the
applicable rights. Example shape (illustrative only; these values are not
approval evidence):

```json
{
  "rights_status": "APPROVED_PROPRIETARY",
  "ownership_claim": "DreamCo-authored internal source",
  "evidence_ref": "internal-review-record:REPLACE_WITH_REAL_ID",
  "reviewed_by": "REPLACE_WITH_AUTHORIZED_REVIEWER",
  "reviewed_at": "2026-12-16",
  "license": "REPLACE_WITH_VERIFIED_LICENSE",
  "training_permission": true,
  "verified_as_of": "2026-12-16",
  "review_due_at": "2027-01-15"
}
```

The compiler requires an explicit boolean training permission in addition to
rights evidence. Commercial-use permission remains separate and is not inferred
from training permission. The compiler checks evidence fields and date formats;
it cannot independently authenticate a reviewer or determine legal ownership.
That approval remains an accountable human governance decision.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/audit_buddy_bootcamp_coverage.py](tools/audit_buddy_bootcamp_coverage.py)
- [tools/buddy_bootcamp_engine.py](tools/buddy_bootcamp_engine.py)
- [tools/buddy_source_bootcamp_planner.py](tools/buddy_source_bootcamp_planner.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
