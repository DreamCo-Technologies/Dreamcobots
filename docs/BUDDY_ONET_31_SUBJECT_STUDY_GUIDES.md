# O*NET 31-subject study guide drafts

This original curriculum draft covers all 31 subjects in the canonical O*NET content-model inventory. Each subject has a learning goal, lesson outline, hands-on lab, assessment prompt, professional safeguard, required evidence, and rights/attribution reminder.

## Source and attribution

The draft is aligned to the repository's O*NET 31.0 reference curriculum. Credit the O*NET 31.0 Database and the U.S. Department of Labor, Employment and Training Administration, link to CC BY 4.0, and indicate changes. Check separately licensed elements and refresh the source version against official release metadata.

## Review status

All 31 entries remain `original_draft_needs_human_review`. They are original lesson drafts, not official O*NET training or a completed course. The assessment prompts are specifications for future exercises; they do not contain scored answer keys or demonstrate that Buddy has completed the work.

## Professional safeguards

The guides explicitly avoid turning occupational aggregates into individual hiring, health, personality, or qualification decisions. Current licensing and legal entry requirements must be verified with the relevant authority. Labor-market projections are not guarantees.

## Validate

```bash
python -m pytest -q tests/test_buddy_onet_31_subject_guides.py
python tools/validate_buddy_onet_31_subject_guides.py
```

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [tools/validate_buddy_onet_31_subject_guides.py](../tools/validate_buddy_onet_31_subject_guides.py); focused test: [tests/test_buddy_onet_31_subject_guides.py](../tests/test_buddy_onet_31_subject_guides.py).
