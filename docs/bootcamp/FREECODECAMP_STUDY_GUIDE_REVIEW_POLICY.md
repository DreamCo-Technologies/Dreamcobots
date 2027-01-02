# freeCodeCamp study-guide human review policy

A video metadata entry or an authorized transcript does not make a study guide approved. The detailed guide builder requires separate study, derivative-summary, and evaluation permissions, a verified transcript hash, and all required guide sections.

For a guide to be marked `APPROVED`, its `review` record must also include:

- `review_status: approved`
- A named `reviewer`
- A timezone-aware ISO-8601 `reviewed_at` timestamp
- A `review_evidence_ref` that points to the human review record

A missing reviewer, timestamp, or evidence reference keeps the guide in `NEEDS_REVIEW`. This does not grant transcript redistribution or model-training rights. The catalog refresh workflow remains metadata-only and does not download captions, transcripts, or media.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/build_freecodecamp_study_guides.py](tools/build_freecodecamp_study_guides.py)
- [tools/validate_buddy_continuous_study_policy.py](tools/validate_buddy_continuous_study_policy.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
