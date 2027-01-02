# Buddy Benchmark Dataset Factory

The benchmark program needs a dataset engine, not a fixed spreadsheet of tests.

## Pipeline

`source → normalize → deduplicate → classify → difficulty → variants → edge cases → adversarial cases → evidence/ground truth → privacy/license checks → sandbox validation → splits → version → publish metadata`

## Evaluation splits

- **Train:** capability development.
- **Validation:** model selection and gap detection.
- **Test:** locked evaluation.
- **Transfer:** unfamiliar domains and formats.
- **Regression:** previous failures and mastered capabilities.

## Quality

Each dataset receives coverage, difficulty, diversity, label quality, provenance, leakage resistance, reproducibility, transfer value, and real-world relevance scores.

Unknown labels are allowed. Buddy must never manufacture ground truth merely to make a benchmark pass.

The factory can use O*NET, open datasets, public standards, government publications, authorized workflows, software documentation, repository evidence, sandbox traces, human feedback, and synthetic scenarios as inputs while respecting provenance, licensing, privacy, and reproducibility requirements.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/buddy_discover_hf_dataset.py](tools/buddy_discover_hf_dataset.py)
- [tools/buddy_research_benchmark_bridge.py](tools/buddy_research_benchmark_bridge.py)
- [tools/buddy_study_dataset.py](tools/buddy_study_dataset.py)

## Test references

No focused behaviour test exists yet for this implementation. Existence of the documented implementation files is checked by [tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); a focused behaviour test is still needed.
