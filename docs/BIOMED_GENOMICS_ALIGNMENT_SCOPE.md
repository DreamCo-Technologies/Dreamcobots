# Biomedical Genomics Alignment — Educational Scope and Release Gates

## Implemented in this change

The repository now includes a bounded, deterministic Needleman–Wunsch global alignment teaching implementation for synthetic sequences and independently rights-cleared reference sequences.

- Maximum input length: 2,000 bases per sequence.
- Maximum dynamic-programming matrix: 250,000 cells.
- Integer scoring parameters with validated sign constraints.
- Deterministic tie-break order: diagonal, deletion, insertion.
- Educational event output distinguishes substitutions, insertions, and deletions with explicit coordinate conventions.
- Evidence receipts contain hashes and metadata only; raw sequence payloads are not written to the evidence ledger.
- Reference query and reference baseline inputs each require their own item-level provenance and rights manifest.

## Important limitations

This implementation is an educational algorithm, not a production bioinformatics aligner, clinical variant caller, or validated research workflow. It does not perform local alignment, spliced alignment, read mapping, quality-aware consensus, variant normalization, repeat-aware left alignment, population interpretation, pathogenicity interpretation, or clinical reporting. It does not establish that a caller's synthetic label is truthful or detect human identity in sequence data.

The event list is a deterministic alignment-difference exercise only. It must not be represented as clinically valid SNV/indel calls. Repetitive sequence ambiguity is resolved by the documented tie-break rule, not by biological normalization.

## Release and training gates

- Biomedical curriculum tracks remain review-required and learner-hidden until source rights, scientific review, and canonical division ownership are approved.
- No PHI, identifiable human genome, patient record, or clinical decision workflow is permitted.
- No model-weight training is enabled by this alignment module.
- No division-targeted Buddy routing is enabled by this change.
- The requested DreamHealth 48 / DreamScience 47 / DreamBiotech 23 ownership remains blocked until the canonical registry is reconciled by the repository owner.
- Any future production research workflow requires an independently validated aligner, reference-build and coordinate-system controls, method-specific validation datasets, expert review, reproducibility records, and a separate authorization decision.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/bootcamp/biomed_alignment.py](buddy/bootcamp/biomed_alignment.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_biomed_alignment.py](tests/test_biomed_alignment.py)
