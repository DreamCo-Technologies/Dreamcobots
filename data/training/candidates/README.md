# Funding and advisory training candidates

Generate the candidate Q&A set with:

```bash
PYTHONPATH=. python scripts/export_funding_advisory_lessons.py
```

The default output is funding_advisory_mastery.candidate.jsonl in this directory.

## Mandatory status boundary

These records are **candidate material only**. The exporter marks every row:

- review status: PENDING_HUMAN_REVIEW
- approval status: PENDING_HUMAN_REVIEW
- privacy review: NOT_REVIEWED
- rights status: NOT_VERIFIED
- training permission: false
- commercial-use permission: false
- training eligible: false
- training status: SPECIFIED_NOT_TRAINED

The exporter does not create an approved training dataset, add records to the authorized-training manifest, assign a division/target, or update model weights. Source references point to repository taxonomy, not independent rights grants or external fact verification.

Before any training use, a human owner must verify factual accuracy and current jurisdictional requirements, complete privacy and source-rights review, establish explicit training permission, map the example to an authorized target/division, and approve it through the existing dataset-factory and training authorization contracts. The existing family compiler must reject these candidates until those requirements are genuinely satisfied.

A generated Q&A record is not evidence that any of the 120 model targets has trained or achieved mastery.
