# freeCodeCamp GitHub curriculum ingestion and clean-room authoring

## Source boundaries

The freeCodeCamp/freeCodeCamp repository exposes a root BSD 3-Clause license file.
The separate freeCodeCamp/CurriculumExpansion repository has a CC BY-SA 4.0 license,
not BSD 3-Clause, and is excluded from this BSD-only commercial candidate pipeline.
Repository-level licensing does not automatically settle rights in every embedded
third-party asset, linked work, or individual contribution. The upstream repository
also records a separate CC BY-NC-SA 4.0 license for The Odin Project material;
the ingester excludes its known curriculum block paths and markers. CurriculumExpansion
is a separate CC BY-SA 4.0 repository and is not ingested. Every remaining candidate
still needs file-level and intended-use review. Do not imply freeCodeCamp endorsement,
affiliation, sponsorship, or certification.

## Git-only ingestion

Install PyYAML, then run:

    python tools/bootcamp/freecodecamp_github_ingest.py --commit EXACT_40_CHARACTER_SHA --export-candidates --output artifacts/freecodecamp-candidates/challenges.jsonl

The script clones the GitHub repository, checks out the requested immutable commit,
verifies the root license marker, and considers only Markdown files beneath
curriculum/challenges/english/. It skips media-like paths, video challenge files,
non-Markdown files, oversized files, and nested subtrees with a non-BSD license marker.
It removes embedded media and external URL destinations from extracted prose.

Each JSONL record includes source path, exact commit, source-content SHA-256, license
identifier and notice hash, challenge metadata, instructions, starter code and tests
when present. Target solution remains null unless independently verified.

The output contains challenges.jsonl (review candidates), BSD-3-Clause-LICENSE.txt
(upstream notice), and ingest-manifest.json (commit, hashes, counts, non-approval).
The tool does not run upstream code/tests, train a model, or make a legal determination.
Candidate solutions and upstream tests require a separately governed isolated sandbox.

## Clean-room lesson screening

Use a local Git checkout as reference corpus and scan only DreamCo-authored lesson dirs:

    python tools/bootcamp/cleanroom_overlap.py --authored-root curriculum/dreamco-original --reference-root /path/to/freeCodeCamp/curriculum/challenges/english --report artifacts/cleanroom-overlap/report.json

A match is a review signal, not a legal conclusion. A pass is not proof of independent
creation, ownership, or clean-room status. Keep author assignments, source notes,
drafts, review records, and rights evidence. Do not relabel source-derived material
as proprietary. BSD material retains its license and attribution obligations.

## Promotion states

DISCOVERED -> LICENSE_MARKER_VERIFIED -> CANDIDATE_EXTRACTED ->
FILE_LEVEL_REVIEW_REQUIRED -> SANDBOX_VERIFIED -> DATASET_QA_PASSED ->
TRAINING_APPROVED -> PRODUCTION_VERIFIED.

No stage is inferred from the previous stage. No workflow here marks a dataset
training-approved or a model trained.
