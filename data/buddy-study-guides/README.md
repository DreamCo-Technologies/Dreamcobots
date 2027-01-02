# Buddy study guide library

Place one completed, validated guide JSON file per source in this directory. The weekly organizer reads `*.json` files and creates division-linked study packages in the workflow artifact.

A guide is not ready for this library until:
- The source ID, URL, pinned revision and license are recorded.
- Study, derivative-summary and evaluation permissions are explicitly approved with evidence.
- The original summary is detailed, accurate, source-grounded and written in original instructional language.
- Key concepts, prerequisites, worked examples, exercises, knowledge checks, answer key and capstone acceptance tests are complete.
- At least one real DreamCo division is mapped.
- A reviewer has approved the guide.

The user is recorded as the designated owner of original DreamCo-authored instructional expression and study-package structure, subject to applicable law, contributor agreements, and upstream license terms. Keep third-party source ownership, attribution and license information. User-provided data stays user-owned and must be registered separately in `config/buddy-user-learning-data-manifest.json` with purpose-specific consent. Do not commit private data, credentials, personal records, or restricted datasets here.

A guide in this directory is an instructional asset, not proof that Buddy has studied it or that model weights have changed. The runtime must record study, assessments, training runs and mastery evidence separately.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/create_buddy_library_guide_draft.py](tools/create_buddy_library_guide_draft.py)
- [tools/buddy_library_knowledge.py](tools/buddy_library_knowledge.py)
- [tools/buddy_study_dataset.py](tools/buddy_study_dataset.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_library_knowledge_router.py](tests/test_buddy_library_knowledge_router.py)
